"""10-Second Repo X-Ray & Reversible Onboarding Engine for EOS (`eos init`).

Pure Python 3.9+ stdlib + PyYAML + sibling EOS modules.
- Zero network imports (`urllib`, `http`, `socket`, `ssl`, `requests`, etc.).
- Zero nested ``epic_lock`` + ``board_lock``.
- Never writes ephemeral ``uvx`` / ``pipx`` / cache virtualenv paths into repo configs.
- Default X-Ray inspects docs, manifests, installed IDEs, and rule lint ONLY;
  source-code ``TODO``/``FIXME`` scanning is strictly opt-in via ``--scan-todos``.
"""

from __future__ import annotations

import builtins
import hashlib
import json
import os
import re
import stat
import subprocess
import tempfile
from collections.abc import Callable, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

try:
    from _atomic import atomic_write_text
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_text

try:
    import cns_clients
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_clients  # type: ignore[no-redef]

try:
    import cns_config
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_config  # type: ignore[no-redef]

try:
    import cns_privacy
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_privacy  # type: ignore[no-redef]

try:
    import cns_rules_lint
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_rules_lint  # type: ignore[no-redef]

try:
    import cns_security
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_security  # type: ignore[no-redef]

try:
    import cns_trust
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_trust  # type: ignore[no-redef]

try:
    from cns_version import CNS_VERSION
except ImportError:  # pragma: no cover - package-relative fallback
    from .cns_version import CNS_VERSION


VALID_INIT_MARKER_STATES: tuple[str, ...] = ("absent", "valid", "malformed")
VALID_INIT_MODES: tuple[str, ...] = ("dry_run", "yes", "interactive", "uninstall")
VALID_INIT_GATE_DECISIONS: tuple[str, ...] = (
    "allow_apply",
    "dry_run_only",
    "refuse_symlink",
    "refuse_malformed_markers",
    "refuse_non_tty_without_yes",
)

MANIFEST_FILENAME = "CNS_MANIFEST.json"
DEFAULT_UPSTREAM_REPO = "swarmcns/swarmcns"
MAX_TODO_SCAN_FILES = 200
MAX_TODO_ITEMS = 25
MAX_TODO_FILE_BYTES = 256 * 1024
MAX_TODO_LINE_CHARS = 120
MAX_INIT_RULE_BLOCK_CHARS = 1500
AUTOPILOT_COST_ADVISORY = (
    "Tip: Running unattended Autopilot loops? Set a Policy Studio daily USD cap "
    "and consider cheaper/local models via `cns models status` to avoid runaway token burn."
)

REQUIRED_GITIGNORE_ENTRIES: tuple[str, ...] = (
    ".cns-site/",
    ".cns-chat/",
    ".cns-board/",
    ".cns-local/",
    ".eos-site/",
    ".eos-chat/",
    ".eos-board/",
    ".eos-local/",
    "internal/private/",
    "**/.cns.lock",
    "**/.eos.lock",
    "cns/cns_local_streams.yaml",
    "eos/cns_local_streams.yaml",
)

PRESERVED_ON_UPGRADE: frozenset[str] = cns_trust.PRESERVED_UNHASHED_EOS_FILES

_SKIP_COPY_FILENAMES: frozenset[str] = (
    frozenset(
        {
            ".DS_Store",
            "Thumbs.db",
            "desktop.ini",
            MANIFEST_FILENAME,
            "OFFICIAL_MANIFEST.json",
            "OFFICIAL_MANIFEST.json.sig",
            "OFFICIAL_SIGNERS",
            "CNS_GLOBAL_SAFETY_RULE.md",
        }
    )
    | PRESERVED_ON_UPGRADE
)

_SKIP_COPY_TOP_DIRS: frozenset[str] = frozenset({"modules", "instructions", "__pycache__"})

_SCAN_SKIP_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        "node_modules",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".lake",
        ".cns-site",
        ".cns-board",
        ".cns-chat",
        ".cns-local",
        ".eos-site",
        ".eos-board",
        ".eos-chat",
        ".eos-local",
        ".private-provenance",
        "examples",
        "cns",
        "eos",
        "build",
        "dist",
        "target",
    }
)

_SENSITIVE_FILENAMES: frozenset[str] = frozenset(
    {
        ".env",
        "id_rsa",
        "id_ed25519",
        "id_ecdsa",
    }
)
_SENSITIVE_SUFFIXES: tuple[str, ...] = (".pem", ".key", ".p12", ".pfx", ".crt")

_EPHEMERAL_TOOL_PATH_MARKERS: tuple[str, ...] = (
    "/cache/",
    "/.cache/",
    "/tmp/",
    "/var/folders/",
    "/uv/",
    "/pipx/",
    "archive-v0",
)

_DOC_CANDIDATES: tuple[str, ...] = (
    "README.md",
    "ROADMAP.md",
    "TODO.md",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "ARCHITECTURE.md",
)

_MANIFEST_STACK_MAP: tuple[tuple[str, str], ...] = (
    ("pyproject.toml", "python"),
    ("requirements.txt", "python"),
    ("package.json", "javascript/typescript"),
    ("Cargo.toml", "rust"),
    ("go.mod", "go"),
    ("pom.xml", "java/jvm"),
    ("build.gradle", "java/jvm"),
    ("build.gradle.kts", "java/jvm"),
    ("CMakeLists.txt", "c/c++"),
    ("meson.build", "c/c++"),
    ("compile_commands.json", "c/c++"),
    ("Makefile", "make"),
)

_STACK_PROFILER_HINTS: dict[str, dict[str, Any]] = {
    "python": {
        "stack": "python",
        "tools": ["cProfile", "py-spy"],
        "commands": [
            "python3 -m cProfile -s tottime <script.py>",
            "py-spy top --pid <pid>",
        ],
        "hint": "Profile CPU hot paths with stdlib cProfile or py-spy before optimizing.",
    },
    "rust": {
        "stack": "rust",
        "tools": ["cargo-flamegraph", "criterion"],
        "commands": [
            "cargo flamegraph --bin <target>",
            "cargo bench",
        ],
        "hint": "Capture flamegraphs with cargo-flamegraph and microbenchmark hot loops with criterion.",
    },
    "go": {
        "stack": "go",
        "tools": ["go test -cpuprofile", "pprof"],
        "commands": [
            "go test -cpuprofile=cpu.prof -bench=.",
            "go tool pprof -http=:0 cpu.prof",
        ],
        "hint": "Collect CPU/alloc profiles via go test -cpuprofile and inspect with pprof.",
    },
    "javascript/typescript": {
        "stack": "javascript/typescript",
        "tools": ["--cpu-prof"],
        "commands": [
            "node --cpu-prof <entry.js>",
            "node --cpu-prof --prof-process <isolate.log>",
        ],
        "hint": "Record V8 CPU profiles with node --cpu-prof before optimizing JS/TS hot paths.",
    },
    "java/jvm": {
        "stack": "java/jvm",
        "tools": ["async-profiler", "JFR"],
        "commands": [
            "asprof -d 30 -f profile.html <pid>",
            "jcmd <pid> JFR.start duration=30s filename=rec.jfr",
        ],
        "hint": "Sample JVM CPU/allocations with async-profiler or Java Flight Recorder.",
    },
    "c/c++": {
        "stack": "c/c++",
        "tools": ["perf", "Instruments"],
        "commands": [
            "perf record -F 99 -g -- ./<bin> && perf report",
            "xcrun xctrace record --template 'Time Profiler' --launch -- ./<bin>",
        ],
        "hint": "Profile native C/C++ binaries with Linux perf or macOS Instruments.",
    },
}


def build_profiler_hints(
    stacks: list[str] | tuple[str, ...],
    *,
    manifests: list[str] | tuple[str, ...] = (),
) -> list[dict[str, Any]]:
    """Return zero-dependency multi-language profiler hints for detected repo stacks."""
    hints: list[dict[str, Any]] = []
    seen: set[str] = set()
    effective_stacks = list(stacks or [])
    if "make" in effective_stacks and "c/c++" not in effective_stacks:
        # Offer native perf/Instruments hint for Makefile-based native projects when no higher-level stack matched
        if not any(s in _STACK_PROFILER_HINTS for s in effective_stacks):
            effective_stacks.append("c/c++")
    for raw_stack in effective_stacks:
        key = str(raw_stack or "").strip().lower()
        if key in _STACK_PROFILER_HINTS and key not in seen:
            seen.add(key)
            entry = dict(_STACK_PROFILER_HINTS[key])
            entry["tools"] = list(entry["tools"])
            entry["commands"] = list(entry["commands"])
            hints.append(entry)
    return hints

_TODO_COMMENT_RE = re.compile(r"\b(TODO|FIXME)\b\s*:?\s*(.+)", re.IGNORECASE)
_ROADMAP_CHECKBOX_RE = re.compile(r"^\s*[-*]\s+\[\s\]\s+(.+)$")

_CURSOR_RULE_FRONTMATTER = (
    "---\n"
    "description: SwarmCNS pointer rule for repositories using specs/CNS_HOME.md or cns/epic.py\n"
    "globs:\n"
    "alwaysApply: true\n"
    "---\n\n"
)

CNS_INIT_RULE_BLOCK_BODY = (
    "# SwarmCNS — Always-On Pointer\n\n"
    "When working in this repository (`specs/CNS_HOME.md`, `_cns/`, or `cns/epic.py`):\n\n"
    "1. **Rehydrate first:** Read `specs/CNS_HOME.md` and the active epic's `_cns/STATE.md` "
    "(or `_eos/STATE.md`), `DECISIONS.md` (append-only), and `work/<ID>.md` before editing.\n"
    "2. **Rules & skill:** Follow `cns/CNS_AGENT_RULES.md` (use `cns-workflow` on demand for full steps).\n"
    "3. **Atomic ownership:** Claim via `python3 cns/epic.py claim <ID> --agent <you> --epic <EPIC> "
    "--owns-paths <files>`, stage explicit file paths (`git add <file1> <file2>`), and verify + checkpoint "
    "with `python3 cns/epic.py release` and `python3 cns/epic.py checkpoint`."
)


def evaluate_init_target_gate(
    target_is_git: bool,
    target_is_symlink: bool,
    marker_state: str,
    is_tty: bool,
    init_mode: str,
) -> str:
    """Pure finite decision gate for ``eos init`` safety checks.

    Deterministic 96-state truth table (over ``marker_state`` in
    ``("absent", "valid", "malformed")`` and ``init_mode`` in
    ``("dry_run", "yes", "interactive", "uninstall")``):
      - Symlinks always fail closed with ``"refuse_symlink"``.
      - Malformed/unpaired/nested markers always fail closed with ``"refuse_malformed_markers"``.
      - ``dry_run`` mode never mutates (``"dry_run_only"``).
      - Non-TTY ``interactive`` invocations fail closed with ``"refuse_non_tty_without_yes"``.
      - Non-Git targets never allow apply in the pure gate (``"dry_run_only"``).
      - Otherwise returns ``"allow_apply"``.
    """
    if marker_state not in VALID_INIT_MARKER_STATES:
        raise ValueError(f"Invalid marker_state: {marker_state!r}")
    if init_mode not in VALID_INIT_MODES:
        raise ValueError(f"Invalid init_mode: {init_mode!r}")

    if bool(target_is_symlink):
        return "refuse_symlink"
    if marker_state == "malformed":
        return "refuse_malformed_markers"
    if init_mode == "dry_run":
        return "dry_run_only"
    if not bool(is_tty) and init_mode == "interactive":
        return "refuse_non_tty_without_yes"
    if not bool(target_is_git):
        return "dry_run_only"
    return "allow_apply"


def resolve_framework_dir() -> Path:
    """Return the active EOS framework directory (checkout ``framework/`` or wheel ``swarmcns_pkg/_framework/``)."""
    here = Path(__file__).resolve().parent
    if (here / "epic.py").is_file():
        return here
    raise FileNotFoundError(f"EOS framework directory could not be resolved from {here}")


def resolve_instructions_dir(framework_dir: Path | None = None) -> Path | None:
    """Return the active EOS instructions directory (trusted ``instructions/``, ``_instructions/`` in wheel, or ``instructions/`` in checkout)."""
    fw_dir = framework_dir if framework_dir is not None else resolve_framework_dir()
    for cand in (fw_dir / "instructions", fw_dir.parent / "_instructions", fw_dir.parent / "instructions"):
        if cand.is_dir() and not cand.is_symlink():
            return cand
    return None


def validate_tool_path(tool_path: str | None) -> str:
    """Validate configured ``tool_path`` and reject ephemeral ``uvx`` / ``pipx`` / temp paths."""
    if tool_path is None or not str(tool_path).strip():
        return "cns/epic.py"
    cleaned = str(tool_path).strip()
    norm = cleaned.replace("\\", "/").lower()
    if any(marker in norm for marker in _EPHEMERAL_TOOL_PATH_MARKERS):
        raise ValueError(
            f"Refusing ephemeral cache/virtualenv path in cns_repo_config.yaml tool_path: {cleaned!r}"
        )
    if cleaned not in ("cns/epic.py", "eos/epic.py", "~/.cns/bin/cns", "~/.eos/bin/eos"):
        raise ValueError(
            f"Unsupported tool_path {cleaned!r}; expected 'cns/epic.py', 'eos/epic.py', '~/.cns/bin/cns', or '~/.eos/bin/eos'."
        )
    return cleaned


def _redact_xray_text(text: str, *, repo_root: Path | None = None) -> tuple[str, bool]:
    """Scrub secrets, PII, and local home paths from scanned X-Ray text before preview or card creation."""
    import cns_site

    cleaned = " ".join(str(text or "").splitlines()).strip()
    redacted = False

    if repo_root is not None:
        resolved_root = str(repo_root.resolve())
        if len(resolved_root) > 3 and resolved_root in cleaned:
            cleaned = cleaned.replace(resolved_root, ".")
            redacted = True

    for _label, pat in cns_site._PUBLIC_HYGIENE_PATTERNS:
        if pat.search(cleaned):
            cleaned = pat.sub("[REDACTED]", cleaned)
            redacted = True

    suspicious = cns_security.scan_suspicious_content(cleaned, protected_paths=())
    if suspicious:
        cleaned = "[REDACTED: suspicious payload stripped]"
        redacted = True

    if len(cleaned) > MAX_TODO_LINE_CHARS:
        cleaned = cleaned[: MAX_TODO_LINE_CHARS - 3].rstrip() + "..."
    return cleaned, redacted


def _run_git(root: Path, args: list[str], *, input_bytes: bytes | None = None, timeout: int = 10) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", "-C", str(root), *args],
        input=input_bytes,
        capture_output=True,
        timeout=timeout,
        check=False,
    )


def _inspect_git_repo(root: Path) -> dict[str, Any]:
    try:
        inside = _run_git(root, ["rev-parse", "--is-inside-work-tree"], timeout=5)
    except (OSError, subprocess.SubprocessError):
        return {"is_git": False, "is_worktree": False, "toplevel": None, "branch": None}
    if inside.returncode != 0 or inside.stdout.decode("utf-8", errors="replace").strip() != "true":
        return {"is_git": False, "is_worktree": False, "toplevel": None, "branch": None}

    top_proc = _run_git(root, ["rev-parse", "--show-toplevel"], timeout=5)
    git_dir_proc = _run_git(root, ["rev-parse", "--git-dir"], timeout=5)
    common_dir_proc = _run_git(root, ["rev-parse", "--git-common-dir"], timeout=5)
    branch_proc = _run_git(root, ["rev-parse", "--abbrev-ref", "HEAD"], timeout=5)

    toplevel = top_proc.stdout.decode("utf-8", errors="replace").strip() if top_proc.returncode == 0 else None
    g_dir = git_dir_proc.stdout.decode("utf-8", errors="replace").strip() if git_dir_proc.returncode == 0 else ""
    c_dir = common_dir_proc.stdout.decode("utf-8", errors="replace").strip() if common_dir_proc.returncode == 0 else ""
    is_worktree = False
    if g_dir and c_dir:
        try:
            g_res = (root / g_dir).resolve() if not Path(g_dir).is_absolute() else Path(g_dir).resolve()
            c_res = (root / c_dir).resolve() if not Path(c_dir).is_absolute() else Path(c_dir).resolve()
            is_worktree = g_res != c_res
        except OSError:
            is_worktree = False

    branch = branch_proc.stdout.decode("utf-8", errors="replace").strip() if branch_proc.returncode == 0 else None
    return {
        "is_git": True,
        "is_worktree": is_worktree,
        "toplevel": toplevel,
        "branch": branch,
    }


def _is_sensitive_path(rel_posix: str) -> bool:
    name = Path(rel_posix).name.lower()
    if name in _SENSITIVE_FILENAMES or name.startswith(".env."):
        return True
    if name.endswith(_SENSITIVE_SUFFIXES):
        return True
    parts = Path(rel_posix).parts
    return any(part in _SCAN_SKIP_DIRS for part in parts)


def _git_ignored_set(root: Path, rel_paths: list[str]) -> set[str]:
    if not rel_paths:
        return set()
    payload = ("\x00".join(rel_paths) + "\x00").encode("utf-8")
    try:
        proc = _run_git(root, ["-c", "core.quotepath=false", "check-ignore", "-z", "--stdin"], input_bytes=payload)
    except (OSError, subprocess.SubprocessError):
        return set()
    if proc.returncode not in (0, 1):
        return set()
    return {
        raw.decode("utf-8", errors="replace").replace("\\", "/")
        for raw in proc.stdout.split(b"\x00")
        if raw
    }


def _collect_todo_scan_candidates(root: Path, *, is_git: bool) -> list[Path]:
    rel_candidates: list[str] = []
    if is_git:
        proc = _run_git(root, ["-c", "core.quotepath=false", "ls-files", "-z"], timeout=10)
        if proc.returncode == 0:
            for raw in proc.stdout.split(b"\x00"):
                if not raw:
                    continue
                rel = raw.decode("utf-8", errors="replace").replace("\\", "/")
                if not _is_sensitive_path(rel):
                    rel_candidates.append(rel)
    if not rel_candidates:
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            dirnames[:] = sorted(d for d in dirnames if d not in _SCAN_SKIP_DIRS)
            cur = Path(dirpath)
            for fname in sorted(filenames):
                p = cur / fname
                try:
                    rel = p.relative_to(root).as_posix()
                except ValueError:
                    continue
                if not _is_sensitive_path(rel):
                    rel_candidates.append(rel)
                if len(rel_candidates) >= MAX_TODO_SCAN_FILES * 2:
                    break
            if len(rel_candidates) >= MAX_TODO_SCAN_FILES * 2:
                break

    if is_git and rel_candidates:
        ignored = _git_ignored_set(root, rel_candidates[: MAX_TODO_SCAN_FILES * 2])
        rel_candidates = [r for r in rel_candidates if r not in ignored]

    # Prioritize src/ and top-level files deterministically
    def _sort_key(rel: str) -> tuple[int, str]:
        if rel.startswith(("src/", "app/", "lib/", "pkg/")):
            return (0, rel)
        if "/" not in rel:
            return (1, rel)
        return (2, rel)

    out: list[Path] = []
    root_res = root.resolve()
    for rel in sorted(dict.fromkeys(rel_candidates), key=_sort_key):
        cand = root / rel
        if cand.is_symlink() or not cand.is_file():
            continue
        try:
            if not cand.resolve().is_relative_to(root_res):
                continue
            if cand.stat().st_size > MAX_TODO_FILE_BYTES:
                continue
        except OSError:
            continue
        out.append(cand)
        if len(out) >= MAX_TODO_SCAN_FILES:
            break
    return out


def _scan_source_todos(root: Path, *, is_git: bool) -> tuple[list[dict[str, Any]], int]:
    candidates = _collect_todo_scan_candidates(root, is_git=is_git)
    items: list[dict[str, Any]] = []
    files_scanned = 0
    for file_path in candidates:
        files_scanned += 1
        try:
            raw_bytes = file_path.read_bytes()
        except OSError:
            continue
        if b"\x00" in raw_bytes[:4096]:
            continue
        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            continue
        rel = file_path.relative_to(root).as_posix()
        for lineno, line in enumerate(text.splitlines(), 1):
            m = _TODO_COMMENT_RE.search(line)
            if not m:
                continue
            tag = m.group(1).upper()
            raw_body = m.group(2).strip()
            clean_text, was_redacted = _redact_xray_text(raw_body, repo_root=root)
            if not clean_text:
                continue
            items.append(
                {
                    "kind": tag,
                    "file": rel,
                    "line": lineno,
                    "text": clean_text,
                    "redacted": was_redacted,
                }
            )
            if len(items) >= MAX_TODO_ITEMS:
                return items, files_scanned
    return items, files_scanned


def _inspect_repo_docs_and_manifests(root: Path) -> dict[str, Any]:
    docs_found: list[str] = []
    roadmap_items: list[dict[str, Any]] = []
    for rel in _DOC_CANDIDATES:
        p = root / rel
        if p.is_symlink() or not p.is_file():
            continue
        docs_found.append(rel)
        if rel in ("ROADMAP.md", "TODO.md") and len(roadmap_items) < MAX_TODO_ITEMS:
            try:
                txt = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for lineno, line in enumerate(txt.splitlines(), 1):
                m = _ROADMAP_CHECKBOX_RE.match(line)
                if not m:
                    continue
                clean, was_redacted = _redact_xray_text(m.group(1), repo_root=root)
                if clean:
                    roadmap_items.append(
                        {
                            "kind": "ROADMAP",
                            "file": rel,
                            "line": lineno,
                            "text": clean,
                            "redacted": was_redacted,
                        }
                    )
                    if len(roadmap_items) >= MAX_TODO_ITEMS:
                        break

    manifests: list[str] = []
    stacks: list[str] = []
    project_name = root.name
    for rel, stack in _MANIFEST_STACK_MAP:
        p = root / rel
        if p.is_symlink() or not p.is_file():
            continue
        manifests.append(rel)
        if stack not in stacks:
            stacks.append(stack)
        if rel == "package.json":
            try:
                pkg = json.loads(p.read_text(encoding="utf-8", errors="replace"))
                if isinstance(pkg, dict) and isinstance(pkg.get("name"), str) and pkg["name"].strip():
                    project_name = pkg["name"].strip()
            except (OSError, ValueError):
                pass
        elif rel == "pyproject.toml":
            try:
                py_txt = p.read_text(encoding="utf-8", errors="replace")
                m = re.search(r'^\s*name\s*=\s*"([^"]+)"', py_txt, re.MULTILINE)
                if m and m.group(1).strip():
                    project_name = m.group(1).strip()
            except OSError:
                pass

    return {
        "project_name": project_name,
        "docs_found": docs_found,
        "manifests": manifests,
        "stacks": stacks,
        "roadmap_items": roadmap_items,
    }


def _candidate_rule_paths(root: Path, detected_clients: list[dict[str, Any]]) -> list[str]:
    """Return repo-relative rule paths to inspect/manage based on existing files and detected IDEs."""
    detected_ids = {str(c.get("client_id")) for c in detected_clients}
    targets: list[str] = []

    def _add(rel: str) -> None:
        if rel not in targets:
            targets.append(rel)

    if (root / "AGENTS.md").exists() or (root / "AGENTS.md").is_symlink():
        _add("AGENTS.md")
    if (root / "CLAUDE.md").exists() or (root / "CLAUDE.md").is_symlink() or "claude" in detected_ids:
        _add("CLAUDE.md")
    if (
        (root / "GEMINI.md").exists()
        or (root / "GEMINI.md").is_symlink()
        or "gemini-cli" in detected_ids
    ):
        _add("GEMINI.md")
    if (
        (root / ".cursor" / "rules" / "cns.mdc").exists()
        or (root / ".cursor" / "rules" / "cns.mdc").is_symlink()
    ):
        _add(".cursor/rules/cns.mdc")
    elif (
        (root / ".cursor" / "rules" / "eos.mdc").exists()
        or (root / ".cursor" / "rules" / "eos.mdc").is_symlink()
    ):
        _add(".cursor/rules/eos.mdc")
    elif "cursor" in detected_ids:
        _add(".cursor/rules/cns.mdc")
    if (root / ".clinerules").exists() or (root / ".clinerules").is_symlink() or "cline" in detected_ids:
        _add(".clinerules")
    if (
        (root / ".roo" / "rules" / "cns.md").exists()
        or (root / ".roo" / "rules" / "cns.md").is_symlink()
    ):
        _add(".roo/rules/cns.md")
    elif (
        (root / ".roo" / "rules" / "eos.md").exists()
        or (root / ".roo" / "rules" / "eos.md").is_symlink()
    ):
        _add(".roo/rules/eos.md")
    elif "roo" in detected_ids:
        _add(".roo/rules/cns.md")
    if (root / "opencode.md").exists() or (root / "opencode.md").is_symlink() or "opencode" in detected_ids:
        _add("opencode.md")
    if (root / ".windsurfrules").exists() or (root / ".windsurfrules").is_symlink() or "windsurf" in detected_ids:
        _add(".windsurfrules")

    if not targets:
        _add("AGENTS.md")
    return targets


def _inspect_target_symlinks_and_markers(
    raw_root: Path,
    resolved_root: Path,
    rule_rels: list[str],
) -> tuple[bool, str, dict[str, str]]:
    """Return ``(target_is_symlink, combined_marker_state, per_file_states)`` strictly read-only."""
    if raw_root.is_symlink():
        return True, "absent", {}

    for fixed_rel in ("cns", "eos", "specs", ".gitignore"):
        if (resolved_root / fixed_rel).is_symlink():
            return True, "absent", {}

    per_file: dict[str, str] = {}
    has_malformed = False
    has_valid = False

    for rel in rule_rels:
        cur = resolved_root
        for part in Path(rel).parts:
            cur = cur / part
            if cur.is_symlink():
                return True, "absent", per_file
        p = resolved_root / rel
        if p.exists():
            if not p.is_file():
                continue
            try:
                if not p.resolve().is_relative_to(resolved_root):
                    return True, "absent", per_file
                txt = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            state = cns_clients.inspect_marker_state(txt)
            per_file[rel] = state
            if state == "malformed":
                has_malformed = True
            elif state == "valid":
                has_valid = True
        else:
            per_file[rel] = "absent"

    if has_malformed:
        return False, "malformed", per_file
    if has_valid:
        return False, "valid", per_file
    return False, "absent", per_file


def xray_repo(
    repo_root: Path | str,
    *,
    scan_todos: bool = False,
    home_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Perform a strictly read-only 10-second Repo X-Ray over ``repo_root``."""
    raw_root = Path(repo_root).expanduser()
    resolved_root = raw_root.resolve()

    git_info = _inspect_git_repo(resolved_root) if resolved_root.is_dir() else {
        "is_git": False,
        "is_worktree": False,
        "toplevel": None,
        "branch": None,
    }
    clients = cns_clients.detect_installed_clients(resolved_root, home_dir=home_dir)
    rule_targets = _candidate_rule_paths(resolved_root, clients)
    is_sym, marker_state, marker_states = _inspect_target_symlinks_and_markers(
        raw_root,
        resolved_root,
        rule_targets,
    )
    docs_info = _inspect_repo_docs_and_manifests(resolved_root) if resolved_root.is_dir() else {
        "project_name": resolved_root.name,
        "docs_found": [],
        "manifests": [],
        "stacks": [],
        "roadmap_items": [],
    }
    lint_report = (
        cns_rules_lint.lint_repo_rules(resolved_root, include_global=False)
        if resolved_root.is_dir()
        else {"ok": True, "strict_ok": True, "counts": {"errors": 0, "warnings": 0, "info": 0}, "findings": []}
    )

    if scan_todos and resolved_root.is_dir():
        todos, files_scanned = _scan_source_todos(resolved_root, is_git=bool(git_info["is_git"]))
    else:
        todos, files_scanned = [], 0

    existing_epics: list[str] = []
    specs_dir = resolved_root / "specs"
    if specs_dir.is_dir() and not specs_dir.is_symlink():
        for child in sorted(specs_dir.iterdir()):
            if child.is_dir() and not child.is_symlink() and cns_config.has_epic_meta_dir(child):
                existing_epics.append(child.relative_to(resolved_root).as_posix())

    try:
        posture_info = cns_privacy.resolve_repo_posture(resolved_root)
    except cns_privacy.PrivacyPolicyError:
        has_rem = cns_privacy._detect_git_remote_offline(resolved_root)
        inferred = "private_may_publish" if has_rem else "local_only"
        posture_info = {
            "posture": inferred,
            "source": "inferred_remote" if has_rem else "inferred_local",
            "has_remote": has_rem,
            "oss_signals": cns_privacy._detect_oss_signals(resolved_root),
            "inferred_default": inferred,
        }

    return {
        "repo_root": str(resolved_root),
        "project_name": docs_info["project_name"],
        "is_git": bool(git_info["is_git"]),
        "is_worktree": bool(git_info["is_worktree"]),
        "branch": git_info["branch"],
        "target_is_symlink": is_sym,
        "marker_state": marker_state,
        "marker_states": marker_states,
        "rule_targets": rule_targets,
        "detected_clients": clients,
        "docs_found": docs_info["docs_found"],
        "manifests": docs_info["manifests"],
        "stacks": docs_info["stacks"],
        "profiler_hints": build_profiler_hints(docs_info["stacks"], manifests=docs_info["manifests"]),
        "roadmap_items": docs_info["roadmap_items"],
        "todo_scan_enabled": bool(scan_todos),
        "todo_files_scanned": files_scanned,
        "todos": todos,
        "existing_epics": existing_epics,
        "has_eos_dir": (resolved_root / "cns" / "epic.py").is_file() or (resolved_root / "eos" / "epic.py").is_file(),
        "posture_info": posture_info,
        "rule_lint": {
            "ok": bool(lint_report.get("ok")),
            "strict_ok": bool(lint_report.get("strict_ok")),
            "counts": dict(lint_report.get("counts") or {}),
            "findings": list(lint_report.get("findings") or []),
        },
    }


def build_rule_file_content(rel_path: str, existing_text: str) -> str:
    """Build updated rule file text in memory and pre-flight validate with ``cns_rules_lint``."""
    block_body = CNS_INIT_RULE_BLOCK_BODY.strip("\n")
    if len(block_body) >= MAX_INIT_RULE_BLOCK_CHARS:
        raise ValueError(
            f"EOS pointer block length ({len(block_body)}) exceeds {MAX_INIT_RULE_BLOCK_CHARS} chars"
        )

    block_lint = cns_rules_lint.lint_rule_text(
        cns_clients.apply_marker_rule("", block_body),
        display_path=rel_path,
    )
    if not block_lint["strict_ok"]:
        raise ValueError(f"Generated EOS rule snippet failed lint pre-flight: {block_lint['findings']}")

    if rel_path in (".cursor/rules/cns.mdc", ".cursor/rules/eos.mdc") and not existing_text.strip():
        candidate = _CURSOR_RULE_FRONTMATTER + cns_clients.apply_marker_rule("", block_body)
    else:
        candidate = cns_clients.apply_marker_rule(existing_text, block_body)

    full_lint = cns_rules_lint.lint_rule_text(candidate, display_path=rel_path)
    if not full_lint["ok"]:
        raise ValueError(
            f"Rule file {rel_path} failed in-memory cns_rules_lint pre-flight: {full_lint['findings']}"
        )
    return candidate


def _build_repo_config_yaml(
    repo_root: Path,
    *,
    tool_path: str,
    cross_model: bool,
    push_policy: str = "no_push",
    repo_posture: str = "private_may_publish",
    profile: str = "light",
) -> str:
    safe_tool_path = validate_tool_path(tool_path)
    raw_name = repo_root.name or "project"
    repo_id = re.sub(r"[^A-Za-z0-9._-]+", "-", raw_name).strip("-") or "project"
    clean_profile = "full" if str(profile or "").strip().lower() == "full" else "light"
    eff_cm = True if (clean_profile == "full" and cross_model is not False) else bool(cross_model)

    skeptic_cfg: dict[str, Any]
    if eff_cm:
        skeptic_cfg = {
            "auto_on_done": True,
            "require_different_agent": True,
            "require_different_model_family": True,
        }
    else:
        skeptic_cfg = {
            "require_different_model_family": False,
        }

    cfg_obj: dict[str, Any] = {
        "repo_id": repo_id,
        "approval_authority": "Project Owner",
        "adoption": {"profile": clean_profile},
        "epic_id": {
            "pattern": r"^EPIC_(?P<num>\d+)_(?P<suffix>[A-Z0-9]{3})$",
            "allow_lowercase_folder": False,
            "logical_id_map": {},
        },
        "push_policy": push_policy,
        "privacy": {
            "repo_posture": repo_posture,
        },
        "preflight": {"mode": "light", "block_on": "hard_only"},
        "worktree": {"enabled": clean_profile == "full"},
        "validate": {"worktree_check": clean_profile == "full", "plugins": ["optional_audit", "paper_changes"]},
        "render": {"plugins": ["optional_audit", "paper_changes"]},
        "brief": {"footer_template": "portable"},
        "tool_path": safe_tool_path,
        "skeptic": skeptic_cfg,
    }
    return yaml.safe_dump(cfg_obj, sort_keys=False, allow_unicode=True)


def _is_excluded_from_manifest(rel_posix: str) -> bool:
    parts = Path(rel_posix).parts
    if "__pycache__" in parts:
        return True
    if rel_posix == MANIFEST_FILENAME or rel_posix in PRESERVED_ON_UPGRADE:
        return True
    if parts and parts[0] == "footers":
        return True
    return False


def _atomic_copy_bytes(dest: Path, data: bytes) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and not dest.is_symlink():
        try:
            os.chmod(dest, stat.S_IRUSR | stat.S_IWUSR | stat.S_IRGRP | stat.S_IROTH)
        except OSError:
            pass
    fd, tmp_raw = tempfile.mkstemp(prefix=".eos-init.", suffix=".tmp", dir=str(dest.parent))
    tmp = Path(tmp_raw)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass
        os.chmod(tmp, 0o644)
        os.replace(tmp, dest)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def _copy_framework_into_repo(
    target_root: Path,
    *,
    tool_path: str,
    cross_model: bool,
    push_policy: str = "no_push",
    repo_posture: str = "private_may_publish",
    profile: str = "light",
) -> list[str]:
    """Atomically copy SwarmCNS framework files into ``target_root/cns/`` (or existing legacy ``eos/``) and write ``CNS_MANIFEST.json``."""
    fw_dir = resolve_framework_dir()
    instr_dir = resolve_instructions_dir(fw_dir)
    runtime_rel = (
        "eos"
        if ((target_root / "eos" / "epic.py").is_file() and not (target_root / "cns").exists())
        else "cns"
    )
    eff_tool_path = "eos/epic.py" if (runtime_rel == "eos" and tool_path == "cns/epic.py") else tool_path
    target_cns = target_root / runtime_rel
    if target_cns.is_symlink():
        raise ValueError(f"Refusing symlinked {runtime_rel}/ directory: {target_cns}")
    target_cns.mkdir(parents=True, exist_ok=True)

    written: list[str] = []
    file_sha256: dict[str, str] = {}

    for src in sorted(fw_dir.rglob("*")):
        rel = src.relative_to(fw_dir)
        rel_posix = rel.as_posix()
        if (
            "__pycache__" in src.parts
            or (rel.parts and rel.parts[0] in _SKIP_COPY_TOP_DIRS)
            or src.is_symlink()
            or src.suffix in (".pyc", ".pyo")
            or src.name in _SKIP_COPY_FILENAMES
            or src.name.startswith("._")
            or (instr_dir is not None and rel_posix in ("CNS_AGENT_RULES.md", "EPIC_DEVELOPMENT_DISCIPLINE.md"))
        ):
            continue
        dest = target_cns / rel
        if src.is_dir():
            dest.mkdir(parents=True, exist_ok=True)
            continue
        if not src.is_file():
            continue
        if dest.is_symlink():
            raise ValueError(f"Refusing symlinked framework destination: {dest}")
        data = src.read_bytes()
        _atomic_copy_bytes(dest, data)
        written.append(f"{runtime_rel}/{rel_posix}")
        if not _is_excluded_from_manifest(rel_posix):
            file_sha256[rel_posix] = hashlib.sha256(data).hexdigest()

    if instr_dir is not None:
        for extra_name in ("CNS_AGENT_RULES.md", "EPIC_DEVELOPMENT_DISCIPLINE.md"):
            extra_src = instr_dir / extra_name
            if extra_src.is_file() and not extra_src.is_symlink():
                dest = target_cns / extra_name
                if dest.is_symlink():
                    raise ValueError(f"Refusing symlinked instruction destination: {dest}")
                data = extra_src.read_bytes()
                _atomic_copy_bytes(dest, data)
                written.append(f"{runtime_rel}/{extra_name}")
                file_sha256[extra_name] = hashlib.sha256(data).hexdigest()

        agents_ex = instr_dir / "AGENTS.example.md"
        if agents_ex.is_file() and not agents_ex.is_symlink():
            guide_name = "AGENTS.eos.example.md" if (runtime_rel == "eos" and (target_root / "AGENTS.eos.example.md").exists()) else "AGENTS.cns.example.md"
            guide_dest = target_root / guide_name
            if not guide_dest.exists() and not guide_dest.is_symlink():
                guide_text = agents_ex.read_text(encoding="utf-8").replace("framework/", f"{runtime_rel}/")
                atomic_write_text(guide_dest, guide_text, encoding="utf-8")
                written.append(guide_name)

    cfg_dest = target_cns / "cns_repo_config.yaml"
    legacy_cfg = target_cns / "eos_repo_config.yaml"
    if cfg_dest.is_symlink():
        raise ValueError(f"Refusing symlinked config destination: {cfg_dest}")
    if not cfg_dest.exists() and not legacy_cfg.exists():
        cfg_text = _build_repo_config_yaml(
            target_root,
            tool_path=eff_tool_path,
            cross_model=cross_model,
            push_policy=push_policy,
            repo_posture=repo_posture,
            profile=profile,
        )
        atomic_write_text(cfg_dest, cfg_text, encoding="utf-8")
        written.append(f"{runtime_rel}/cns_repo_config.yaml")

    manifest_payload = {
        "schema_version": 1,
        "cns_version": CNS_VERSION,
        "installed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "upstream_repo": DEFAULT_UPSTREAM_REPO,
        "file_sha256": file_sha256,
    }
    manifest_dest = target_cns / MANIFEST_FILENAME
    atomic_write_text(
        manifest_dest,
        json.dumps(manifest_payload, indent=2) + "\n",
        encoding="utf-8",
    )
    written.append(f"{runtime_rel}/{MANIFEST_FILENAME}")
    return written


def _ensure_gitignore_entries(target_root: Path) -> bool:
    gi_path = target_root / ".gitignore"
    if gi_path.is_symlink():
        raise ValueError(f"Refusing symlinked .gitignore: {gi_path}")
    existing = gi_path.read_text(encoding="utf-8") if gi_path.is_file() else ""
    existing_lines = {line.strip() for line in existing.splitlines() if line.strip()}
    missing = [entry for entry in REQUIRED_GITIGNORE_ENTRIES if entry not in existing_lines]
    if not missing:
        return False
    prefix = existing
    if prefix and not prefix.endswith("\n"):
        prefix += "\n"
    if prefix and not prefix.endswith("\n\n"):
        prefix += "\n"
    addition = "# SwarmCNS local runtime & private artifacts\n" + "\n".join(missing) + "\n"
    atomic_write_text(gi_path, prefix + addition, encoding="utf-8")
    return True


def _scaffold_starter_epic(target_root: Path, xray: dict[str, Any]) -> dict[str, Any]:
    """Create ``specs/CNS_HOME.md`` and an initial onboarding epic when none exist yet."""
    import epic as epic_mod

    specs_dir = target_root / "specs"
    if specs_dir.is_symlink():
        raise ValueError(f"Refusing symlinked specs/ directory: {specs_dir}")
    specs_dir.mkdir(parents=True, exist_ok=True)

    home_path = specs_dir / "CNS_HOME.md"
    legacy_home_path = specs_dir / "EOS_HOME.md"
    if home_path.is_symlink():
        raise ValueError(f"Refusing symlinked {home_path}")

    if xray.get("existing_epics"):
        first_epic = str(xray["existing_epics"][0])
        if not home_path.exists() and not legacy_home_path.exists():
            atomic_write_text(
                home_path,
                "# SwarmCNS Home\n\n"
                f"- **Active Epic:** `{first_epic}`\n"
                "- **Dashboard:** `python3 cns/epic.py site serve --writable --port 8765`\n",
                encoding="utf-8",
            )
        return {"created": False, "epic_dir": first_epic, "cards": []}

    raw_candidates: list[dict[str, Any]] = []
    if xray.get("todo_scan_enabled"):
        raw_candidates.extend(xray.get("todos") or [])
    raw_candidates.extend(xray.get("roadmap_items") or [])

    policy = cns_privacy.load_privacy_policy(target_root)
    safe_items: list[dict[str, Any]] = []
    for item in raw_candidates[:8]:
        tags = ["onboarding", "xray", str(item.get("kind") or "todo").lower()]
        matches_priv = cns_privacy.card_matches_private_policy(
            visibility="public",
            tags=tags,
            policy=policy,
            repo_root=target_root,
        )
        gate = cns_privacy.evaluate_card_privacy_gate(
            matches_private_policy=matches_priv,
            target_is_private_stream=False,
            target_is_gitignored=False,
            is_staged_or_tracked=False,
            auto_redirect_enabled=False,
        )
        if gate != "allow_tracked":
            continue
        safe_items.append(item)

    starter_id = "EPIC_001_XRY" if safe_items else "EPIC_000_CNS"
    starter_dir = specs_dir / starter_id
    if starter_dir.exists() or starter_dir.is_symlink():
        return {"created": False, "epic_dir": f"specs/{starter_id}", "cards": []}

    epic_title = (
        f"{xray.get('project_name') or target_root.name} — Initial SwarmCNS Onboarding & X-Ray"
        if safe_items
        else "SwarmCNS Setup & Onboarding"
    )
    epic_mod.init_epic(
        starter_dir,
        starter_id,
        epic_title,
        light=False,
        scope="Starter onboarding epic generated by `cns init`.",
    )
    ep = epic_mod.load_epic(starter_dir)
    created_cards: list[str] = []

    if safe_items:
        for idx, item in enumerate(safe_items[:5], 1):
            cid = f"S1-{idx:02d}"
            title_clean, _ = _redact_xray_text(str(item.get("text") or "Follow up item"), repo_root=target_root)
            src_ref = f"{item.get('file', 'repo')}:{item.get('line', 1)}"
            epic_mod.new_card(
                ep,
                cid,
                title_clean or f"Follow up {src_ref}",
                "S1",
                depends_on=[],
                decisions=[],
                spec=[],
                evidence=[str(item.get("file") or "README.md")],
                scope=f"Discovered via `cns init` X-Ray at `{src_ref}`: {title_clean}",
                status="todo",
                tags=["onboarding", "xray"],
            )
            created_cards.append(cid)
    else:
        epic_mod.new_card(
            ep,
            "S1-01",
            "Review cns/cns_repo_config.yaml and agent rule wiring",
            "S1",
            depends_on=[],
            decisions=[],
            spec=[],
            evidence=["cns/cns_repo_config.yaml"],
            scope="Verify repo_id, push_policy, skeptic settings, and rule markers.",
            status="todo",
            tags=["cns", "onboarding"],
        )
        epic_mod.new_card(
            ep,
            "S1-02",
            "Start your first feature or bugfix epic",
            "S1",
            depends_on=["S1-01"],
            decisions=[],
            spec=[],
            evidence=["specs/CNS_HOME.md"],
            scope="Create specs/EPIC_001_<XXX> via `python3 cns/epic.py init --id EPIC_001_<XXX> --title ...`.",
            status="todo",
            tags=["cns", "onboarding"],
        )
        created_cards = ["S1-01", "S1-02"]

    epic_mod.render_epic(ep)
    epic_mod.update_state(ep)

    if not home_path.exists() and not legacy_home_path.exists():
        atomic_write_text(
            home_path,
            "# SwarmCNS Home\n\n"
            "Short entrypoint for humans and AI agents. Rehydrate from here and the active epic's `_cns/STATE.md`.\n\n"
            "## Active Epic\n\n"
            f"- **Epic:** `specs/{starter_id}` — {epic_title}\n"
            f"- **Next authorized action:** Claim `{created_cards[0]}` via `python3 cns/epic.py claim {created_cards[0]} --agent <you> --epic specs/{starter_id}`.\n"
            "- **Dashboard:** `python3 cns/epic.py site serve --writable --port 8765`\n",
            encoding="utf-8",
        )

    return {"created": True, "epic_dir": f"specs/{starter_id}", "cards": created_cards}


def _verify_repo_after_apply(target_root: Path, starter_epic_rel: str | None) -> dict[str, Any]:
    import epic as epic_mod

    lint_rep = cns_rules_lint.lint_repo_rules(target_root, include_global=False)
    val_ok = True
    val_errors: list[str] = []
    if starter_epic_rel:
        ep_dir = target_root / starter_epic_rel
        if (cns_config.resolve_epic_meta_dir(ep_dir) / "EPIC.md").is_file():
            ep = epic_mod.load_epic(ep_dir)
            chk_rc, _chk_lines = epic_mod.run_checkpoint(ep)
            rep = epic_mod.validate(ep, strict=True)
            val_ok = bool(rep.ok and chk_rc == 0)
            val_errors = list(rep.errors)
    return {
        "lint_ok": bool(lint_rep.get("ok")),
        "lint_strict_ok": bool(lint_rep.get("strict_ok")),
        "lint_findings": list(lint_rep.get("findings") or []),
        "validate_ok": val_ok,
        "validate_errors": val_errors,
    }


def _plan_apply_actions(target_root: Path, xray: dict[str, Any]) -> list[str]:
    runtime_rel = "eos" if ((target_root / "eos" / "epic.py").is_file() and not (target_root / "cns").exists()) else "cns"
    planned = [f"{runtime_rel}/ (SwarmCNS framework runtime + CNS_MANIFEST.json)", f"{runtime_rel}/cns_repo_config.yaml", ".gitignore"]
    for rel in xray.get("rule_targets") or ["AGENTS.md"]:
        planned.append(f"{rel} (wrapped in {cns_clients.CNS_MARKER_START} ... {cns_clients.CNS_MARKER_END})")
    if not xray.get("existing_epics"):
        planned.append("specs/CNS_HOME.md")
        starter_id = "EPIC_001_XRY" if (xray.get("todo_scan_enabled") and xray.get("todos")) or xray.get("roadmap_items") else "EPIC_000_CNS"
        planned.append(f"specs/{starter_id}/")
    return planned


def _uninstall_repo_eos(target_root: Path, xray: dict[str, Any]) -> dict[str, Any]:
    """Reversibly strip SwarmCNS marker blocks and remove installed runtime files without touching user prose or specs."""
    removed_files: list[str] = []
    updated_files: list[str] = []

    dedicated_rules = (".cursor/rules/cns.mdc", ".cursor/rules/eos.mdc", ".roo/rules/cns.md", ".roo/rules/eos.md")
    for rel in xray.get("rule_targets") or []:
        p = target_root / rel
        if not p.is_file() or p.is_symlink():
            continue
        orig = p.read_text(encoding="utf-8")
        state = cns_clients.inspect_marker_state(orig)
        if state == "malformed":
            raise cns_clients.MarkerRuleError(f"Malformed SwarmCNS markers in {rel}; aborting uninstall.")
        if state == "absent":
            continue
        stripped = cns_clients.remove_marker_rule(orig)
        is_dedicated_empty = (
            rel in dedicated_rules
            and (not stripped.strip() or stripped.strip() == _CURSOR_RULE_FRONTMATTER.strip())
        )
        if stripped == "" or is_dedicated_empty:
            p.resolve().unlink()
            removed_files.append(rel)
            if rel in dedicated_rules:
                try:
                    p.parent.rmdir()
                    p.parent.parent.rmdir()
                except OSError:
                    pass
        else:
            atomic_write_text(p, stripped, encoding="utf-8")
            updated_files.append(rel)

    for guide_name in ("AGENTS.cns.example.md", "AGENTS.eos.example.md"):
        guide = target_root / guide_name
        if guide.is_file() and not guide.is_symlink():
            guide.resolve().unlink()
            removed_files.append(guide_name)

    fw_dir = resolve_framework_dir()
    for runtime_rel in ("cns", "eos"):
        cns_dir = target_root / runtime_rel
        if cns_dir.is_dir() and not cns_dir.is_symlink():
            cns_res = cns_dir.resolve()
            # Remove only SwarmCNS-managed manifest files + config/manifest, then prune empty dirs
            known_rels: set[str] = {
                MANIFEST_FILENAME,
                "EOS_MANIFEST.json",
                "cns_repo_config.yaml",
                "eos_repo_config.yaml",
                "CNS_AGENT_RULES.md",
                "EOS_AGENT_RULES.md",
                "EPIC_DEVELOPMENT_DISCIPLINE.md",
            }
            for m_name in (MANIFEST_FILENAME, "EOS_MANIFEST.json"):
                manifest_path = cns_dir / m_name
                if manifest_path.is_file() and not manifest_path.is_symlink():
                    try:
                        m_data = json.loads(manifest_path.read_text(encoding="utf-8"))
                        if isinstance(m_data, dict) and isinstance(m_data.get("file_sha256"), dict):
                            known_rels.update(str(k) for k in m_data["file_sha256"].keys())
                    except (OSError, ValueError):
                        pass
            for src in fw_dir.rglob("*"):
                if src.is_file() and not src.is_symlink() and "__pycache__" not in src.parts:
                    known_rels.add(src.relative_to(fw_dir).as_posix())

            for rel_cns in sorted(known_rels):
                cand = cns_dir / rel_cns
                if cand.is_symlink() or not cand.is_file():
                    continue
                cand_res = cand.resolve()
                if cand_res.is_relative_to(cns_res):
                    cand_res.unlink()
                    removed_files.append(f"{runtime_rel}/{rel_cns}")

            # Prune __pycache__ and empty directories inside runtime dir
            for dirpath, dirnames, filenames in os.walk(cns_res, topdown=False, followlinks=False):
                cur = Path(dirpath)
                if cur.name == "__pycache__":
                    for fn in filenames:
                        fp = cur / fn
                        if not fp.is_symlink() and fp.resolve().is_relative_to(cns_res):
                            fp.unlink()
                try:
                    cur.rmdir()
                except OSError:
                    pass

    return {
        "removed_files": removed_files,
        "updated_files": updated_files,
        "preserved_specs": xray.get("existing_epics") or [],
    }


def _launch_dashboard_best_effort(target_root: Path, *, port: int = 8765, serve_fn: Callable[..., Any] | None = None) -> None:
    if serve_fn is not None:
        serve_fn(target_root, port=port, writable=True, open_browser=True)
        return
    import cns_site

    try:
        cns_site.serve_site(target_root, port=port, writable=True, open_browser=True)
    except OSError:
        cns_site.serve_site(target_root, port=0, writable=True, open_browser=True)


def run_repo_init(
    repo_root: Path | str,
    *,
    dry_run: bool = False,
    yes: bool = False,
    trial: bool = False,
    uninstall: bool = False,
    scan_todos: bool = False,
    cross_model: bool | None = None,
    posture: str | None = None,
    profile: str = "light",
    no_open: bool = False,
    allow_non_git: bool = False,
    tool_path: str = "cns/epic.py",
    home_dir: Path | str | None = None,
    is_tty: bool | None = None,
    input_fn: Callable[[str], str] | None = None,
    port: int = 8765,
    serve_fn: Callable[..., Any] | None = None,
    install_services: bool | None = None,
    services: Sequence[str] | str | None = None,
    service_os: str | None = None,
    service_target_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Run 10-second Repo X-Ray and reversible onboarding (or dry-run / trial / uninstall)."""
    validate_tool_path(tool_path)
    clean_profile = str(profile or "light").strip().lower()
    if clean_profile not in ("light", "full"):
        return {
            "ok": False,
            "status": "refused",
            "exit_code": 2,
            "gate": "refuse_invalid_profile",
            "error": f"Invalid --profile {profile!r}; expected 'light' or 'full'.",
        }
    explicit_posture: str | None = None
    if posture is not None:
        clean_posture = str(posture).strip().lower()
        if clean_posture not in cns_privacy.VALID_REPO_POSTURES:
            return {
                "ok": False,
                "status": "refused",
                "exit_code": 2,
                "gate": "refuse_invalid_posture",
                "error": (
                    f"Invalid --posture {posture!r}; expected one of "
                    f"{', '.join(cns_privacy.VALID_REPO_POSTURES)}."
                ),
            }
        explicit_posture = clean_posture
    raw_root = Path(repo_root).expanduser()
    if not raw_root.exists() and not raw_root.is_symlink():
        return {
            "ok": False,
            "status": "error",
            "exit_code": 2,
            "gate": "refuse_missing",
            "error": f"Repository directory does not exist: {raw_root}",
        }

    eff_tty = bool(is_tty) if is_tty is not None else False  # caller checks sys.stdin.isatty() unless passed
    if is_tty is None:
        import sys
        eff_tty = bool(sys.stdin.isatty() and sys.stdout.isatty())

    init_mode = (
        "dry_run"
        if dry_run
        else ("uninstall" if uninstall else ("yes" if yes else "interactive"))
    )

    xray = xray_repo(raw_root, scan_todos=scan_todos, home_dir=home_dir)
    resolved_root = Path(xray["repo_root"])

    gate = evaluate_init_target_gate(
        target_is_git=bool(xray["is_git"]),
        target_is_symlink=bool(xray["target_is_symlink"]),
        marker_state=str(xray["marker_state"]),
        is_tty=eff_tty,
        init_mode=init_mode,
    )

    if gate == "refuse_symlink":
        return {
            "ok": False,
            "status": "refused",
            "exit_code": 2,
            "gate": gate,
            "xray": xray,
            "error": f"Refusing symlinked target or EOS/rule path inside {raw_root}.",
        }
    if gate == "refuse_malformed_markers":
        return {
            "ok": False,
            "status": "refused",
            "exit_code": 2,
            "gate": gate,
            "xray": xray,
            "error": (
                "Malformed, unpaired, or nested <!-- cns:start --> / <!-- cns:end --> markers detected; "
                "fix markers manually before re-running `eos init`."
            ),
        }
    if gate == "refuse_non_tty_without_yes":
        return {
            "ok": False,
            "status": "refused",
            "exit_code": 2,
            "gate": gate,
            "xray": xray,
            "error": "Non-interactive terminal detected. Pass --dry-run to preview or --yes to apply non-interactively.",
        }

    prompt_reader = input_fn or builtins.input

    if trial and not xray["is_git"]:
        return {
            "ok": False,
            "status": "refused",
            "exit_code": 2,
            "gate": gate,
            "xray": xray,
            "error": "--trial requires a Git repository so a local sibling clone can be created safely.",
        }

    if not xray["is_git"] and not dry_run and not uninstall:
        if allow_non_git:
            pass
        elif eff_tty and init_mode == "interactive":
            ans = prompt_reader("Target directory is not a Git repository. Initialize Git (`git init`) now? [y/N]: ")
            if ans.strip().lower() in ("y", "yes"):
                subprocess.run(["git", "init", "-b", "main"], cwd=str(resolved_root), capture_output=True, check=True)
                xray = xray_repo(resolved_root, scan_todos=scan_todos, home_dir=home_dir)
                gate = evaluate_init_target_gate(
                    target_is_git=bool(xray["is_git"]),
                    target_is_symlink=bool(xray["target_is_symlink"]),
                    marker_state=str(xray["marker_state"]),
                    is_tty=eff_tty,
                    init_mode=init_mode,
                )
            else:
                return {
                    "ok": False,
                    "status": "aborted",
                    "exit_code": 2,
                    "gate": gate,
                    "xray": xray,
                    "error": "Aborted: target is not a Git repository (pass --allow-non-git or run `git init`).",
                }
        else:
            return {
                "ok": False,
                "status": "refused",
                "exit_code": 2,
                "gate": gate,
                "xray": xray,
                "error": "Target directory is not a Git repository. Run `git init`, pass --dry-run, or pass --allow-non-git.",
            }

    if dry_run:
        trial_dir = resolved_root.parent / f"{resolved_root.name}-cns-trial" if trial else None
        planned = _plan_apply_actions(trial_dir or resolved_root, xray)
        svc_preview: dict[str, Any] | None = None
        if install_services:
            import cns_service as _eos_service  # noqa: PLC0415

            svc_preview = _eos_service.install_services(
                resolved_root,
                os_name=service_os,
                services=services,
                target_dir=service_target_dir,
                home_dir=home_dir,
                dry_run=True,
                port=port,
            )
            for svc_item in svc_preview.get("services") or []:
                planned.append(f"service:{svc_item['service']} -> {svc_item['dest_path']}")
        preview_posture = explicit_posture or str((xray.get("posture_info") or {}).get("posture") or "private_may_publish")
        preview_banner = cns_privacy.format_posture_banner(
            resolved_root,
            policy={
                "repo_posture": preview_posture,
                "repo_posture_source": "cli" if explicit_posture else (xray.get("posture_info") or {}).get("source", "inferred"),
            },
        )
        return {
            "ok": True,
            "status": "dry_run",
            "exit_code": 0,
            "gate": gate,
            "xray": xray,
            "trial": bool(trial),
            "trial_dir": str(trial_dir) if trial_dir else None,
            "planned_files": planned,
            "cross_model": bool(cross_model) if cross_model is not None else False,
            "repo_posture": preview_posture,
            "posture_info": xray.get("posture_info"),
            "posture_banner": preview_banner,
            "install_services": bool(install_services),
            "service_preview": svc_preview,
            "autopilot_advisory": AUTOPILOT_COST_ADVISORY,
            "message": f"Dry run preview complete for {resolved_root.name}: zero files modified.",
        }

    if uninstall:
        res_un = _uninstall_repo_eos(resolved_root, xray)
        return {
            "ok": True,
            "status": "uninstalled",
            "exit_code": 0,
            "gate": gate,
            "xray": xray,
            **res_un,
            "message": f"Reversibly removed EOS markers and runtime files from {resolved_root}.",
        }

    # Resolve interactive confirmations & Cross-Model Writer != Auditor opt-in
    if cross_model is None:
        if clean_profile == "full":
            eff_cross_model = True
        elif eff_tty and init_mode == "interactive":
            cm_ans = prompt_reader(
                "Enable Cross-Model Writer != Auditor QA (`skeptic.require_different_model_family: true`)? [y/N]: "
            )
            eff_cross_model = cm_ans.strip().lower() in ("y", "yes")
        else:
            eff_cross_model = False
    else:
        eff_cross_model = bool(cross_model)

    if eff_tty and init_mode == "interactive" and not trial:
        apply_ans = prompt_reader(f"Apply EOS onboarding setup to {resolved_root}? [Y/n]: ")
        if apply_ans.strip().lower() in ("n", "no"):
            return {
                "ok": False,
                "status": "aborted",
                "exit_code": 0,
                "gate": gate,
                "xray": xray,
                "message": "EOS init cancelled by user; zero files modified.",
            }

    # Strictly opt-in background service consent (never silent in non-interactive/--yes runs; defaults to N)
    services_prompt_defaulted = False
    if install_services is None:
        if eff_tty and init_mode == "interactive" and not trial:
            svc_prompt = (
                "Optional OS background services (watcher, reflex, dashboard) auto-start across reboots, "
                "poll email/inbox queues, and run $0 Autopilot reflexes on wake.\n"
                "Note: Local polling and Autopilot pause while your machine sleeps or is offline "
                "(inbound Gmail/GitHub items queue upstream and catch up on wake).\n"
                "Install opt-in user background services now? [y/N]: "
            )
            try:
                svc_ans = prompt_reader(svc_prompt)
                eff_install_services = svc_ans.strip().lower() in ("y", "yes")
            except (EOFError, StopIteration):
                eff_install_services = False
                services_prompt_defaulted = True
        else:
            eff_install_services = False
    else:
        eff_install_services = bool(install_services)

    posture_info = dict(xray.get("posture_info") or {})
    default_posture = str(posture_info.get("posture") or posture_info.get("inferred_default") or "private_may_publish")
    if explicit_posture is not None:
        eff_posture = explicit_posture
        posture_source = "cli"
    elif eff_tty and init_mode == "interactive" and not trial:
        oss_note = (
            f" OSS signals: {', '.join(posture_info.get('oss_signals') or [])}."
            if posture_info.get("oss_signals")
            else ""
        )
        remote_note = "Git remote detected" if posture_info.get("has_remote") else "No Git remote detected"
        posture_prompt = (
            f"Privacy posture ({remote_note}.{oss_note} Default={default_posture}):\n"
            "  1=public  2=private_may_publish  3=private_team  4=local_only\n"
            f"Select posture [1-4/name, Enter={default_posture}]: "
        )
        _num_map = {
            "1": "public",
            "2": "private_may_publish",
            "3": "private_team",
            "4": "local_only",
        }
        try:
            p_ans = prompt_reader(posture_prompt).strip().lower()
            if not p_ans:
                eff_posture = default_posture
                posture_source = str(posture_info.get("source") or "inferred")
            elif p_ans in _num_map:
                eff_posture = _num_map[p_ans]
                posture_source = "interactive"
            elif p_ans in cns_privacy.VALID_REPO_POSTURES:
                eff_posture = p_ans
                posture_source = "interactive"
            else:
                eff_posture = default_posture
                posture_source = str(posture_info.get("source") or "inferred")
        except (EOFError, StopIteration):
            eff_posture = default_posture
            posture_source = str(posture_info.get("source") or "inferred")
    else:
        eff_posture = default_posture
        posture_source = str(posture_info.get("source") or "inferred")

    target_root = resolved_root
    trial_dir_str: str | None = None
    if trial:
        trial_dir = resolved_root.parent / f"{resolved_root.name}-cns-trial"
        if trial_dir.exists() or trial_dir.is_symlink():
            return {
                "ok": False,
                "status": "refused",
                "exit_code": 2,
                "gate": gate,
                "xray": xray,
                "error": f"Trial directory already exists: {trial_dir}. Remove or rename it before re-running --trial.",
            }
        clone_proc = subprocess.run(
            ["git", "clone", "--local", str(resolved_root), str(trial_dir)],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
        if clone_proc.returncode != 0:
            return {
                "ok": False,
                "status": "error",
                "exit_code": 1,
                "gate": gate,
                "xray": xray,
                "error": f"Failed to create trial clone {trial_dir}: {clone_proc.stderr.strip()}",
            }
        target_root = trial_dir.resolve()
        trial_dir_str = str(target_root)

    # Pre-flight all rule files in memory BEFORE mutating disk
    rule_targets = list(xray.get("rule_targets") or ["AGENTS.md"])
    prepared_rules: list[tuple[Path, str, str]] = []
    for rel in rule_targets:
        dest = target_root / rel
        if dest.is_symlink():
            return {
                "ok": False,
                "status": "refused",
                "exit_code": 2,
                "gate": "refuse_symlink",
                "xray": xray,
                "error": f"Refusing symlinked rule file: {dest}",
            }
        existing_txt = dest.read_text(encoding="utf-8") if dest.is_file() else ""
        try:
            updated_txt = build_rule_file_content(rel, existing_txt)
        except (ValueError, cns_clients.MarkerRuleError) as exc:
            return {
                "ok": False,
                "status": "refused",
                "exit_code": 2,
                "gate": gate,
                "xray": xray,
                "error": str(exc),
            }
        prepared_rules.append((dest, rel, updated_txt))

    written_files = _copy_framework_into_repo(
        target_root,
        tool_path=tool_path,
        cross_model=eff_cross_model,
        push_policy="no_push",
        repo_posture=eff_posture,
        profile=clean_profile,
    )
    if _ensure_gitignore_entries(target_root):
        written_files.append(".gitignore")

    ledger_override: Path | None = None
    exceptions_override: Path | None = None
    if (
        home_dir is not None
        and not cns_config.get_env("CNS_HOME", "EOS_HOME")
        and not cns_config.get_env("CNS_GLOBAL_HOME", "EOS_GLOBAL_HOME")
    ):
        resolved_h = Path(home_dir).expanduser().resolve()
        mg_home = resolved_h / ".cns"
        eos_home = resolved_h / ".eos"
        eff_home_dir = eos_home if (not mg_home.exists() and eos_home.exists()) else mg_home
        ledger_override = eff_home_dir / "repo_privacy_ledger.json"
        exceptions_override = eff_home_dir / "privacy_exceptions.json"
    pin_result = cns_privacy.pin_repo_privacy_posture(
        target_root,
        eff_posture,
        by="cns_init",
        ledger_path=ledger_override,
        update_config=(explicit_posture is not None or posture_source == "interactive"),
    )
    posture_banner = cns_privacy.format_posture_banner(
        target_root,
        policy={
            "repo_posture": eff_posture,
            "repo_posture_source": posture_source,
        },
        ledger_path=ledger_override,
        exceptions_path=exceptions_override,
    )

    for dest, rel, updated_txt in prepared_rules:
        dest.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(dest, updated_txt, encoding="utf-8")
        written_files.append(rel)

    target_xray = xray_repo(target_root, scan_todos=scan_todos, home_dir=home_dir)
    starter_res = _scaffold_starter_epic(target_root, target_xray)
    verify_res = _verify_repo_after_apply(target_root, starter_res.get("epic_dir"))

    services_result: dict[str, Any] | None = None
    if eff_install_services:
        import cns_service as _eos_service  # noqa: PLC0415

        services_result = _eos_service.install_services(
            target_root,
            os_name=service_os,
            services=services,
            target_dir=service_target_dir,
            home_dir=home_dir,
            dry_run=False,
            port=port,
        )

    should_open = (
        not no_open
        and eff_tty
        and not os.environ.get("CI")
        and not os.environ.get("SSH_CONNECTION")
        and not trial
    )
    if should_open:
        _launch_dashboard_best_effort(target_root, port=port, serve_fn=serve_fn)

    badge_md = build_verified_badge_snippet(resolved_root)
    starter_epic_dir = str(starter_res.get("epic_dir") or "specs/EPIC_001_...")
    next_steps = (
        [
            f"python3 {trial_dir_str}/cns/epic.py site serve --writable --port 8766",
            f"python3 {trial_dir_str}/cns/epic.py ready --epic {starter_epic_dir}",
            f"python3 {trial_dir_str}/cns/epic.py mcp config --client claude",
        ]
        if trial
        else [
            "cns ui --port 8766",
            f"cns ready --epic {starter_epic_dir}",
            "cns mcp config --client <claude|cursor|codex|antigravity>",
        ]
    )

    return {
        "ok": True,
        "status": "trial_applied" if trial else "applied",
        "exit_code": 0,
        "gate": gate,
        "repo_root": str(target_root),
        "original_repo_root": str(resolved_root),
        "trial": bool(trial),
        "trial_dir": trial_dir_str,
        "profile": clean_profile,
        "cross_model": eff_cross_model,
        "cross_model_hint": (
            None
            if eff_cross_model or is_hint_dismissed(target_root, "cross_model_qa")
            else CROSS_MODEL_DISCOVERY_HINT
        ),
        "repo_posture": eff_posture,
        "posture_info": posture_info,
        "posture_pin": pin_result,
        "posture_banner": posture_banner,
        "install_services": eff_install_services,
        "services_prompt_defaulted": services_prompt_defaulted,
        "services_result": services_result,
        "tool_path": tool_path,
        "xray": xray,
        "written_files": written_files,
        "starter_epic": starter_res,
        "verification": verify_res,
        "dashboard_opened": bool(should_open),
        "verified_badge_markdown": badge_md,
        "autopilot_advisory": AUTOPILOT_COST_ADVISORY,
        "next_steps": next_steps,
        "message": (
            f"Initialized SwarmCNS trial copy at {target_root} (original repo untouched)."
            if trial
            else f"Initialized SwarmCNS v{CNS_VERSION} cleanly at {target_root}."
        ),
    }


_GITHUB_SCHEME_REMOTE_RE = re.compile(
    r"^(?:https?|ssh|git)://(?:[^/@\s]+@)?github\.com(?::\d{1,5})?/([A-Za-z0-9._-]+)/([A-Za-z0-9._-]+?)(?:\.git)?/?$",
    re.IGNORECASE,
)
_GITHUB_SCP_REMOTE_RE = re.compile(
    r"^git@github\.com:/?([A-Za-z0-9._-]+)/([A-Za-z0-9._-]+?)(?:\.git)?/?$",
    re.IGNORECASE,
)


def _parse_github_owner_repo(raw_url: str) -> str | None:
    """Extract ``owner/repo`` from a GitHub HTTPS, SSH, git://, or SCP remote URL without network imports."""
    s = str(raw_url or "").strip()
    if not s:
        return None
    m = _GITHUB_SCHEME_REMOTE_RE.match(s) or _GITHUB_SCP_REMOTE_RE.match(s)
    if not m:
        return None
    owner, repo = m.group(1), m.group(2)
    if not owner or not repo:
        return None
    return f"{owner}/{repo}"


def build_verified_badge_snippet(repo_root: Path | str, *, workflow_file: str = "cns-pr-proof.yml") -> str:
    """Return a copy-ready Markdown ``Verified by SwarmCNS`` live GitHub Actions badge for ``README.md``.

    Purely offline (reads local ``git remote get-url origin`` if present, falling back to
    ``<owner>/<repo>`` placeholders when no GitHub remote is configured).
    """
    owner_repo = "<owner>/<repo>"
    try:
        proc = subprocess.run(
            ["git", "-C", str(Path(repo_root).expanduser().resolve()), "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode == 0:
            parsed_repo = _parse_github_owner_repo(proc.stdout.strip())
            if parsed_repo:
                owner_repo = parsed_repo
    except (OSError, subprocess.SubprocessError):
        pass
    safe_wf = re.sub(r"[^A-Za-z0-9._-]+", "", str(workflow_file or "cns-pr-proof.yml")) or "cns-pr-proof.yml"
    badge_img = f"https://github.com/{owner_repo}/actions/workflows/{safe_wf}/badge.svg"
    return f"[![Verified by SwarmCNS]({badge_img})](https://github.com/{DEFAULT_UPSTREAM_REPO})"


def format_init_summary(result: dict[str, Any]) -> str:
    """Format ``run_repo_init()`` output for concise human-readable terminal display."""
    lines: list[str] = [str(result.get("message") or result.get("error") or result.get("status") or "")]
    xray = result.get("xray")
    if isinstance(xray, dict):
        clients = [str(c.get("display_name") or c.get("client_id")) for c in xray.get("detected_clients") or []]
        lines.append(f"  IDEs detected:  {', '.join(clients) if clients else 'none'}")
        lines.append(f"  Rule targets:   {', '.join(xray.get('rule_targets') or [])}")
        lint_counts = (xray.get("rule_lint") or {}).get("counts") or {}
        lines.append(
            f"  Rule lint:      {lint_counts.get('errors', 0)} error(s), {lint_counts.get('warnings', 0)} warning(s)"
        )
        if xray.get("profiler_hints"):
            hint_strs = [
                f"{h['stack']}: {', '.join(h['tools'])}"
                for h in xray["profiler_hints"]
                if isinstance(h, dict) and h.get("stack") and h.get("tools")
            ]
            if hint_strs:
                lines.append(f"  Profiler hints: {'; '.join(hint_strs)}")
        if xray.get("todo_scan_enabled"):
            lines.append(
                f"  TODO X-Ray:     {len(xray.get('todos') or [])} item(s) from {xray.get('todo_files_scanned', 0)} file(s)"
            )
    if result.get("planned_files"):
        lines.append("  Planned files:")
        for pf in result["planned_files"]:
            lines.append(f"    - {pf}")
    if result.get("written_files"):
        lines.append(f"  Files written:  {len(result['written_files'])}")
    if result.get("starter_epic") and isinstance(result["starter_epic"], dict):
        ep = result["starter_epic"]
        lines.append(f"  Starter epic:   {ep.get('epic_dir')} ({len(ep.get('cards') or [])} card(s))")
    if result.get("verified_badge_markdown"):
        lines.append(f"  README badge:   {result['verified_badge_markdown']}")
    if result.get("services_result") and isinstance(result["services_result"], dict):
        sr = result["services_result"]
        lines.append(
            f"  Services:       installed {sr.get('count', 0)} ({sr.get('os_name')}) -> {sr.get('target_dir')}"
        )
    elif result.get("service_preview") and isinstance(result["service_preview"], dict):
        sp = result["service_preview"]
        lines.append(
            f"  Service preview:{sp.get('count', 0)} ({sp.get('os_name')}) -> {sp.get('target_dir')}"
        )
    if result.get("posture_banner"):
        for b_line in str(result["posture_banner"]).splitlines():
            lines.append(f"  {b_line}")
    if result.get("trial_dir"):
        lines.append(f"  Trial copy:     {result['trial_dir']}")
        lines.append(f"  Launch UI:      python3 {result['trial_dir']}/cns/epic.py site serve --writable --port 8766")
    elif result.get("status") == "applied":
        starter = result.get("starter_epic") if isinstance(result.get("starter_epic"), dict) else {}
        epic_dir = str(starter.get("epic_dir") or "specs/EPIC_001_...")
        lines.append("  Next 3 Steps:")
        lines.append("    1. Launch live UI:   cns ui --port 8766")
        lines.append(f"    2. View ready cards: cns ready --epic {epic_dir}")
        lines.append("    3. Wire IDE / MCP:   cns mcp config --client <claude|cursor|codex|antigravity>")
    if result.get("profile"):
        lines.append(f"  Profile:        {result['profile']}")
    if result.get("cross_model_hint"):
        lines.append(f"  Tip:            {result['cross_model_hint']}")
    advisory = str(result.get("autopilot_advisory") or AUTOPILOT_COST_ADVISORY).strip()
    if advisory:
        lines.append(f"  Cost guardrail: {advisory}")
    return "\n".join(lines)


CROSS_MODEL_DISCOVERY_HINT = (
    "Enable cross-model Writer != Auditor QA (`cns upgrade-profile full --apply` "
    "or set `skeptic.require_different_model_family: true`). "
    "Dismiss: `cns hints dismiss cross_model_qa`"
)

JIT_HINT_CATALOG: dict[str, dict[str, str]] = {
    "cross_model_qa": {
        "title": "Cross-Model Writer != Auditor QA",
        "text": CROSS_MODEL_DISCOVERY_HINT,
    },
    "preflight_cross_epic": {
        "title": "Two-Tier Cross-Epic Preflight Gate",
        "text": (
            "Run `cns preflight --epics <E1> <E2>` before multi-epic swarms to catch collisions in <200ms. "
            "Dismiss: `cns hints dismiss preflight_cross_epic`"
        ),
    },
    "worktree_parallel": {
        "title": "Isolated Git Worktrees",
        "text": (
            "Running multiple cards in parallel? Isolate workers with `cns upgrade-profile full --apply` "
            "or `cns worktree spawn`. Dismiss: `cns hints dismiss worktree_parallel`"
        ),
    },
    "full_profile_upgrade": {
        "title": "Upgrade from Light to Full Profile",
        "text": (
            "Ready for cross-model QA and worktree isolation? Preview with `cns upgrade-profile full --dry-run`. "
            "Dismiss: `cns hints dismiss full_profile_upgrade`"
        ),
    },
}

HINTS_STATE_FILENAME = "hints_state.json"
HINTS_GLOBAL_COOLDOWN_SECONDS = 86400
HINTS_MAX_AUTO_SHOWS = 3


def hints_state_path(repo_root: Path | str) -> Path:
    root = Path(repo_root).expanduser().resolve()
    return cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local") / HINTS_STATE_FILENAME


def load_hints_state(repo_root: Path | str) -> dict[str, Any]:
    path = hints_state_path(repo_root)
    base: dict[str, Any] = {
        "schema_version": 1,
        "global_last_shown_epoch": 0.0,
        "hints": {},
    }
    if not path.is_file() or path.is_symlink():
        return base
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return base
    if not isinstance(raw, dict):
        return base
    out = dict(base)
    out["global_last_shown_epoch"] = float(raw.get("global_last_shown_epoch") or 0.0)
    hints = raw.get("hints")
    out["hints"] = dict(hints) if isinstance(hints, dict) else {}
    return out


def _save_hints_state(repo_root: Path | str, state: dict[str, Any]) -> Path:
    path = hints_state_path(repo_root)
    if path.is_symlink():
        raise ValueError(f"Refusing symlinked hints state file: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(path, json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return path


def is_hint_dismissed(repo_root: Path | str, hint_id: str) -> bool:
    state = load_hints_state(repo_root)
    entry = (state.get("hints") or {}).get(str(hint_id))
    if not isinstance(entry, dict):
        return False
    return bool(entry.get("dismissed", False))


def dismiss_hint(repo_root: Path | str, hint_id: str) -> dict[str, Any]:
    state = load_hints_state(repo_root)
    hints = dict(state.get("hints") or {})
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    targets = list(JIT_HINT_CATALOG.keys()) if str(hint_id).strip().lower() == "all" else [str(hint_id).strip()]
    for tid in targets:
        if not tid:
            continue
        cur = dict(hints.get(tid) or {})
        cur["dismissed"] = True
        cur["dismissed_at"] = now_iso
        hints[tid] = cur
    state["hints"] = hints
    _save_hints_state(repo_root, state)
    return {"ok": True, "dismissed": targets, "state": state}


def reset_hints(repo_root: Path | str) -> dict[str, Any]:
    state = {"schema_version": 1, "global_last_shown_epoch": 0.0, "hints": {}}
    _save_hints_state(repo_root, state)
    return {"ok": True, "state": state}


def maybe_emit_jit_hint(
    repo_root: Path | str,
    hint_id: str,
    *,
    is_tty: bool = True,
    json_mode: bool = False,
    quiet: bool = False,
    no_hints: bool = False,
    now_epoch: float | None = None,
    bypass_cooldown: bool = False,
) -> str | None:
    """Return a single quiet JIT discovery hint line if allowed by anti-nagging rules, else None."""
    if json_mode or quiet or no_hints or not is_tty or os.environ.get("CI"):
        return None
    meta = JIT_HINT_CATALOG.get(hint_id)
    if not meta:
        return None
    import time as _time

    now = float(now_epoch) if now_epoch is not None else _time.time()
    state = load_hints_state(repo_root)
    hints = dict(state.get("hints") or {})
    entry = dict(hints.get(hint_id) or {})
    if entry.get("dismissed"):
        return None
    shown_count = int(entry.get("shown_count") or 0)
    if shown_count >= HINTS_MAX_AUTO_SHOWS:
        return None
    last_global = float(state.get("global_last_shown_epoch") or 0.0)
    if not bypass_cooldown and last_global > 0 and (now - last_global) < HINTS_GLOBAL_COOLDOWN_SECONDS:
        return None

    entry["shown_count"] = shown_count + 1
    entry["last_shown_epoch"] = now
    hints[hint_id] = entry
    state["hints"] = hints
    state["global_last_shown_epoch"] = now
    try:
        _save_hints_state(repo_root, state)
    except OSError:
        pass
    return meta["text"]


def upgrade_repo_profile(
    repo_root: Path | str,
    target_profile: str,
    *,
    apply: bool = False,
) -> dict[str, Any]:
    """Preview or reversibly apply a Light <-> Full adoption profile transition.

    Never deletes any `_cns/` / `_eos/` cards, decisions, receipts, or modules.
    Writes a `0o600` backup under `.cns-local/profile_backup_<ts>.yaml` before applying.
    """
    clean_target = str(target_profile or "").strip().lower()
    if clean_target not in ("light", "full"):
        return {
            "ok": False,
            "exit_code": 2,
            "error": f"Invalid target profile {target_profile!r}; expected 'light' or 'full'.",
        }
    root = Path(repo_root).expanduser().resolve()
    cfg_path = cns_config.resolve_repo_config_file(root)
    if cfg_path is None:
        cfg_path = root / "cns" / "cns_repo_config.yaml"
    if cfg_path.is_symlink():
        return {"ok": False, "exit_code": 2, "error": f"Refusing symlinked config path: {cfg_path}"}

    if cfg_path.is_file():
        raw_text = cfg_path.read_text(encoding="utf-8")
        loaded = cns_config.yaml_safe_load(raw_text) or {}
        if not isinstance(loaded, dict):
            return {"ok": False, "exit_code": 2, "error": f"Config file is not a YAML mapping: {cfg_path}"}
    else:
        raw_text = ""
        loaded = {}

    before_profile = str((loaded.get("adoption") or {}).get("profile") or "light").strip().lower()
    updated = json.loads(json.dumps(loaded))
    updated.setdefault("adoption", {})
    if not isinstance(updated["adoption"], dict):
        updated["adoption"] = {}
    updated["adoption"]["profile"] = clean_target

    updated.setdefault("preflight", {})
    if isinstance(updated["preflight"], dict):
        updated["preflight"].setdefault("mode", "light")
        updated["preflight"].setdefault("block_on", "hard_only")

    updated.setdefault("skeptic", {})
    if not isinstance(updated["skeptic"], dict):
        updated["skeptic"] = {}
    updated.setdefault("worktree", {})
    if not isinstance(updated["worktree"], dict):
        updated["worktree"] = {}
    updated.setdefault("validate", {})
    if not isinstance(updated["validate"], dict):
        updated["validate"] = {}

    if clean_target == "full":
        updated["skeptic"]["auto_on_done"] = True
        updated["skeptic"]["require_different_agent"] = True
        updated["skeptic"]["require_different_model_family"] = True
        updated["worktree"]["enabled"] = True
        updated["validate"]["worktree_check"] = True
    else:
        updated["skeptic"]["require_different_model_family"] = False
        updated["worktree"]["enabled"] = False
        updated["validate"]["worktree_check"] = False

    changes: list[dict[str, Any]] = []
    for section, keys in (
        ("adoption", ("profile",)),
        ("skeptic", ("auto_on_done", "require_different_agent", "require_different_model_family")),
        ("worktree", ("enabled",)),
        ("validate", ("worktree_check",)),
        ("preflight", ("mode", "block_on")),
    ):
        old_sec = loaded.get(section) if isinstance(loaded.get(section), dict) else {}
        new_sec = updated.get(section) if isinstance(updated.get(section), dict) else {}
        for k in keys:
            if old_sec.get(k) != new_sec.get(k):
                changes.append({"key": f"{section}.{k}", "before": old_sec.get(k), "after": new_sec.get(k)})

    backup_path: str | None = None
    if apply:
        local_dir = cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local")
        local_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        b_path = local_dir / f"profile_backup_{ts}.yaml"
        if cfg_path.is_file():
            atomic_write_text(b_path, raw_text, encoding="utf-8")
            try:
                os.chmod(b_path, 0o600)
            except OSError:
                pass
            backup_path = str(b_path)
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(
            cfg_path,
            yaml.safe_dump(updated, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )

    return {
        "ok": True,
        "exit_code": 0,
        "applied": bool(apply),
        "config_path": str(cfg_path),
        "before_profile": before_profile,
        "target_profile": clean_target,
        "changes": changes,
        "backup_path": backup_path,
        "reversible": True,
        "cards_deleted": 0,
    }


__all__ = [
    "AUTOPILOT_COST_ADVISORY",
    "CNS_INIT_RULE_BLOCK_BODY",
    "MAX_INIT_RULE_BLOCK_CHARS",
    "MAX_TODO_FILE_BYTES",
    "MAX_TODO_ITEMS",
    "MAX_TODO_SCAN_FILES",
    "REQUIRED_GITIGNORE_ENTRIES",
    "VALID_INIT_GATE_DECISIONS",
    "VALID_INIT_MARKER_STATES",
    "VALID_INIT_MODES",
    "build_profiler_hints",
    "build_rule_file_content",
    "build_verified_badge_snippet",
    "evaluate_init_target_gate",
    "format_init_summary",
    "resolve_framework_dir",
    "resolve_instructions_dir",
    "run_repo_init",
    "validate_tool_path",
    "xray_repo",
]
