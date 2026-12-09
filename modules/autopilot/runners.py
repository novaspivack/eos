"""Credential-scrubbed declarative runner registry for opt-in ``modules/autopilot/``.

Pure Python 3.9+ stdlib (+ optional PyYAML via ``eos_autopilot_kernel``).
ZERO LLM SDKs, ZERO network imports, ZERO ``shell=True``, ZERO dynamic ``importlib``,
and ZERO edits to ``framework/``.

Security guarantees:
  - Built-in declarative runners (``dry-run``, ``mock``, ``claude-code``, ``codex``,
    ``antigravity``, ``opencode``) plus ``custom-local`` / custom runners loaded
    STRICTLY from gitignored ``~/.eos/autopilot_profiles/`` or
    ``.eos-local/autopilot_runners.json`` (never from tracked repo files).
  - Child environment strictly scrubbed against
    ``eos_autopilot_kernel.FORBIDDEN_CREDENTIAL_ENVS`` and secret env suffixes.
  - Hard argv validator (``validate_runner_argv``) rejecting autonomous
    ``git push``, ``push --force``, ``--no-verify``, ``rm -rf``, ``reset --hard``,
    and human-only escape flags.
"""

from __future__ import annotations

import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

_HERE = Path(__file__).resolve().parent
for _cand in (_HERE.parent.parent, _HERE.parent.parent / "framework"):
    if (_cand / "eos_autopilot_kernel.py").is_file():
        if str(_cand) not in sys.path:
            sys.path.insert(0, str(_cand))
        break

import eos_autopilot_kernel  # noqa: E402

try:
    import yaml  # type: ignore[import-untyped]
except ImportError:  # pragma: no cover - optional PyYAML fallback
    yaml = None  # type: ignore[assignment]


class AutopilotRunnerError(RuntimeError):
    """Base error for Autopilot declarative runner loading or launching."""


class AutopilotRunnerValidationError(ValueError, AutopilotRunnerError):
    """Raised when runner config, argv, env, or path validation fails."""


BUILTIN_RUNNER_NAMES: tuple[str, ...] = (
    "dry-run",
    "mock",
    "claude-code",
    "codex",
    "antigravity",
    "opencode",
)

FORBIDDEN_HUMAN_ONLY_FLAGS: frozenset[str] = frozenset(
    {
        "--no-verify",
        "--dangerously-skip-permissions",
        "--accept-remote-card",
        "--opt-out-sandbox",
        "--allow-unsandboxed",
        "--ack-host-risk",
        "--allow-unverified-repo",
        "--disable-layer1-bookends",
        "--bypass-verify",
        "--no-gpg-sign",
    }
)

_FORBIDDEN_EXECUTABLES: frozenset[str] = frozenset({"sudo", "su", "doas"})
_FORBIDDEN_SHELL_WRAPPERS: frozenset[str] = frozenset(
    {"sh", "bash", "zsh", "dash", "ksh", "fish", "cmd", "cmd.exe", "powershell", "pwsh"}
)
_FORBIDDEN_ENV_SUFFIXES: tuple[str, ...] = (
    "_TOKEN",
    "_SECRET",
    "_API_KEY",
    "_PASSWORD",
    "_PRIVATE_KEY",
    "_CREDENTIALS",
)

_RUNNER_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_ENV_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_GIT_PUSH_RE = re.compile(r"\bgit(?:\s+-C\s+\S+|\s+-[A-Za-z0-9]+)*\s+push\b", re.IGNORECASE)
_PUSH_FORCE_RE = re.compile(r"\bpush\b[^\n]*(?:--force(?:-with-lease)?\b|-f\b)", re.IGNORECASE)
_RM_RF_RE = re.compile(
    r"\brm\s+(?:-[A-Za-z]*r[A-Za-z]*f[A-Za-z]*|-[A-Za-z]*f[A-Za-z]*r[A-Za-z]*|"
    r"-r\s+-f|-f\s+-r|--recursive\s+--force|--force\s+--recursive)\b",
    re.IGNORECASE,
)
_RESET_HARD_RE = re.compile(r"\breset\s+--hard\b", re.IGNORECASE)
_BRANCH_DELETE_RE = re.compile(r"\bbranch\s+-D\b")
_MINIMAL_SAFE_PATH = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"


def _has_control_chars(value: str) -> bool:
    for ch in value:
        code = ord(ch)
        if code < 32 or (0x7F <= code <= 0x9F):
            return True
    return False


def _global_eos_dir() -> Path:
    env_home = os.environ.get("EOS_GLOBAL_HOME", "").strip()
    if env_home:
        return Path(env_home).expanduser().resolve()
    return (Path.home() / ".eos").resolve()


def validate_runner_name(name: str) -> str:
    """Validate a runner identifier against traversal, whitespace, and control chars."""
    clean = str(name or "").strip()
    if not clean:
        raise AutopilotRunnerValidationError("Runner name must not be empty")
    if "\x00" in clean or "/" in clean or "\\" in clean or ".." in clean or _has_control_chars(clean):
        raise AutopilotRunnerValidationError(f"Unsafe runner name {name!r}")
    if not _RUNNER_NAME_RE.fullmatch(clean):
        raise AutopilotRunnerValidationError(f"Invalid runner name {name!r}")
    return clean


def _assert_safe_gitignored_file(
    candidate: Path,
    *,
    boundary_root: Path,
    label: str,
    strict_permissions: bool = False,
) -> Path:
    if os.path.islink(str(boundary_root)) or boundary_root.is_symlink():
        raise AutopilotRunnerValidationError(f"Refusing symlinked directory for {label}: {boundary_root}")
    real_boundary = Path(os.path.realpath(str(boundary_root)))
    cur = candidate
    for _ in range(32):
        if os.path.islink(str(cur)) or cur.is_symlink():
            raise AutopilotRunnerValidationError(f"Refusing symlinked {label} path: {cur}")
        if cur == boundary_root:
            break
        real_cur = Path(os.path.realpath(str(cur)))
        if not (real_cur == real_boundary or real_cur.is_relative_to(real_boundary)):
            raise AutopilotRunnerValidationError(f"Refusing {label} path escaping boundary: {candidate}")
        parent = cur.parent
        if parent == cur:
            break
        cur = parent
    real_cand = Path(os.path.realpath(str(candidate)))
    if not (real_cand == real_boundary or real_cand.is_relative_to(real_boundary)):
        raise AutopilotRunnerValidationError(f"Refusing {label} path escaping boundary: {candidate}")
    if strict_permissions and candidate.exists() and os.name != "nt":
        mode_bits = stat.S_IMODE(candidate.stat().st_mode)
        if mode_bits & 0o077:
            raise AutopilotRunnerValidationError(
                f"Unsafe permissions 0o{mode_bits:03o} on {label} ({candidate}); expected 0o600"
            )
    return real_cand


def validate_runner_argv(argv: Sequence[str]) -> tuple[str, ...]:
    """Validate runner argv list, rejecting autonomous git push, rm -rf, reset --hard, and escape flags."""
    if not isinstance(argv, (list, tuple)) or isinstance(argv, (str, bytes)) or not argv:
        raise AutopilotRunnerValidationError("Runner argv must be a non-empty list or tuple of strings")

    parts: list[str] = []
    for idx, raw_tok in enumerate(argv):
        if not isinstance(raw_tok, str):
            raise AutopilotRunnerValidationError(f"Runner argv[{idx}] must be a string")
        if "\x00" in raw_tok or _has_control_chars(raw_tok):
            raise AutopilotRunnerValidationError(f"Runner argv[{idx}] contains forbidden control characters")
        if not raw_tok:
            raise AutopilotRunnerValidationError(f"Runner argv[{idx}] must not be empty")
        parts.append(raw_tok)

    exe_name = Path(parts[0]).name.lower()
    if exe_name in _FORBIDDEN_EXECUTABLES:
        raise AutopilotRunnerValidationError(f"Forbidden privilege-escalation executable {parts[0]!r}")
    if exe_name in _FORBIDDEN_SHELL_WRAPPERS:
        raise AutopilotRunnerValidationError(f"Forbidden shell wrapper executable {parts[0]!r}")

    lowered = [p.lower() for p in parts]

    for tok, low in zip(parts, lowered):
        if low in FORBIDDEN_HUMAN_ONLY_FLAGS or any(low.startswith(f + "=") for f in FORBIDDEN_HUMAN_ONLY_FLAGS):
            raise AutopilotRunnerValidationError(f"Forbidden human-only escape flag in runner argv: {tok!r}")
        if _GIT_PUSH_RE.search(tok):
            raise AutopilotRunnerValidationError("Forbidden autonomous `git push` in runner argv")
        if _PUSH_FORCE_RE.search(tok):
            raise AutopilotRunnerValidationError("Forbidden `push --force` in runner argv")
        if _RM_RF_RE.search(tok):
            raise AutopilotRunnerValidationError("Forbidden `rm -rf` in runner argv")
        if _RESET_HARD_RE.search(tok):
            raise AutopilotRunnerValidationError("Forbidden `reset --hard` in runner argv")
        if _BRANCH_DELETE_RE.search(tok):
            raise AutopilotRunnerValidationError("Forbidden `branch -D` in runner argv")
        for flag in FORBIDDEN_HUMAN_ONLY_FLAGS:
            if flag in low:
                raise AutopilotRunnerValidationError(f"Forbidden flag {flag!r} embedded in runner argv")

    # Multi-token structural checks across argv elements
    if exe_name == "git" or "git" in lowered:
        for i, low in enumerate(lowered):
            if low == "git":
                tail = lowered[i + 1 :]
                if "push" in tail:
                    raise AutopilotRunnerValidationError("Forbidden autonomous `git push` in runner argv")
                if "reset" in tail and "--hard" in tail:
                    raise AutopilotRunnerValidationError("Forbidden autonomous `git reset --hard` in runner argv")
                if "branch" in tail and "-D" in parts[i + 1 :]:
                    raise AutopilotRunnerValidationError("Forbidden autonomous `git branch -D` in runner argv")

    if "push" in lowered and ("--force" in lowered or "--force-with-lease" in lowered or "-f" in lowered):
        raise AutopilotRunnerValidationError("Forbidden `push --force` in runner argv")
    if "reset" in lowered and "--hard" in lowered:
        raise AutopilotRunnerValidationError("Forbidden `reset --hard` in runner argv")

    if exe_name == "rm" or "rm" in lowered:
        for i, low in enumerate(lowered):
            if low == "rm":
                rm_flags = [t for t in lowered[i + 1 :] if t.startswith("-")]
                has_r = any(t == "--recursive" or (not t.startswith("--") and "r" in t[1:]) for t in rm_flags)
                has_f = any(t == "--force" or (not t.startswith("--") and "f" in t[1:]) for t in rm_flags)
                if has_r and has_f:
                    raise AutopilotRunnerValidationError("Forbidden `rm -rf` in runner argv")

    return tuple(parts)


def is_forbidden_env_key(key: str) -> bool:
    """Return True if environment variable ``key`` carries forbidden credentials or secrets."""
    clean = str(key or "").strip()
    if not clean or not _ENV_KEY_RE.fullmatch(clean):
        return True
    upper = clean.upper()
    if upper in eos_autopilot_kernel.FORBIDDEN_CREDENTIAL_ENVS:
        return True
    return any(upper.endswith(sfx) for sfx in _FORBIDDEN_ENV_SUFFIXES)


def scrub_forbidden_env(env: Mapping[str, str]) -> dict[str, str]:
    """Return a copy of ``env`` with all forbidden credential keys removed."""
    cleaned: dict[str, str] = {}
    for raw_k, raw_v in env.items():
        k = str(raw_k or "").strip()
        if not k or is_forbidden_env_key(k):
            continue
        cleaned[k] = str(raw_v)
    for forbidden in eos_autopilot_kernel.FORBIDDEN_CREDENTIAL_ENVS:
        cleaned.pop(forbidden, None)
    return cleaned


def build_runner_env(
    *,
    allow_env: Sequence[str] = (),
    extra_env: Mapping[str, str] | None = None,
    base_env: Mapping[str, str] | None = None,
    repo_root: Path | str | None = None,
    worktree_path: Path | str | None = None,
) -> dict[str, str]:
    """Build a strictly credential-scrubbed child environment for Autopilot runners.

    Always strips ``eos_autopilot_kernel.FORBIDDEN_CREDENTIAL_ENVS`` (including
    ``GH_TOKEN``, ``GITHUB_TOKEN``, ``SSH_AUTH_SOCK``, ``AWS_SECRET_ACCESS_KEY``,
    etc.) and ``_TOKEN`` / ``_SECRET`` / ``_API_KEY`` / ``_PASSWORD`` / ``_PRIVATE_KEY``
    variables, while preserving essential runtime vars like ``PATH``, ``HOME``,
    ``TMPDIR``, and ``PYTHONPATH`` when present.
    """
    src = os.environ if base_env is None else base_env
    safe_tmp = str(src.get("TMPDIR") or tempfile.gettempdir())
    safe_home = str(src.get("HOME") or str(Path.home()))
    env: dict[str, str] = {
        "PATH": str(src.get("PATH") or _MINIMAL_SAFE_PATH),
        "HOME": safe_home,
        "TMPDIR": safe_tmp,
        "TMP": safe_tmp,
        "TEMP": safe_tmp,
        "LANG": str(src.get("LANG") or "C.UTF-8"),
        "LC_ALL": str(src.get("LC_ALL") or "C.UTF-8"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUNBUFFERED": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "NO_COLOR": "1",
    }
    if src.get("PYTHONPATH"):
        env["PYTHONPATH"] = str(src["PYTHONPATH"])
    if repo_root is not None:
        env["EOS_REPO_ROOT"] = str(Path(repo_root).expanduser().resolve())
    if worktree_path is not None:
        env["EOS_WORKTREE_PATH"] = str(Path(worktree_path).expanduser().resolve())

    for raw_key in allow_env or ():
        key = str(raw_key or "").strip()
        if not key or is_forbidden_env_key(key):
            continue
        if key in src:
            env[key] = str(src[key])

    if extra_env:
        for raw_key, raw_val in extra_env.items():
            key = str(raw_key or "").strip()
            if not key or is_forbidden_env_key(key):
                continue
            env[key] = str(raw_val)

    return scrub_forbidden_env(env)


@dataclass(frozen=True)
class RunnerSpec:
    """Immutable declarative runner specification."""

    name: str
    command: tuple[str, ...]
    prompt_mode: str = "stdin"
    prompt_flag: str = ""
    timeout_seconds: float = 300.0
    allow_env: tuple[str, ...] = ()
    enabled: bool = True
    source: str = "builtin"
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "command": list(self.command),
            "prompt_mode": self.prompt_mode,
            "prompt_flag": self.prompt_flag,
            "timeout_seconds": self.timeout_seconds,
            "allow_env": list(self.allow_env),
            "enabled": self.enabled,
            "source": self.source,
            "description": self.description,
        }


def builtin_runners() -> dict[str, RunnerSpec]:
    """Return built-in declarative runner specifications."""
    py = sys.executable or "python3"
    return {
        "dry-run": RunnerSpec(
            name="dry-run",
            command=(py, "-c", "import sys; print('eos-autopilot dry-run ok')"),
            prompt_mode="none",
            timeout_seconds=30.0,
            source="builtin",
            description="Safe local no-op runner for dry-run verification.",
        ),
        "mock": RunnerSpec(
            name="mock",
            command=(py, "-c", "import sys; _ = sys.stdin.read(); print('eos-autopilot mock ok')"),
            prompt_mode="stdin",
            timeout_seconds=30.0,
            source="builtin",
            description="Deterministic local Python mock runner.",
        ),
        "claude-code": RunnerSpec(
            name="claude-code",
            command=("claude", "--print"),
            prompt_mode="stdin",
            timeout_seconds=600.0,
            source="builtin",
            description="Local Claude Code CLI runner.",
        ),
        "codex": RunnerSpec(
            name="codex",
            command=("codex", "exec"),
            prompt_mode="stdin",
            timeout_seconds=600.0,
            source="builtin",
            description="Local Codex CLI runner.",
        ),
        "antigravity": RunnerSpec(
            name="antigravity",
            command=("agy", "run"),
            prompt_mode="stdin",
            timeout_seconds=600.0,
            source="builtin",
            description="Local Antigravity CLI runner.",
        ),
        "opencode": RunnerSpec(
            name="opencode",
            command=("opencode", "run"),
            prompt_mode="stdin",
            timeout_seconds=600.0,
            source="builtin",
            description="Local OpenCode CLI runner.",
        ),
    }


def _parse_runner_entry(name: str, raw: Mapping[str, Any], *, source: str) -> RunnerSpec:
    clean_name = validate_runner_name(name)
    raw_cmd = raw.get("command")
    argv = validate_runner_argv(raw_cmd)  # type: ignore[arg-type]

    prompt_mode = str(raw.get("prompt_mode") or "stdin").strip().lower()
    if prompt_mode not in ("stdin", "arg", "env", "none"):
        raise AutopilotRunnerValidationError(
            f"Runner {clean_name!r} invalid prompt_mode {prompt_mode!r}; expected stdin|arg|env|none"
        )
    prompt_flag = str(raw.get("prompt_flag") or "").strip()
    if prompt_flag and (_has_control_chars(prompt_flag) or prompt_flag in FORBIDDEN_HUMAN_ONLY_FLAGS):
        raise AutopilotRunnerValidationError(f"Runner {clean_name!r} has unsafe prompt_flag {prompt_flag!r}")

    raw_timeout = raw.get("timeout_seconds", 300.0)
    if isinstance(raw_timeout, bool):
        raise AutopilotRunnerValidationError(f"Runner {clean_name!r} timeout_seconds must be numeric")
    try:
        timeout = float(raw_timeout)
    except (TypeError, ValueError) as exc:
        raise AutopilotRunnerValidationError(f"Runner {clean_name!r} timeout_seconds must be numeric") from exc
    if timeout <= 0.0:
        raise AutopilotRunnerValidationError(f"Runner {clean_name!r} timeout_seconds must be > 0")

    raw_allow_env = raw.get("allow_env") or []
    if not isinstance(raw_allow_env, (list, tuple)):
        raise AutopilotRunnerValidationError(f"Runner {clean_name!r} allow_env must be a list of strings")
    allow_env = tuple(
        str(k).strip()
        for k in raw_allow_env
        if str(k or "").strip() and not is_forbidden_env_key(str(k).strip())
    )

    desc = eos_autopilot_kernel.scrub_secrets(str(raw.get("description") or "")).strip()[:240]
    return RunnerSpec(
        name=clean_name,
        command=argv,
        prompt_mode=prompt_mode,
        prompt_flag=prompt_flag,
        timeout_seconds=timeout,
        allow_env=allow_env,
        enabled=bool(raw.get("enabled", True)),
        source=source,
        description=desc,
    )


def _load_structured_file(path: Path) -> Any:
    raw = path.read_text(encoding="utf-8")
    if not raw.strip():
        return {}
    if path.suffix.lower() == ".json":
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            raise AutopilotRunnerValidationError(f"Invalid JSON in runner file {path}: {exc}") from exc
    if yaml is not None:
        try:
            return yaml.safe_load(raw)
        except Exception as exc:
            raise AutopilotRunnerValidationError(f"Invalid YAML in runner file {path}: {exc}") from exc
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise AutopilotRunnerValidationError(
            f"PyYAML not installed and runner file {path} is not valid JSON: {exc}"
        ) from exc


def _ingest_runner_mapping(
    registry: dict[str, RunnerSpec],
    doc: Any,
    *,
    source: str,
    default_name: str | None = None,
) -> None:
    if doc is None or doc == {}:
        return
    if not isinstance(doc, dict):
        raise AutopilotRunnerValidationError(f"Runner config ({source}) must be a mapping")

    if "command" in doc and default_name is not None:
        spec = _parse_runner_entry(str(doc.get("name") or default_name), doc, source=source)
        registry[spec.name] = spec
        return

    runners_block = doc.get("runners")
    if runners_block is None:
        runners_block = doc.get("custom_runners")
    if runners_block is None and all(isinstance(v, dict) and "command" in v for v in doc.values()):
        runners_block = doc

    if runners_block is None:
        return
    if isinstance(runners_block, list):
        for entry in runners_block:
            if not isinstance(entry, dict):
                raise AutopilotRunnerValidationError(f"Runner entry in {source} must be an object")
            rname = str(entry.get("name") or "").strip()
            spec = _parse_runner_entry(rname, entry, source=source)
            registry[spec.name] = spec
        return
    if isinstance(runners_block, dict):
        for rname, entry in runners_block.items():
            if not isinstance(entry, dict):
                raise AutopilotRunnerValidationError(f"Runner {rname!r} in {source} must be an object")
            spec = _parse_runner_entry(str(rname), entry, source=source)
            registry[spec.name] = spec
        return
    raise AutopilotRunnerValidationError(f"'runners' field in {source} must be a mapping or list")


def load_runner_registry(
    repo_root: Path | str | None = None,
    *,
    strict_permissions: bool = False,
) -> dict[str, RunnerSpec]:
    """Load built-in runners merged with custom runners ONLY from gitignored local locations.

    Sources (never tracked repo files):
      1. Built-in declarative runners (``dry-run``, ``mock``, ``claude-code``, ``codex``,
         ``antigravity``, ``opencode``).
      2. Global gitignored ``~/.eos/autopilot_profiles/runners.json`` (or ``.yaml``) and
         ``~/.eos/autopilot_profiles/*.json`` / ``*.yaml`` that declare ``command`` or ``runners``.
      3. Repo-local gitignored ``<repo_root>/.eos-local/autopilot_runners.json``.
    """
    registry = builtin_runners()

    global_profiles_dir = _global_eos_dir() / "autopilot_profiles"
    if global_profiles_dir.is_symlink():
        raise AutopilotRunnerValidationError(f"Refusing symlinked autopilot_profiles directory: {global_profiles_dir}")
    if global_profiles_dir.is_dir():
        for cand in sorted(global_profiles_dir.iterdir()):
            if cand.suffix.lower() not in (".json", ".yaml", ".yml"):
                continue
            _assert_safe_gitignored_file(
                cand,
                boundary_root=global_profiles_dir,
                label="global runner profile",
                strict_permissions=strict_permissions,
            )
            if not cand.is_file():
                continue
            doc = _load_structured_file(cand)
            fallback_name = "custom-local" if cand.stem == "custom-local" else (
                cand.stem if isinstance(doc, dict) and "command" in doc else None
            )
            _ingest_runner_mapping(registry, doc, source="global_profile", default_name=fallback_name)

    if repo_root is not None:
        root = Path(repo_root).expanduser().resolve()
        local_dir = root / ".eos-local"
        if local_dir.is_symlink():
            raise AutopilotRunnerValidationError(f"Refusing symlinked .eos-local directory: {local_dir}")
        repo_runners = local_dir / "autopilot_runners.json"
        if repo_runners.exists() or repo_runners.is_symlink():
            _assert_safe_gitignored_file(
                repo_runners,
                boundary_root=local_dir,
                label="repo-local autopilot_runners.json",
                strict_permissions=strict_permissions,
            )
            if not repo_runners.is_file():
                raise AutopilotRunnerValidationError(f"Runner path is not a regular file: {repo_runners}")
            doc = _load_structured_file(repo_runners)
            _ingest_runner_mapping(registry, doc, source="repo_local", default_name="custom-local")

    return registry


def resolve_runner(
    name: str,
    *,
    repo_root: Path | str | None = None,
    strict_permissions: bool = False,
) -> RunnerSpec:
    """Resolve a declarative runner by name (fails closed if unknown, disabled, or undeclared)."""
    clean_name = validate_runner_name(name)
    registry = load_runner_registry(repo_root=repo_root, strict_permissions=strict_permissions)
    spec = registry.get(clean_name)
    if spec is None:
        if clean_name == "custom-local":
            raise AutopilotRunnerValidationError(
                "Runner 'custom-local' is not declared in ~/.eos/autopilot_profiles/ or .eos-local/autopilot_runners.json"
            )
        raise AutopilotRunnerValidationError(
            f"Unknown Autopilot runner {clean_name!r}; available: {', '.join(sorted(registry))}"
        )
    if not spec.enabled:
        raise AutopilotRunnerValidationError(f"Autopilot runner {clean_name!r} is disabled")
    validate_runner_argv(spec.command)
    return spec


def list_runners(repo_root: Path | str | None = None) -> list[dict[str, Any]]:
    """Return declarative runner summaries safe for CLI/JSON status output."""
    registry = load_runner_registry(repo_root=repo_root)
    return [registry[k].to_dict() for k in sorted(registry)]


def launch_runner(
    argv: Sequence[str],
    *,
    cwd: Path | str,
    env: Mapping[str, str] | None = None,
    stdin_pipe: bool = False,
    repo_root: Path | str | None = None,
) -> subprocess.Popen[bytes]:
    """Spawn a runner strictly with ``shell=False``, ``start_new_session=True``, and scrubbed env."""
    clean_argv = validate_runner_argv(argv)
    work_dir = Path(cwd).expanduser().resolve()
    if not work_dir.is_dir():
        raise AutopilotRunnerValidationError(f"Runner cwd does not exist or is not a directory: {work_dir}")
    safe_env = (
        scrub_forbidden_env(env)
        if env is not None
        else build_runner_env(repo_root=repo_root, worktree_path=work_dir)
    )
    return subprocess.Popen(
        list(clean_argv),
        cwd=str(work_dir),
        env=safe_env,
        stdin=subprocess.PIPE if stdin_pipe else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        shell=False,
        start_new_session=True,
    )


__all__ = [
    "AutopilotRunnerError",
    "AutopilotRunnerValidationError",
    "BUILTIN_RUNNER_NAMES",
    "FORBIDDEN_HUMAN_ONLY_FLAGS",
    "RunnerSpec",
    "build_runner_env",
    "builtin_runners",
    "is_forbidden_env_key",
    "launch_runner",
    "list_runners",
    "load_runner_registry",
    "resolve_runner",
    "scrub_forbidden_env",
    "validate_runner_argv",
    "validate_runner_name",
]
