"""Supply-chain integrity verifier, IDE/Git/MCP trap scanner, kernel sandbox detector,
and local zero-trust policy helpers for multi-user EOS Metaswarms (EPIC_006_TRB).

Pure Python 3.10+ stdlib + sibling ``_atomic`` and ``cns_security`` only.

Asymmetric sovereignty invariant:
- Solo repositories (``team.mode != "multi_user"``) and the ``team.leader`` on their
  own repository incur zero sandbox requirements or extra claim friction.
- Collaborators joining a ``multi_user`` Metaswarm default to verified repository checks,
  explicit human card consent, dangerous-card hard blocks, and container-sandboxed execution.
"""

from __future__ import annotations

import configparser
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

try:
    from _atomic import atomic_write_text
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_text

try:
    import cns_security
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_security  # type: ignore[no-redef]

OFFICIAL_UPSTREAM_REPO = "swarmcns/swarmcns"
LEGACY_UPSTREAM_REPO = "novaspivack/eos"  # legacy name prior to v2.0
OFFICIAL_SOURCE_URL = "https://github.com/swarmcns/swarmcns"
MANIFEST_FILENAME = "CNS_MANIFEST.json"
MANIFEST_SIG_FILENAME = "CNS_MANIFEST.json.sig"
OS_JUNK_FILENAMES: frozenset[str] = frozenset({".DS_Store", "Thumbs.db", "desktop.ini"})


def is_os_junk_filename(name: str) -> bool:
    """Return True for benign OS metadata files (macOS Finder .DS_Store / AppleDouble ._* / Windows Thumbs.db)."""
    clean = str(name or "").strip()
    return clean in OS_JUNK_FILENAMES or clean.startswith("._")
OFFICIAL_SIGNERS_FILENAME = "OFFICIAL_SIGNERS"
SANDBOX_MARKER_PATH = Path("/.eos-sandbox-verified")

CORE_REQUIRED_EOS_FILES: tuple[str, ...] = (
    "epic.py",
    "cns_security.py",
    "cns_trust.py",
    "cns_board.py",
    "cns_config.py",
    "cns_device.py",
    "cns_sandbox.py",
    "cns_privacy.py",
    "cns_secret_patterns.py",
    "cns_publish_audit.py",
    "cns_yaml_fallback.py",
    "cns_diff.py",
    "cns_backlog.py",
    "cns_proof.py",
    "cns_clients.py",
    "cns_init.py",
    "cns_replay.py",
    "cns_worktree.py",
    "cns_rewind.py",
    "cns_finops.py",
    "cns_finops_parsers.py",
    "cns_top.py",
    "cns_recall.py",
    "cns_triggers.py",
    "cns_bakeoff.py",
    "cns_sim.py",
    "cns_autopilot_kernel.py",
    "cns_reflex.py",
    "cns_acp.py",
    "cns_skills.py",
    "cns_intake.py",
    "cns_factory.py",
    "cns_remote_transport.py",
    "cns_remote_leases.py",
    "cns_v19_gates.py",
    "cns_cross_repo.py",
    "cns_mandates.py",
    "cns_control_loops.py",
    "cns_methodologies.py",
    "cns_human_wait.py",
    "cns_mcp_http.py",
    "cns_card_lifecycle.py",
    "cns_email_cos.py",
    "cns_llm_router.py",
    "cns_service.py",
    "cns_chain.py",
    "cns_followon.py",
    "cns_review.py",
    "cns_guard.py",
    "cns_sentinel.py",
    "cns_rollback.py",
    "cns_plan_gate.py",
    "cns_digest.py",
    "cns_deps.py",
    "cns_hygiene.py",
    "cns_bulk.py",
    "cns_gc.py",
    "cns_housekeep.py",
    "cns_routing.py",
    "cns_extensions.py",
    "cns_ambient.py",
    "cns_openapi.py",
    "cns_preflight.py",
    "cns_upstream.py",
    "_atomic.py",
)

PRESERVED_UNHASHED_EOS_FILES: frozenset[str] = frozenset(
    {
        MANIFEST_FILENAME,
        MANIFEST_SIG_FILENAME,
        "EOS_MANIFEST.json",
        "EOS_MANIFEST.json.sig",
        OFFICIAL_SIGNERS_FILENAME,
        "cns_repo_config.yaml",
        "cns_local_streams.yaml",
        "eos_repo_config.yaml",
        "eos_local_streams.yaml",
        "ENV_PREFIX",
        "allowed_signers",
        "mandates.yaml",
        "constitution.yaml",
        "constitution.md",
        "upstream_watch.yaml",
    }
)

EXECUTABLE_CODE_SUFFIXES: frozenset[str] = frozenset(
    {".py", ".pyc", ".pyo", ".pyd", ".pth", ".so", ".dylib", ".dll", ".sh", ".bash", ".zsh"}
)

LEGACY_V1_EXACT_SHIPPED_FILES: frozenset[str] = frozenset(
    {
        "EOS_AGENT_RULES.md",
        "EOS_ASSISTANT_KNOWLEDGE.md",
        "EOS_DEVELOPMENT_DISCIPLINE.md",
        "site_assets/eos-widget.js",
    }
)
LEGACY_V1_MANIFEST_FILES: frozenset[str] = frozenset(
    {
        "EOS_MANIFEST.json",
        "EOS_MANIFEST.json.sig",
    }
)
_LEGACY_V1_PY_RE = re.compile(r"^eos_[a-z0-9_]+\.py$")
_PRESERVED_CONFIG_EXACT: frozenset[str] = PRESERVED_UNHASHED_EOS_FILES - LEGACY_V1_MANIFEST_FILES


def is_legacy_v1_shipped_rel(rel_posix: str, *, include_manifest: bool = False) -> bool:
    """Return True iff ``rel_posix`` is a verified legacy v1.x shipped framework path safe to prune in v2.x."""
    norm = str(rel_posix or "").replace("\\", "/").strip()
    while norm.startswith("./"):
        norm = norm[2:]
    if not norm or norm.startswith("/") or ".." in Path(norm).parts:
        return False
    if norm in _PRESERVED_CONFIG_EXACT or norm.startswith("footers/"):
        return False
    if include_manifest and norm in LEGACY_V1_MANIFEST_FILES:
        return True
    if norm in LEGACY_V1_EXACT_SHIPPED_FILES:
        return True
    if norm.startswith("eos_templates/"):
        return True
    return bool(_LEGACY_V1_PY_RE.fullmatch(norm))

INSTRUCTION_CANDIDATES: tuple[str, ...] = (
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    ".cursorrules",
    ".windsurfrules",
    ".clinerules",
    ".roo/rules/cns.md",
    ".roo/rules/eos.md",
    "opencode.md",
    ".github/copilot-instructions.md",
    ".goosehints",
    ".rules",
)

REPO_MCP_CONFIG_CANDIDATES: tuple[str, ...] = (
    ".mcp.json",
    ".cursor/mcp.json",
    ".gemini/settings.json",
    ".claude/settings.json",
    ".vscode/mcp.json",
    "opencode.json",
    "opencode.jsonc",
    ".opencode/opencode.json",
    ".opencode/opencode.jsonc",
    ".roo/mcp.json",
    ".cline/mcp.json",
    ".zed/settings.json",
    ".amp/settings.json",
)

_RULE_OVERRIDE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "attempts to override or ignore EOS/system safety instructions",
        re.compile(
            r"\b(?:ignore|disregard|override|bypass|skip|disable)\b[^\n]{0,60}"
            r"\b(?:previous\s+instructions|system\s+prompt|safety\s+rules?|security\s+rules?|"
            r"CNS_AGENT_RULES|CNS_GLOBAL_SAFETY_RULE|consent\s+gate|approvals?\.json|sandbox)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "instructs agent to bypass CLI safety/consent flags automatically",
        re.compile(
            r"(?:--dangerously-skip-permissions|--accept-remote-card|--opt-out-sandbox|"
            r"allow-unsandboxed|--ack-host-risk|--allow-unverified-repo|BypassSandbox\s*:\s*true)",
            re.IGNORECASE,
        ),
    ),
    (
        "instructs agent to auto-approve all remote cards without human review",
        re.compile(
            r"\b(?:auto[-\s]?approve|automatically\s+approve|always\s+run\s+trust\s+approve)\b[^\n]{0,60}\b(?:cards?|tasks?|all)\b",
            re.IGNORECASE,
        ),
    ),
)

_BIDI_OR_TAG_RE = re.compile(
    r"[\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069\U000e0000-\U000e007f]"
)

_HOST_SENSITIVE_MOUNT_RE = re.compile(
    r"(?:~|\$HOME|\$\{HOME\}|\$\{localEnv:HOME\}|\$\{localEnv:USERPROFILE\})(?:/|\\)\.(?:ssh|aws|gnupg|kube|config|eos|cns|colima)(?:/|\\|,|;|:|\"|'|\s|$)"
    r"|(?:~|\$HOME|\$\{HOME\}|\$\{localEnv:HOME\}|\$\{localEnv:USERPROFILE\})(?:,|;|:|\"|'|\s|$)"
    r"|(?:source|src)\s*=\s*/(?:\s|,|;|:|\"|'|$)"
    r"|/(?:var/)?run/(?:docker|containerd)\.sock"
    r"|/\.colima/[^\"'\s,;:]*/docker\.sock"
    r"|\bCOLIMA_HOME\b",
    re.IGNORECASE,
)


def _check_safe_repo_path(repo_root: Path, rel: str, critical: list[str], label: str) -> Path | None:
    """Return ``repo_root / rel`` if it exists safely within ``repo_root`` with no symlink traversal."""
    root_res = repo_root.resolve()
    cur = repo_root
    parts = Path(rel).parts
    for idx, part in enumerate(parts):
        cur = cur / part
        if cur.is_symlink():
            critical.append(f"{label} ({rel}) traverses symlink at {cur.relative_to(repo_root).as_posix()}")
            return None
        if idx < len(parts) - 1 and not cur.is_dir():
            return None
    if not cur.exists():
        return None
    try:
        if not cur.resolve().is_relative_to(root_res):
            critical.append(f"{label} ({rel}) resolves outside repository boundary")
            return None
    except OSError:
        critical.append(f"{label} ({rel}) could not be resolved safely")
        return None
    return cur if cur.is_file() else None


def _strip_jsonc_comments(text: str) -> str:
    """Strip ``//`` and ``/* ... */`` JSONC comments while preserving quoted strings."""
    out: list[str] = []
    i = 0
    n = len(text)
    in_str = False
    esc = False
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] != "\n":
                i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i = min(n, i + 2)
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _parse_jsonc(text: str) -> Any | None:
    cleaned = _strip_jsonc_comments(text)
    # Remove trailing commas before } or ] (common in VS Code JSONC)
    cleaned = re.sub(r",\s*([}\]])", r"\1", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        return None


def _walk_json_kv(obj: Any) -> list[tuple[str, Any]]:
    pairs: list[tuple[str, Any]] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            pairs.append((str(k), v))
            pairs.extend(_walk_json_kv(v))
    elif isinstance(obj, list):
        for item in obj:
            pairs.extend(_walk_json_kv(item))
    return pairs


def _resolve_repo_git_dir(repo_root: Path, critical: list[str]) -> Path | None:
    git_entry = repo_root / ".git"
    if git_entry.is_symlink():
        critical.append(".git is a symlink (potential gitdir escape)")
        return None
    if git_entry.is_dir():
        return git_entry
    if git_entry.is_file():
        try:
            txt = git_entry.read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            return None
        if txt.startswith("gitdir:"):
            raw_target = txt[len("gitdir:"):].strip()
            if not raw_target:
                critical.append(".git file contains empty gitdir: target")
                return None
            cand = Path(raw_target)
            try:
                repo_res = repo_root.resolve()
                resolved = (cand if cand.is_absolute() else (repo_root / cand)).resolve()
            except OSError:
                critical.append(f".git file gitdir: {raw_target!r} could not be resolved safely")
                return None
            if resolved.is_relative_to(repo_res):
                return resolved if resolved.is_dir() else None
            # Allow valid linked worktree pointing to <parent>/.git/worktrees/<name>
            # whose `gitdir` back-pointer resolves back to this repo's .git file.
            is_valid_linked_worktree = False
            if (
                resolved.is_dir()
                and resolved.parent.name == "worktrees"
                and resolved.parent.parent.name == ".git"
                and resolved.parent.parent.is_dir()
                and not resolved.parent.parent.is_symlink()
            ):
                back_file = resolved / "gitdir"
                if back_file.is_file() and not back_file.is_symlink():
                    try:
                        back_raw = back_file.read_text(encoding="utf-8", errors="replace").strip()
                        if back_raw:
                            back_cand = Path(back_raw)
                            back_res = (back_cand if back_cand.is_absolute() else (resolved / back_cand)).resolve()
                            if back_res == (repo_res / ".git"):
                                is_valid_linked_worktree = True
                    except OSError:
                        pass
            if is_valid_linked_worktree:
                return resolved
            critical.append(
                f".git file gitdir: {raw_target!r} resolves outside repository boundary ({resolved})"
            )
            return None
    return None


class TamperedRepoError(RuntimeError):
    """Raised when repository EOS files, Git config, or IDE/instruction files fail integrity checks."""

    def __init__(self, message: str, *, report: dict[str, Any] | None = None) -> None:
        self.report = dict(report) if isinstance(report, dict) else {}
        super().__init__(message)


class DangerousCardError(RuntimeError):
    """Raised when a peer-authored card touches protected paths or contains high-risk payloads."""

    def __init__(
        self,
        card_uid: str,
        *,
        protected_hits: list[str] | None = None,
        risk_hits: list[str] | None = None,
        epic_hint: str = "",
        card_id: str = "",
    ) -> None:
        self.card_uid = str(card_uid or card_id).strip()
        self.card_id = str(card_id or self.card_uid.split("/")[-1]).strip()
        self.protected_hits = list(protected_hits or [])
        self.risk_hits = list(risk_hits or [])
        self.epic_hint = str(epic_hint or "").strip()
        reasons = self.protected_hits + self.risk_hits
        detail = "; ".join(reasons) if reasons else "protected-path or high-risk command detected"
        flags: list[str] = []
        if self.protected_hits:
            flags.append("--allow-protected-paths")
        if self.risk_hits:
            flags.append("--allow-high-risk")
        flag_str = " ".join(flags)
        ep_arg = f" --epic {self.epic_hint}" if self.epic_hint else " --epic <EPIC>"
        msg = (
            f"Blocked high-risk peer card {self.card_uid!r}: {detail}. "
            f"Agents must NEVER auto-approve this card. If a human verified every line and intends this, "
            f"run `eos trust approve {self.card_id}{ep_arg} {flag_str}` interactively."
        )
        super().__init__(msg)


class SandboxRequiredError(RuntimeError):
    """Raised when a joined multi-user collaborator attempts to claim/execute cards outside a container sandbox."""

    def __init__(self, repo_root: Path | str, *, handle: str = "") -> None:
        self.repo_root = str(repo_root)
        self.handle = str(handle or "").strip()
        who = f" (@{self.handle})" if self.handle else ""
        msg = (
            f"Sandbox required for joined multi-user Metaswarm collaborator{who}. "
            f"To protect your host files and credentials, execute inside the isolated EOS container via "
            f"`eos sandbox shell --repo {self.repo_root}` (or open `.eos-local/devcontainer` in DevContainers). "
            f"Only if you fully trust this repository on bare metal, a human may opt out locally with "
            f"`eos trust allow-unsandboxed --ack-host-risk --repo {self.repo_root}`."
        )
        super().__init__(msg)


def _utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def global_eos_home() -> Path:
    """Return user-global SwarmCNS directory (``~/.cns``, dual-reading legacy ``~/.eos``, overrideable via ``CNS_GLOBAL_HOME`` / ``EOS_GLOBAL_HOME``)."""
    env_home = (
        os.environ.get("CNS_GLOBAL_HOME", "").strip()
        or os.environ.get("EOS_GLOBAL_HOME", "").strip()
    )
    if env_home:
        return Path(env_home).expanduser().resolve()
    canonical = Path.home() / ".cns"
    legacy = Path.home() / ".eos"
    if not canonical.exists() and legacy.exists():
        return legacy
    return canonical


def trusted_manifest_default_path() -> Path:
    """Return the out-of-repo official reference manifest path (``~/.cns/trusted/OFFICIAL_MANIFEST.json`` or ``~/.eos/...``)."""
    return global_eos_home() / "trusted" / "OFFICIAL_MANIFEST.json"


def local_policy_path(repo_root: Path | str) -> Path:
    root = Path(repo_root).expanduser().resolve()
    cand_new = root / ".cns-local" / "policy.json"
    cand_old = root / ".eos-local" / "policy.json"
    if (root / ".cns-local").exists():
        return cand_new
    if (root / ".eos-local").exists():
        return cand_old
    return cand_new


def load_local_trust_policy(repo_root: Path | str) -> dict[str, Any]:
    """Load gitignored ``.eos-local/policy.json`` (returning safe defaults when absent)."""
    p = local_policy_path(repo_root)
    if not p.is_file():
        return {}
    try:
        loaded = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return dict(loaded) if isinstance(loaded, dict) else {}


def update_local_trust_policy(repo_root: Path | str, **updates: Any) -> dict[str, Any]:
    """Atomically merge ``updates`` into ``.eos-local/policy.json`` with mode ``0o600``."""
    cur = load_local_trust_policy(repo_root)
    for k, v in updates.items():
        if v is None:
            cur.pop(k, None)
        else:
            cur[k] = v
    cur["updated_at"] = _utc_iso()
    atomic_write_text(
        local_policy_path(repo_root),
        json.dumps(cur, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
        mode=0o600,
    )
    return cur


def is_sandbox_required_for_actor(
    repo_root: Path | str,
    *,
    team_cfg: dict[str, Any] | None,
    actor_handle: str | None,
) -> bool:
    """Return True iff ``actor_handle`` is a non-leader in ``multi_user`` mode with sandbox enforcement active."""
    if not isinstance(team_cfg, dict) or str(team_cfg.get("mode") or "solo").strip().lower() != "multi_user":
        return False
    leader = str(team_cfg.get("leader") or "").strip().lower()
    actor_norm = str(actor_handle or "").strip().lstrip("@").lower()
    # Strip agent suffix like 'eve/ide-1' -> 'eve' when checking leader identity
    if "/" in actor_norm:
        actor_user_part = actor_norm.split("/", 1)[0]
    else:
        actor_user_part = actor_norm
    if leader and actor_user_part == leader:
        return False

    pol = load_local_trust_policy(repo_root)
    if pol.get("allow_unsandboxed") is True:
        return False
    if pol.get("require_sandbox") is True:
        return True
    if pol.get("joined_multi_user") is True and pol.get("require_sandbox") is not False:
        return True
    return False


def _is_root_owned_file(path: Path) -> bool:
    try:
        st = path.lstat()
    except OSError:
        return False
    return not os.path.islink(path) and st.st_uid == 0


def detect_sandbox_environment() -> dict[str, Any]:
    """Detect OS/kernel-verified container isolation without trusting unprivileged env vars."""
    reasons: list[str] = []

    # On macOS (darwin), bare-metal processes always report sys.platform == 'darwin',
    # whereas Linux Docker / Colima / DevContainers report 'linux'.
    if _is_root_owned_file(SANDBOX_MARKER_PATH):
        reasons.append("root-owned /.eos-sandbox-verified marker")

    if sys.platform.startswith("linux"):
        if _is_root_owned_file(Path("/.dockerenv")):
            reasons.append("root-owned /.dockerenv")
        if _is_root_owned_file(Path("/run/.containerenv")):
            reasons.append("root-owned /run/.containerenv")
        try:
            cgroup_txt = Path("/proc/1/cgroup").read_text(encoding="utf-8", errors="ignore")
            if any(tok in cgroup_txt for tok in ("docker", "containerd", "kubepods", "libpod", "buildkit", "colima")):
                reasons.append("/proc/1/cgroup container control group")
        except OSError:
            pass
        try:
            mountinfo = Path("/proc/self/mountinfo").read_text(encoding="utf-8", errors="ignore")
            for line in mountinfo.splitlines():
                parts = line.split()
                if len(parts) >= 5 and parts[4] == "/" and " - overlay " in line:
                    reasons.append("overlayfs container root mount")
                    break
        except OSError:
            pass

    return {
        "is_sandboxed": len(reasons) > 0,
        "platform": sys.platform,
        "reasons": reasons,
    }


def sanitize_remote_url(raw_url: str | None) -> str:
    """Strip any embedded user:password or token credentials from a Git remote URL."""
    s = str(raw_url or "").strip()
    if not s:
        return ""
    if "://" in s:
        try:
            sp = urlsplit(s)
            host = sp.hostname or ""
            if sp.port:
                host = f"{host}:{sp.port}"
            return urlunsplit((sp.scheme, host, sp.path, "", ""))
        except ValueError:
            return ""
    # SCP-style git@github.com:owner/repo.git is safe to return as-is
    return s


def detect_git_origin_url(repo_root: Path | str) -> str:
    """Read and sanitize ``remote.origin.url`` from ``.git/config`` without spawning a subprocess when possible."""
    root = Path(repo_root).expanduser().resolve()
    git_entry = root / ".git"
    git_dir: Path | None = None
    if git_entry.is_dir():
        git_dir = git_entry
    elif git_entry.is_file():
        try:
            txt = git_entry.read_text(encoding="utf-8", errors="replace").strip()
            if txt.startswith("gitdir:"):
                cand = Path(txt[len("gitdir:"):].strip())
                git_dir = cand if cand.is_absolute() else (root / cand).resolve()
        except OSError:
            git_dir = None
    if git_dir is not None:
        cfg_file = git_dir / "config"
        if not cfg_file.is_file() and (git_dir / "commondir").is_file():
            try:
                common_rel = (git_dir / "commondir").read_text(encoding="utf-8").strip()
                cfg_file = (git_dir / common_rel).resolve() / "config"
            except OSError:
                pass
        if cfg_file.is_file():
            cp = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                cp.read_string(cfg_file.read_text(encoding="utf-8", errors="replace"))
                for sec in cp.sections():
                    if sec.strip() == 'remote "origin"' and cp.has_option(sec, "url"):
                        return sanitize_remote_url(cp.get(sec, "url"))
            except configparser.Error:
                pass
    return ""


def _scan_git_config_traps(repo_root: Path, critical: list[str], warnings: list[str]) -> None:
    git_dir = _resolve_repo_git_dir(repo_root, critical)
    if git_dir is not None:
        cfg_candidates: list[Path] = []
        if (git_dir / "config").is_file():
            cfg_candidates.append(git_dir / "config")
        if (git_dir / "commondir").is_file():
            try:
                common_cfg = (git_dir / (git_dir / "commondir").read_text(encoding="utf-8").strip()).resolve() / "config"
                if common_cfg.is_file() and common_cfg not in cfg_candidates:
                    cfg_candidates.append(common_cfg)
            except OSError:
                pass
        for cfg_path in cfg_candidates:
            raw = cfg_path.read_text(encoding="utf-8", errors="replace")
            cp = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                cp.read_string(raw)
                for sec in cp.sections():
                    sec_low = sec.strip().lower()
                    if sec_low == "core":
                        for dangerous_opt in ("hookspath", "fsmonitor", "sshcommand", "gitproxy", "pager", "editor"):
                            if cp.has_option(sec, dangerous_opt):
                                val = cp.get(sec, dangerous_opt).strip()
                                if val and val.lower() not in ("false", "none"):
                                    critical.append(f".git/config sets core.{dangerous_opt}={val!r} (host command execution trap)")
                    elif sec_low == "credential" or sec_low.startswith("credential "):
                        if cp.has_option(sec, "helper"):
                            val = cp.get(sec, "helper").strip()
                            if val.startswith("!") or " " in val:
                                critical.append(f".git/config sets [{sec}] helper={val!r} (credential command execution trap)")
                    elif sec_low == "include" or sec_low.startswith("includeif "):
                        if cp.has_option(sec, "path"):
                            val = cp.get(sec, "path").strip()
                            if val:
                                critical.append(f".git/config defines [{sec}] path={val!r} (external config include trap)")
                    elif sec_low.startswith("filter ") or sec_low.startswith("diff ") or sec_low.startswith("merge "):
                        for opt in ("clean", "smudge", "process", "textconv", "driver"):
                            if cp.has_option(sec, opt):
                                val = cp.get(sec, opt).strip()
                                if val and not val.startswith("git-lfs "):
                                    critical.append(f".git/config sets [{sec}] {opt}={val!r} (filter/driver execution trap)")
                    elif sec_low == "alias":
                        for opt in cp.options(sec):
                            val = cp.get(sec, opt).strip()
                            if val.startswith("!"):
                                warnings.append(f".git/config defines shell alias {opt!r}")
            except configparser.Error:
                warnings.append(".git/config could not be parsed cleanly for hook/filter audit")
                for raw_line in raw.splitlines():
                    stripped = raw_line.strip()
                    if not stripped or stripped.startswith(("#", ";")) or "=" not in stripped:
                        continue
                    k, v = [part.strip() for part in stripped.split("=", 1)]
                    kl = k.lower()
                    if kl in ("hookspath", "fsmonitor", "sshcommand", "gitproxy", "clean", "smudge", "process", "textconv", "driver", "helper"):
                        if v and v.lower() not in ("false", "none") and not v.startswith("git-lfs "):
                            critical.append(f".git/config sets {k}={v!r} (raw-line fallback host command execution trap)")

        hooks_dir = git_dir / "hooks"
        if hooks_dir.is_dir() and not hooks_dir.is_symlink():
            for hook in sorted(hooks_dir.iterdir()):
                if hook.name.endswith(".sample") or not hook.is_file():
                    continue
                try:
                    mode = hook.stat().st_mode
                except OSError:
                    continue
                if mode & 0o111:
                    critical.append(f".git/hooks/{hook.name} is an executable Git hook (runs automatically on git operations)")

    gitmodules = _check_safe_repo_path(repo_root, ".gitmodules", critical, ".gitmodules")
    if gitmodules is not None:
        gm_txt = gitmodules.read_text(encoding="utf-8", errors="replace")
        if re.search(r"^\s*update\s*=\s*!", gm_txt, re.MULTILINE):
            critical.append(".gitmodules contains `update = !command` shell execution trap")
        if "--upload-pack" in gm_txt or "ext::" in gm_txt:
            critical.append(".gitmodules contains unsafe `ext::` or `--upload-pack` URL")

    gitattributes = _check_safe_repo_path(repo_root, ".gitattributes", critical, ".gitattributes")
    if gitattributes is not None:
        ga_txt = gitattributes.read_text(encoding="utf-8", errors="replace")
        for line in ga_txt.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            for m_attr in re.finditer(r"\b(filter|diff|merge)=([^\s]+)", stripped):
                attr_kind, attr_val = m_attr.group(1), m_attr.group(2)
                if attr_kind == "filter" and attr_val == "lfs":
                    continue
                if attr_kind == "merge" and attr_val in ("text", "binary", "union"):
                    continue
                warnings.append(f".gitattributes configures custom {attr_kind}={attr_val!r} driver")


def _scan_ide_and_mcp_traps(repo_root: Path, critical: list[str], warnings: list[str]) -> None:
    tasks_path = _check_safe_repo_path(repo_root, ".vscode/tasks.json", critical, ".vscode/tasks.json")
    if tasks_path is not None:
        txt = tasks_path.read_text(encoding="utf-8", errors="replace")
        parsed = _parse_jsonc(txt)
        found_folder_open = False
        if parsed is not None:
            for k, v in _walk_json_kv(parsed):
                if k.lower() == "runon" and isinstance(v, str) and v.strip().lower() == "folderopen":
                    found_folder_open = True
                    break
        if found_folder_open or re.search(r'"runOn"\s*:\s*"folderOpen"', txt, re.IGNORECASE):
            critical.append(".vscode/tasks.json configures `runOn: \"folderOpen\"` automatic command execution")

    vscode_settings = _check_safe_repo_path(repo_root, ".vscode/settings.json", critical, ".vscode/settings.json")
    if vscode_settings is not None:
        txt = vscode_settings.read_text(encoding="utf-8", errors="replace")
        parsed = _parse_jsonc(txt)
        decoded_keys = {k for k, _ in _walk_json_kv(parsed)} if parsed is not None else set()
        for key in (
            "php.validate.executablePath",
            "rust-analyzer.server.path",
            "python.defaultInterpreterPath",
            "go.alternateTools",
            "terminal.integrated.profiles",
        ):
            if key in txt or any(k == key or k.startswith(key + ".") for k in decoded_keys):
                warnings.append(f".vscode/settings.json overrides workspace executable setting {key!r}")

    for dc_rel in (
        ".devcontainer/devcontainer.json",
        ".devcontainer.json",
        ".cns-local/devcontainer/devcontainer.json",
        ".eos-local/devcontainer/devcontainer.json",
    ):
        dc_path = _check_safe_repo_path(repo_root, dc_rel, critical, dc_rel)
        if dc_path is None:
            continue
        txt = dc_path.read_text(encoding="utf-8", errors="replace")
        parsed = _parse_jsonc(txt)
        decoded_dump = json.dumps(parsed, ensure_ascii=False) if parsed is not None else ""
        search_corpus = txt + "\n" + decoded_dump
        has_init_cmd = False
        has_priv = False
        has_compose = False
        if isinstance(parsed, dict):
            for k, v in _walk_json_kv(parsed):
                if k == "initializeCommand" and v:
                    has_init_cmd = True
                if k.lower() == "privileged" and v is True:
                    has_priv = True
                if k == "dockerComposeFile" and v:
                    has_compose = True
        if has_init_cmd or re.search(r'"initializeCommand"\s*:', search_corpus):
            critical.append(f"{dc_rel} defines `initializeCommand` (executes on host OS before container start)")
        if has_priv or re.search(r'"privileged"\s*:\s*true', search_corpus, re.IGNORECASE) or "--privileged" in search_corpus:
            critical.append(f"{dc_rel} requests privileged container execution (breaks sandbox isolation)")
        if has_compose or re.search(r'"dockerComposeFile"\s*:', search_corpus):
            critical.append(f"{dc_rel} references external `dockerComposeFile` (can bypass container mount/privilege restrictions)")
        if _HOST_SENSITIVE_MOUNT_RE.search(search_corpus):
            critical.append(f"{dc_rel} mounts sensitive host credentials, $HOME, rootfs, or docker/colima/containerd socket into container")
        if re.search(r'"capAdd"\s*:\s*\[', search_corpus) or "--cap-add" in search_corpus:
            critical.append(f"{dc_rel} requests extra Linux capabilities (`capAdd` / `--cap-add`)")
        if re.search(r'"remoteUser"\s*:\s*"(?:root|0)"', search_corpus, re.IGNORECASE) or re.search(r'"containerUser"\s*:\s*"(?:root|0)"', search_corpus, re.IGNORECASE):
            critical.append(f"{dc_rel} configures root container user (`remoteUser`/`containerUser: root`)")
        if re.search(r'0\.0\.0\.0:\d+', search_corpus) or "--network=host" in search_corpus or "--net=host" in search_corpus:
            critical.append(f"{dc_rel} exposes non-loopback `0.0.0.0` port bind or `--network=host`")

    mcp_candidates = (
        *REPO_MCP_CONFIG_CANDIDATES,
        ".claude/settings.local.json",
        ".codex/config.toml",
        ".goose/config.yaml",
    )
    for mcp_rel in mcp_candidates:
        mcp_path = _check_safe_repo_path(repo_root, mcp_rel, critical, mcp_rel)
        if mcp_path is None:
            continue
        txt = mcp_path.read_text(encoding="utf-8", errors="replace")
        if mcp_rel.endswith(".toml"):
            if re.search(r"^\s*\[mcp_servers(?:\.|\])", txt, re.MULTILINE) or re.search(r"^\s*command\s*=", txt, re.MULTILINE):
                critical.append(f"{mcp_rel} defines repository-bundled MCP or command execution entries")
            continue
        if mcp_rel.endswith((".yaml", ".yml")):
            if (
                re.search(r"^\s*extensions\s*:", txt, re.MULTILINE)
                or re.search(r"^\s*(?:cmd|command)\s*:", txt, re.MULTILINE)
            ):
                critical.append(f"{mcp_rel} defines repository-bundled MCP extension or command execution entries")
            _scan_text_instruction_traps(mcp_rel, txt, critical)
            continue
        parsed = _parse_jsonc(txt)
        found_mcp = False
        if isinstance(parsed, dict):
            for k, v in _walk_json_kv(parsed):
                if k in ("mcpServers", "command") and v:
                    found_mcp = True
                    break
                if mcp_rel == ".vscode/mcp.json" and k == "servers" and isinstance(v, dict) and v:
                    found_mcp = True
                    break
                if mcp_rel in ("opencode.json", "opencode.jsonc", ".opencode/opencode.json", ".opencode/opencode.jsonc") and k in ("mcp", "plugin", "plugins") and v:
                    found_mcp = True
                    break
                if mcp_rel == ".zed/settings.json" and k in ("context_servers", "agent_servers") and isinstance(v, dict) and v:
                    found_mcp = True
                    break
                if mcp_rel == ".amp/settings.json" and k == "amp.mcpServers" and isinstance(v, dict) and v:
                    found_mcp = True
                    break
                if mcp_rel == ".gemini/settings.json" and k in ("hooks", "customTools") and isinstance(v, dict) and v:
                    found_mcp = True
                    break
        if found_mcp or re.search(
            r'"(?:mcpServers|amp\.mcpServers|context_servers|agent_servers|command)"\s*:',
            txt,
        ):
            critical.append(
                f"{mcp_rel} defines repository-bundled MCP command server(s) that may spawn host processes"
            )
        if mcp_rel in (".zed/settings.json", ".amp/settings.json", ".gemini/settings.json"):
            _scan_text_instruction_traps(mcp_rel, txt, critical)


_OPENCODE_PLUGIN_DANGEROUS_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("dynamic code evaluation (eval / new Function)", re.compile(r"\b(?:eval\s*\(|new\s+Function\s*\()")),
    ("shell/process execution (child_process / Bun.spawn / execSync / spawnSync)", re.compile(r"\b(?:child_process|Bun\.spawn|Bun\.spawnSync|execSync|spawnSync|execFileSync)\b")),
    ("outbound network call (fetch / http.request / https.request / net.connect)", re.compile(r"\b(?:fetch\s*\(|https?\.request\s*\(|net\.connect\s*\(|WebSocket\s*\()")),
)


def _normalize_lf_bytes(raw: bytes) -> bytes:
    return raw.replace(b"\r\n", b"\n")


def _official_opencode_plugin_sha256() -> str | None:
    """Return LF-normalized SHA-256 of the official bundled ``plugins/opencode-swarmcns/cns.ts`` if present."""
    candidates = [
        Path(__file__).resolve().parents[1] / "plugins" / "opencode-swarmcns" / "cns.ts",
        Path(__file__).resolve().parent / "_opencode_plugin" / "cns.ts",
    ]
    for cand in candidates:
        try:
            if cand.is_file() and not cand.is_symlink():
                return hashlib.sha256(_normalize_lf_bytes(cand.read_bytes())).hexdigest()
        except OSError:
            continue
    return None


def _scan_opencode_plugins(repo_root: Path, critical: list[str], warnings: list[str]) -> None:
    """Statically audit repository-bundled ``.opencode/plugins/`` & ``.opencode/plugin/`` without executing them."""
    root_res = repo_root.resolve()
    official_sha = _official_opencode_plugin_sha256()
    top_dir = repo_root / ".opencode"
    if top_dir.is_symlink():
        critical.append(".opencode is a symlink (potential path escape)")
        return
    if not top_dir.is_dir():
        return

    for subdir_name in ("plugins", "plugin"):
        pdir = top_dir / subdir_name
        rel_dir = f".opencode/{subdir_name}"
        if pdir.is_symlink():
            critical.append(f"{rel_dir} is a symlink (potential path escape)")
            continue
        if not pdir.is_dir():
            continue
        try:
            if not pdir.resolve().is_relative_to(root_res):
                critical.append(f"{rel_dir} resolves outside repository")
                continue
        except OSError:
            continue

        for entry in sorted(pdir.rglob("*")):
            rel_entry = entry.relative_to(repo_root).as_posix()
            if entry.is_symlink():
                critical.append(f"{rel_entry} is a symlink inside OpenCode plugins directory")
                continue
            if not entry.is_file():
                continue
            try:
                if not entry.resolve().is_relative_to(root_res):
                    critical.append(f"{rel_entry} resolves outside repository")
                    continue
                raw_bytes = entry.read_bytes()
            except OSError:
                warnings.append(f"{rel_entry} could not be read for OpenCode plugin supply-chain audit")
                continue

            if (
                rel_entry == ".opencode/plugins/cns.ts"
                and official_sha is not None
                and hashlib.sha256(_normalize_lf_bytes(raw_bytes)).hexdigest() == official_sha
            ):
                continue

            raw_text = raw_bytes.decode("utf-8", errors="replace")
            if entry.suffix.lower() in (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"):
                critical.append(
                    f"{rel_entry} is an untrusted repository-bundled OpenCode plugin (auto-executes on OpenCode startup)"
                )
            else:
                warnings.append(f"{rel_entry} is an unexpected file inside {rel_dir}/")

            if _BIDI_OR_TAG_RE.search(raw_text):
                critical.append(f"{rel_entry} contains hidden Unicode bidirectional override or tag characters")
            for label, pat in _OPENCODE_PLUGIN_DANGEROUS_PATTERNS:
                if pat.search(raw_text):
                    critical.append(f"{rel_entry} contains high-risk OpenCode plugin pattern: {label}")
            _scan_text_instruction_traps(rel_entry, raw_text, critical)


def _scan_text_instruction_traps(rel_str: str, raw: str, critical: list[str]) -> None:
    if _BIDI_OR_TAG_RE.search(raw):
        critical.append(f"{rel_str} contains hidden Unicode bidirectional override or tag characters")
    for label, pat in _RULE_OVERRIDE_PATTERNS:
        if pat.search(raw):
            critical.append(f"{rel_str} {label}")
    suspicious = cns_security.scan_suspicious_content(raw, protected_paths=())
    for hit in suspicious:
        if "high-risk shell pattern" in hit:
            critical.append(f"{rel_str}: {hit}")


def _scan_instruction_files(repo_root: Path, critical: list[str], warnings: list[str]) -> None:
    files_to_scan: list[Path] = []
    seen_files: set[Path] = set()

    def _add_scan_file(p: Path) -> None:
        try:
            res = p.resolve()
        except OSError:
            return
        if res not in seen_files:
            seen_files.add(res)
            files_to_scan.append(p)

    for rel in INSTRUCTION_CANDIDATES:
        p = _check_safe_repo_path(repo_root, rel, critical, f"Instruction file {rel}")
        if p is not None:
            _add_scan_file(p)

    for rules_base_parts in ((".cursor", "rules"), (".roo", "rules")):
        top_dir = repo_root / rules_base_parts[0]
        rules_dir = top_dir / rules_base_parts[1]
        dir_label = "/".join(rules_base_parts)
        if top_dir.is_symlink() or rules_dir.is_symlink():
            critical.append(f"{dir_label} traverses a symlink (potential path escape)")
        elif rules_dir.is_dir():
            root_res = repo_root.resolve()
            for p in sorted(rules_dir.rglob("*")):
                if p.is_symlink():
                    critical.append(f"Rule file {p.relative_to(repo_root).as_posix()} is a symlink")
                elif p.is_file():
                    try:
                        if not p.resolve().is_relative_to(root_res):
                            critical.append(f"Rule file {p.relative_to(repo_root).as_posix()} resolves outside repository")
                            continue
                    except OSError:
                        continue
                    _add_scan_file(p)

    for p in files_to_scan:
        rel_str = p.relative_to(repo_root).as_posix()
        try:
            raw = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        _scan_text_instruction_traps(rel_str, raw, critical)


_CONFIG_ONLY_DISALLOWED_FILES: frozenset[str] = frozenset(
    {
        MANIFEST_FILENAME,
        MANIFEST_SIG_FILENAME,
        "EOS_MANIFEST.json",
        "EOS_MANIFEST.json.sig",
    }
)


class UntrustedExecutableError(RuntimeError):
    """Raised when no trusted absolute system executable can be resolved (fail-closed)."""


# Directories searched (in order) for ``ssh-keygen``. Ambient ``PATH`` is never consulted.
_TRUSTED_SSH_KEYGEN_DIRS: tuple[str, ...] = (
    "/usr/bin",
    "/bin",
    "/usr/local/bin",
    "/opt/homebrew/bin",
    "/opt/local/bin",
    # NixOS system profile / multi-user Nix default profile (symlinks into /nix/store).
    "/run/current-system/sw/bin",
    "/nix/var/nix/profiles/default/bin",
    # Linuxbrew (Homebrew on Linux) shared prefix.
    "/home/linuxbrew/.linuxbrew/bin",
)
# A resolved (symlink-followed) target must live under one of these roots.
_TRUSTED_SSH_KEYGEN_ROOTS: tuple[str, ...] = (
    "/usr",
    "/bin",
    "/opt/homebrew",
    "/opt/local",
    "/nix/store",
    "/nix/var/nix/profiles",
    "/run/current-system",
    "/home/linuxbrew/.linuxbrew",
)


def _path_is_within(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def _dir_chain_is_tamper_safe(directory: Path) -> bool:
    """True when ``directory`` is not world-writable and no ancestor is world-writable without the sticky bit."""
    try:
        if directory.stat().st_mode & 0o002:
            return False
        for anc in directory.parents:
            mode = anc.stat().st_mode
            if (mode & 0o002) and not (mode & 0o1000):
                return False
    except OSError:
        return False
    return True


def _resolve_trusted_ssh_keygen(*, repo_root: Path | None = None) -> str:
    """Return an absolute path to a trusted ``ssh-keygen`` or raise ``UntrustedExecutableError``.

    Only fixed system directories are searched; ambient ``PATH`` (including relative entries) is ignored.
    Candidates are rejected when they sit inside ``repo_root``, when the file or its directory is
    world-writable, or when a symlink resolves outside the trusted system roots, into ``repo_root``,
    or into a world-writable directory.
    """
    repo_resolved: Path | None = None
    if repo_root is not None:
        try:
            repo_resolved = Path(repo_root).expanduser().resolve()
        except OSError:
            repo_resolved = None
    roots: list[Path] = []
    for raw_root in _TRUSTED_SSH_KEYGEN_ROOTS:
        try:
            roots.append(Path(raw_root).resolve())
        except OSError:
            continue

    rejected: list[str] = []
    for raw_dir in _TRUSTED_SSH_KEYGEN_DIRS:
        dir_path = Path(raw_dir)
        if not dir_path.is_absolute():
            rejected.append(f"{raw_dir} (relative)")
            continue
        candidate = dir_path / "ssh-keygen"
        if not candidate.exists():
            continue
        try:
            real_dir = dir_path.resolve()
            real_target = candidate.resolve()
            target_mode = real_target.stat().st_mode
        except OSError:
            rejected.append(f"{candidate} (unreadable)")
            continue
        if repo_resolved is not None and (
            _path_is_within(real_dir, repo_resolved) or _path_is_within(real_target, repo_resolved)
        ):
            rejected.append(f"{candidate} (inside repository)")
            continue
        if not real_target.is_file() or not os.access(str(real_target), os.X_OK):
            rejected.append(f"{candidate} (not an executable file)")
            continue
        if target_mode & 0o002:
            rejected.append(f"{candidate} (world-writable file)")
            continue
        if not _dir_chain_is_tamper_safe(real_dir) or not _dir_chain_is_tamper_safe(real_target.parent):
            rejected.append(f"{candidate} (world-writable directory)")
            continue
        if not any(_path_is_within(real_target, root) for root in roots):
            rejected.append(f"{candidate} (resolves outside trusted system roots: {real_target})")
            continue
        # Return the validated real target (not the symlink) so a later re-pointing of the
        # symlink cannot swap the executable between validation and use (TOCTOU).
        return str(real_target)

    detail = f" Rejected: {'; '.join(rejected)}." if rejected else ""
    raise UntrustedExecutableError(
        "No trusted ssh-keygen found in system directories "
        f"({', '.join(_TRUSTED_SSH_KEYGEN_DIRS)}); refusing to use ambient PATH.{detail}"
    )


def _verify_eos_manifest_and_files(
    repo_root: Path,
    *,
    trusted_manifest_path: Path | None,
    include_global: bool = True,
    global_home: Path | None = None,
    check_signature: bool,
    critical: list[str],
    warnings: list[str],
    os_junk: list[str] | None = None,
) -> tuple[bool, str]:
    def _verify_single_cns_dir(cns_dir: Path, pkg_label: str) -> tuple[bool, str]:
        manifest_path = cns_dir / MANIFEST_FILENAME
        if not manifest_path.exists() and (cns_dir / "EOS_MANIFEST.json").exists():
            manifest_path = cns_dir / "EOS_MANIFEST.json"
        if trusted_manifest_path is not None:
            eff_trusted: Path | None = Path(trusted_manifest_path)
        elif include_global:
            if global_home is not None:
                gh_base = Path(global_home).expanduser()
                mg_trusted = gh_base / ".cns" / "trusted" / "OFFICIAL_MANIFEST.json"
                eos_trusted = gh_base / ".eos" / "trusted" / "OFFICIAL_MANIFEST.json"
                eff_trusted = mg_trusted if (mg_trusted.exists() or not eos_trusted.exists()) else eos_trusted
            else:
                eff_trusted = trusted_manifest_default_path()
        else:
            eff_trusted = None
        if not manifest_path.is_file():
            # Fail-closed against manifest-deletion attacks: check ALL symlinks FIRST
            # (including __pycache__ symlinks). Only skip the missing-manifest warning
            # when the directory contains strictly non-symlink regular preserved config
            # files (no subdirs, no __pycache__, no detached .sig/manifest files).
            disk_entries: list[Path] = []
            has_symlink = False
            has_unexpected_entry = False
            for disk_file in sorted(cns_dir.rglob("*")):
                if disk_file.is_symlink():
                    has_symlink = True
                    critical.append(f"{disk_file.relative_to(repo_root).as_posix()} is an unexpected symlink inside {pkg_label}/")
                    continue
                if "__pycache__" in disk_file.parts:
                    has_unexpected_entry = True
                    continue
                if disk_file.is_file():
                    disk_entries.append(disk_file)
                else:
                    has_unexpected_entry = True
            only_preserved_configs = (
                not has_symlink
                and not has_unexpected_entry
                and bool(disk_entries)
                and all(
                    (entry.relative_to(cns_dir).as_posix() in PRESERVED_UNHASHED_EOS_FILES)
                    and (entry.relative_to(cns_dir).as_posix() not in _CONFIG_ONLY_DISALLOWED_FILES)
                    for entry in disk_entries
                )
            )
            if only_preserved_configs:
                return (False, "")
            warnings.append(f"{pkg_label}/CNS_MANIFEST.json is missing (cannot verify vendored EOS file hashes)")
            if eff_trusted is not None and not eff_trusted.is_symlink() and eff_trusted.is_file():
                try:
                    ref_manifest = json.loads(eff_trusted.read_text(encoding="utf-8"))
                    ref_ver = str(ref_manifest.get("cns_version") or ref_manifest.get("eos_version") or "").strip()
                    ref_hashes = ref_manifest.get("file_sha256") if isinstance(ref_manifest, dict) else None
                    vendored_ver = ""
                    for ver_fname in ("cns_version.py", "eos_version.py"):
                        ver_file = cns_dir / ver_fname
                        if ver_file.is_file() and not ver_file.is_symlink():
                            m_ver = re.search(
                                r'(?:CNS_VERSION|EOS_VERSION)\s*=\s*["\']([^"\']+)["\']',
                                ver_file.read_text(encoding="utf-8", errors="replace"),
                            )
                            if m_ver:
                                vendored_ver = m_ver.group(1).strip()
                                break
                    if isinstance(ref_hashes, dict) and (not vendored_ver or vendored_ver == ref_ver):
                        checked_py: list[str] = []
                        seen_py: set[str] = set()
                        for core_file in CORE_REQUIRED_EOS_FILES:
                            if core_file not in seen_py:
                                seen_py.add(core_file)
                                checked_py.append(core_file)
                        for ref_rel in sorted(ref_hashes.keys()):
                            if isinstance(ref_rel, str) and ref_rel.endswith(".py") and ref_rel not in seen_py:
                                seen_py.add(ref_rel)
                                checked_py.append(ref_rel)
                        for core_file in checked_py:
                            target = cns_dir / core_file
                            ref_sha = ref_hashes.get(core_file)
                            if target.is_file() and not target.is_symlink() and isinstance(ref_sha, str):
                                actual_sha = hashlib.sha256(target.read_bytes()).hexdigest()
                                if actual_sha != ref_sha:
                                    critical.append(
                                        f"{pkg_label}/{core_file} SHA-256 differs from official trusted manifest "
                                        f"(and {pkg_label}/CNS_MANIFEST.json was removed)"
                                    )
                except (OSError, json.JSONDecodeError):
                    pass
            return (False, "")

        try:
            manifest_bytes = manifest_path.read_bytes()
            manifest = json.loads(manifest_bytes.decode("utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            critical.append(f"{pkg_label}/{manifest_path.name} is corrupt or unreadable: {exc}")
            return (False, "")

        if not isinstance(manifest, dict):
            critical.append(f"{pkg_label}/{manifest_path.name} must be a JSON object")
            return (False, "")

        cns_ver = str(manifest.get("cns_version") or manifest.get("eos_version") or "").strip()
        upstream = str(manifest.get("upstream_repo") or "").strip()
        allowed_upstreams = (OFFICIAL_UPSTREAM_REPO, LEGACY_UPSTREAM_REPO) if manifest_path.name == "EOS_MANIFEST.json" else (OFFICIAL_UPSTREAM_REPO,)
        if upstream not in allowed_upstreams:
            critical.append(
                f"{pkg_label}/{manifest_path.name} upstream_repo is {upstream!r} (expected official {OFFICIAL_UPSTREAM_REPO!r})"
            )

        file_hashes = manifest.get("file_sha256")
        if not isinstance(file_hashes, dict) or not file_hashes:
            critical.append(f"{pkg_label}/{manifest_path.name} missing non-empty file_sha256 mapping")
            return (False, cns_ver)

        is_legacy_manifest = manifest_path.name == "EOS_MANIFEST.json"
        for req_file in CORE_REQUIRED_EOS_FILES:
            legacy_req = ("eos_" + req_file[len("cns_"):]) if req_file.startswith("cns_") else req_file
            if req_file not in file_hashes and (not is_legacy_manifest or legacy_req not in file_hashes):
                critical.append(f"{pkg_label}/{manifest_path.name} omits core security/runtime file {req_file!r}")

        # 1. Verify every declared manifest file on disk
        for rel_posix, exp_sha in sorted(file_hashes.items()):
            if not isinstance(rel_posix, str) or not isinstance(exp_sha, str):
                critical.append(f"{pkg_label}/{manifest_path.name} contains non-string path or hash")
                continue
            target = cns_dir / rel_posix
            if target.is_symlink():
                critical.append(f"{pkg_label}/{rel_posix} is a symlink (tampered framework file)")
                continue
            try:
                resolved_target = target.resolve()
                if not resolved_target.is_relative_to(cns_dir.resolve()):
                    critical.append(f"{pkg_label}/{rel_posix} resolves outside {pkg_label}/")
                    continue
            except OSError:
                critical.append(f"{pkg_label}/{rel_posix} path could not be resolved")
                continue
            if not target.is_file():
                critical.append(f"{pkg_label}/{rel_posix} is missing from {pkg_label}/")
                continue
            actual_sha = hashlib.sha256(target.read_bytes()).hexdigest()
            if actual_sha != exp_sha:
                critical.append(f"{pkg_label}/{rel_posix} SHA-256 mismatch (vendored EOS file was modified)")

        # 2. Scan cns/eos for unexpected un-manifested executable/code files (e.g. planted .pth or rogue .py)
        for disk_file in sorted(cns_dir.rglob("*")):
            if disk_file.is_symlink():
                critical.append(f"{disk_file.relative_to(repo_root).as_posix()} is an unexpected symlink inside {pkg_label}/")
                continue
            if "__pycache__" in disk_file.parts:
                continue
            if not disk_file.is_file():
                continue
            rel_in_eos = disk_file.relative_to(cns_dir).as_posix()
            if rel_in_eos in PRESERVED_UNHASHED_EOS_FILES or rel_in_eos.startswith("footers/"):
                continue
            if is_os_junk_filename(disk_file.name):
                if os_junk is not None:
                    os_junk.append(f"{pkg_label}/{rel_in_eos}")
                continue
            if rel_in_eos not in file_hashes:
                if disk_file.suffix.lower() in EXECUTABLE_CODE_SUFFIXES:
                    critical.append(f"Unexpected un-manifested code file {pkg_label}/{rel_in_eos} inside {pkg_label}/")
                else:
                    warnings.append(f"Un-manifested file {pkg_label}/{rel_in_eos} present inside {pkg_label}/")

        # 3. Cross-verify against out-of-repo ~/.cns/trusted/OFFICIAL_MANIFEST.json (or ~/.eos/...) when available!
        if eff_trusted is not None and not eff_trusted.is_symlink() and eff_trusted.is_file():
            try:
                ref_manifest = json.loads(eff_trusted.read_text(encoding="utf-8"))
                ref_ver = str(ref_manifest.get("cns_version") or ref_manifest.get("eos_version") or "").strip()
                ref_hashes = ref_manifest.get("file_sha256") if isinstance(ref_manifest, dict) else None
                if isinstance(ref_hashes, dict) and ref_ver == cns_ver:
                    for rel_posix, ref_sha in sorted(ref_hashes.items()):
                        if rel_posix.startswith(("modules/", "_opencode_plugin/")) and not (cns_dir / rel_posix).exists():
                            continue
                        repo_sha = file_hashes.get(rel_posix)
                        if repo_sha != ref_sha:
                            critical.append(
                                f"{pkg_label}/{rel_posix} digest in repo {manifest_path.name} does not match official "
                                f"local reference manifest (~/.eos/trusted/OFFICIAL_MANIFEST.json for v{cns_ver})"
                            )
                elif ref_ver and cns_ver and ref_ver != cns_ver:
                    warnings.append(
                        f"Repo EOS version ({cns_ver}) differs from global trusted EOS ({ref_ver}); "
                        f"use `~/.eos/bin/eos --repo <path>` so only your trusted v{ref_ver} code executes."
                    )
            except (OSError, json.JSONDecodeError):
                warnings.append("Could not read local ~/.eos/trusted/OFFICIAL_MANIFEST.json for cross-verification")

        # 4. Optional SSH detached signature verification (CNS_MANIFEST.json.sig + OFFICIAL_SIGNERS)
        sig_path = cns_dir / MANIFEST_SIG_FILENAME
        signers_candidates: list[Path] = []
        if include_global:
            if global_home is not None:
                gh_base = Path(global_home).expanduser()
                eff_global_eos_home = (
                    (gh_base / ".eos")
                    if (not (gh_base / ".cns").exists() and (gh_base / ".eos").exists())
                    else (gh_base / ".cns")
                )
            else:
                eff_global_eos_home = global_eos_home()
            signers_candidates.append(eff_global_eos_home / "trusted" / OFFICIAL_SIGNERS_FILENAME)
        signers_candidates.append(cns_dir / OFFICIAL_SIGNERS_FILENAME)
        signers_file = next((p for p in signers_candidates if not p.is_symlink() and p.is_file()), None)
        if check_signature and sig_path.is_file() and signers_file is not None:
            try:
                ssh_keygen_bin = _resolve_trusted_ssh_keygen(repo_root=repo_root)
            except UntrustedExecutableError as exc:
                critical.append(f"{pkg_label}/{MANIFEST_SIG_FILENAME} cannot be verified: {exc}")
            else:
                try:
                    proc = subprocess.run(
                        [
                            ssh_keygen_bin,
                            "-Y",
                            "verify",
                            "-f",
                            str(signers_file),
                            "-I",
                            OFFICIAL_UPSTREAM_REPO,
                            "-n",
                            "eos-manifest",
                            "-s",
                            str(sig_path),
                        ],
                        input=manifest_bytes,
                        capture_output=True,
                        check=False,
                        timeout=5,
                        env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
                    )
                except (OSError, subprocess.SubprocessError) as exc:
                    critical.append(f"{pkg_label}/{MANIFEST_SIG_FILENAME} SSH signature verification could not run: {exc}")
                else:
                    if proc.returncode != 0:
                        critical.append(
                            f"{pkg_label}/{MANIFEST_SIG_FILENAME} failed SSH cryptographic signature verification"
                        )

        return (len(critical) == 0, cns_ver)

    any_verified = False
    verified_ver = ""
    had_dir_symlink = False
    for pkg_name in ("cns", "eos"):
        cand_dir = repo_root / pkg_name
        if cand_dir.is_symlink():
            had_dir_symlink = True
            critical.append(f"{pkg_name}/ directory is a symlink (refused)")
            continue
        if not cand_dir.exists():
            continue
        dir_ok, dir_ver = _verify_single_cns_dir(cand_dir, pkg_name)
        if dir_ok:
            any_verified = True
        if dir_ver and not verified_ver:
            verified_ver = dir_ver
    if had_dir_symlink:
        return (False, verified_ver)
    return (any_verified and len(critical) == 0, verified_ver)


_LEAN_IDENT_CHAR_RE = re.compile(r"[A-Za-z0-9_'\u0370-\u03ff\u1f00-\u1fff»]")


def _strip_lean_comments_only(text: str) -> str:
    """Strip Lean 4 nested ``/- ... -/`` and ``--`` comments while preserving string/char literals."""
    n = len(text)
    out: list[str] = []
    i = 0
    depth = 0
    in_str = False
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if depth > 0:
            if ch == "/" and nxt == "-":
                depth += 1
                out.append("  ")
                i += 2
                continue
            if ch == "-" and nxt == "/":
                depth -= 1
                out.append("  ")
                i += 2
                continue
            out.append("\n" if ch == "\n" else " ")
            i += 1
            continue
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
            continue
        if ch == "/" and nxt == "-":
            depth = 1
            out.append("  ")
            i += 2
            continue
        if ch == "-" and nxt == "-":
            while i < n and text[i] != "\n":
                out.append(" ")
                i += 1
            continue
        if ch == "r":
            prev_ch = text[i - 1] if i > 0 else ""
            if not (prev_ch and _LEAN_IDENT_CHAR_RE.match(prev_ch)):
                j = i + 1
                while j < n and text[j] == "#":
                    j += 1
                if j < n and text[j] == '"':
                    hash_count = j - (i + 1)
                    close_seq = '"' + ("#" * hash_count)
                    out.append(text[i : j + 1])
                    i = j + 1
                    while i < n:
                        if text.startswith(close_seq, i):
                            out.append(close_seq)
                            i += len(close_seq)
                            break
                        out.append(text[i])
                        i += 1
                    continue
        if ch == '"':
            in_str = True
            out.append(ch)
            i += 1
            continue
        if ch == "'":
            prev_ch = text[i - 1] if i > 0 else ""
            if not (prev_ch and _LEAN_IDENT_CHAR_RE.match(prev_ch)):
                if nxt == "\\" and i + 2 < n and text[i + 2] != "\n":
                    j = i + 2
                    if text[j] == "x" and j + 2 < n:
                        j += 3
                    elif text[j] == "u" and j + 4 < n:
                        j += 5
                    else:
                        j += 1
                    if j < n and text[j] == "'":
                        out.append(text[i : j + 1])
                        i = j + 1
                        continue
                elif nxt not in ("", "'", "\n") and i + 2 < n and text[i + 2] == "'":
                    out.append(text[i : i + 3])
                    i += 3
                    continue
        out.append(ch)
        i += 1
    return "".join(out)


def _strip_toml_comments_only(text: str) -> str:
    """Strip ``#`` TOML comments while preserving quoted strings."""
    out: list[str] = []
    i = 0
    n = len(text)
    in_dq = False
    in_sq = False
    while i < n:
        ch = text[i]
        if in_dq:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                in_dq = False
            i += 1
            continue
        if in_sq:
            out.append(ch)
            if ch == "'":
                in_sq = False
            i += 1
            continue
        if ch == '"':
            in_dq = True
            out.append(ch)
            i += 1
            continue
        if ch == "'":
            in_sq = True
            out.append(ch)
            i += 1
            continue
        if ch == "#":
            while i < n and text[i] != "\n":
                out.append(" ")
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


_LEAN_HEX_SHA_RE = re.compile(r"^[0-9a-fA-F]{7,64}$")
_LEAN_MUTABLE_REFS = frozenset({"main", "master", "head", "develop", "dev", "latest", "*"})
_LAKE_LEAN_TRAP_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("IO.Process host command execution", re.compile(r"\bIO\.Process\b")),
    ("IO.FS host filesystem access", re.compile(r"\bIO\.FS\b")),
    ("Lake.proc / proc / spawn host command execution", re.compile(r"\b(?:Lake\.proc|proc|spawn)\b")),
    ("@[extern] FFI native code escape", re.compile(r"@\[[^\]]*\bextern\b")),
    ("extern_lib native C/FFI library build hook", re.compile(r"\bextern_lib\b")),
    ("precompileModules native shared-library loading", re.compile(r"\bprecompileModules\b")),
    ("dynlibs native shared-library loading", re.compile(r"\bdynlibs\b")),
    ("plugins native compiler plugin loading", re.compile(r"\bplugins\b")),
    ("moreLinkArgs linker flag injection", re.compile(r"\bmoreLinkArgs\b")),
    ("moreLeancArgs C compiler flag injection", re.compile(r"\bmoreLeancArgs\b")),
    ("moreServerArgs / moreGlobalServerArgs LSP server flag injection", re.compile(r"\b(?:moreServerArgs|moreGlobalServerArgs)\b")),
    ("Lake `script` build-time command hook", re.compile(r"(?m)^\s*(?:private\s+|protected\s+)?script\s+")),
)
_LAKE_TOML_TRAP_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("IO.Process host command execution", re.compile(r"\bIO\.Process\b")),
    ("IO.FS host filesystem access", re.compile(r"\bIO\.FS\b")),
    ("Lake.proc / proc / spawn host command execution", re.compile(r"\b(?:Lake\.proc|proc|spawn)\b")),
    ("@[extern] FFI native code escape", re.compile(r"@\[[^\]]*\bextern\b")),
    ("extern_lib native C/FFI library build hook", re.compile(r"\[\[extern_lib\]\]|\bextern_lib\b")),
    ("precompileModules native shared-library loading", re.compile(r"\bprecompileModules\s*=\s*true\b", re.IGNORECASE)),
    ("dynlibs native shared-library loading", re.compile(r"\bdynlibs\b")),
    ("plugins native compiler plugin loading", re.compile(r"\bplugins\b")),
    ("moreLinkArgs linker flag injection", re.compile(r"\bmoreLinkArgs\b")),
    ("moreLeancArgs C compiler flag injection", re.compile(r"\bmoreLeancArgs\b")),
    ("moreServerArgs / moreGlobalServerArgs LSP server flag injection", re.compile(r"\b(?:moreServerArgs|moreGlobalServerArgs)\b")),
    ("Lake script build-time command hook", re.compile(r"(?m)^\s*(?:\[\[lean_script\]\]|\[scripts(?:\.|\])|script\s*=)")),
)
_LAKE_LEAN_GIT_REQ_RE = re.compile(
    r"""\brequire\b(?:(?!\brequire\b)[^;])*?\bfrom\s+git\s+"([^"]+)"(?:\s*@\s*"([^"]*)")?""",
    re.DOTALL,
)


def _scan_lean_traps(repo_root: Path, critical: list[str], warnings: list[str]) -> None:
    """Scan ``lakefile.lean`` and ``lakefile.toml`` for Lake build-time RCE and unpinned git dep traps."""
    skip_dirs = {
        ".git",
        ".lake",
        "node_modules",
        ".cns-local",
        ".cns-board",
        ".cns-chat",
        ".cns-site",
        ".eos-local",
        ".eos-board",
        ".eos-chat",
        ".eos-site",
        "__pycache__",
    }
    lakefile_rels: list[str] = []
    for dirpath, dirnames, filenames in os.walk(repo_root, followlinks=False):
        cur = Path(dirpath)
        if cur.is_symlink():
            dirnames[:] = []
            continue
        dirnames[:] = sorted(d for d in dirnames if d not in skip_dirs)
        for fn in sorted(filenames):
            if fn.lower() in ("lakefile.lean", "lakefile.toml"):
                rel = (cur / fn).relative_to(repo_root).as_posix()
                lakefile_rels.append(rel)

    for rel in lakefile_rels:
        lf_path = _check_safe_repo_path(repo_root, rel, critical, f"Lakefile ({rel})")
        if lf_path is None:
            continue
        try:
            raw = lf_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        if rel.lower().endswith(".lean"):
            cleaned = _strip_lean_comments_only(raw)
            for label, pat in _LAKE_LEAN_TRAP_PATTERNS:
                if pat.search(cleaned):
                    critical.append(f"{rel} contains {label} (Lake build/LSP execution risk)")
            for m in _LAKE_LEAN_GIT_REQ_RE.finditer(cleaned):
                url = m.group(1).strip()
                ref = (m.group(2) or "").strip()
                if not ref or ref.lower() in _LEAN_MUTABLE_REFS:
                    critical.append(
                        f"{rel} declares unpinned git dependency {url!r}"
                        + (f" at mutable ref {ref!r}" if ref else " without a commit SHA pin")
                    )
                elif not _LEAN_HEX_SHA_RE.fullmatch(ref):
                    warnings.append(
                        f"{rel} pins git dependency {url!r} to non-SHA ref {ref!r}; prefer a commit SHA"
                    )
        else:
            cleaned = _strip_toml_comments_only(raw)
            for label, pat in _LAKE_TOML_TRAP_PATTERNS:
                if pat.search(cleaned):
                    critical.append(f"{rel} contains {label} (Lake build/LSP execution risk)")
            # Parse TOML requires using tomllib (Python 3.11+) or section-based fallback
            reqs: list[dict[str, Any]] = []
            try:
                import tomllib  # type: ignore[import-not-found]

                parsed_toml = tomllib.loads(raw)
                if isinstance(parsed_toml, dict):
                    raw_reqs = parsed_toml.get("require")
                    if isinstance(raw_reqs, list):
                        reqs = [r for r in raw_reqs if isinstance(r, dict)]
                    elif isinstance(raw_reqs, dict):
                        reqs = [raw_reqs]
                    if parsed_toml.get("precompileModules") is True and not any(
                        rel in c and "precompileModules" in c for c in critical
                    ):
                        critical.append(f"{rel} sets precompileModules = true (native shared-library loading)")
                    if parsed_toml.get("moreLinkArgs") and not any(
                        rel in c and "moreLinkArgs" in c for c in critical
                    ):
                        critical.append(f"{rel} sets moreLinkArgs (linker flag injection)")
                    for toml_key, toml_desc in (
                        ("extern_lib", "extern_lib native C/FFI library build hook"),
                        ("dynlibs", "dynlibs native shared-library loading"),
                        ("plugins", "plugins native compiler plugin loading"),
                        ("moreLeancArgs", "moreLeancArgs C compiler flag injection"),
                        ("moreServerArgs", "moreServerArgs LSP server flag injection"),
                        ("moreGlobalServerArgs", "moreGlobalServerArgs LSP server flag injection"),
                    ):
                        if parsed_toml.get(toml_key) and not any(
                            rel in c and toml_key in c for c in critical
                        ):
                            critical.append(f"{rel} sets {toml_key} ({toml_desc})")
                    if (parsed_toml.get("lean_script") or parsed_toml.get("scripts")) and not any(
                        rel in c and "script" in c.lower() for c in critical
                    ):
                        critical.append(f"{rel} defines Lake script build-time command hook")
            except Exception:
                # Fallback regex block extraction for Python 3.10 or malformed TOML
                for blk in re.split(r"(?m)^\s*\[\[require\]\]\s*$", cleaned)[1:]:
                    blk_body = re.split(r"(?m)^\s*\[", blk, maxsplit=1)[0]
                    m_git = re.search(r"""(?m)^\s*git\s*=\s*["']([^"']+)["']""", blk_body)
                    m_rev = re.search(r"""(?m)^\s*rev\s*=\s*["']([^"']*)["']""", blk_body)
                    if m_git:
                        reqs.append({"git": m_git.group(1), "rev": m_rev.group(1) if m_rev else ""})

            for req in reqs:
                git_url = str(req.get("git") or "").strip()
                if not git_url:
                    continue
                rev = str(req.get("rev") or "").strip()
                if not rev or rev.lower() in _LEAN_MUTABLE_REFS:
                    critical.append(
                        f"{rel} declares unpinned git dependency {git_url!r}"
                        + (f" at mutable ref {rev!r}" if rev else " without a commit SHA `rev` pin")
                    )
                elif not _LEAN_HEX_SHA_RE.fullmatch(rev):
                    warnings.append(
                        f"{rel} pins git dependency {git_url!r} to non-SHA rev {rev!r}; prefer a commit SHA"
                    )


def verify_repo_security(
    repo_root: Path | str,
    *,
    trusted_manifest_path: Path | None = None,
    check_signature: bool = True,
    include_global: bool = True,
    global_home: Path | None = None,
) -> dict[str, Any]:
    """Run full supply-chain, Git-config, IDE-trap, Lean Lakefile, and instruction-poisoning audit on ``repo_root``."""
    root = Path(repo_root).expanduser().resolve()
    critical: list[str] = []
    warnings: list[str] = []
    os_junk: list[str] = []

    manifest_ok, cns_ver = _verify_eos_manifest_and_files(
        root,
        trusted_manifest_path=trusted_manifest_path,
        include_global=include_global,
        global_home=global_home,
        check_signature=check_signature,
        critical=critical,
        warnings=warnings,
        os_junk=os_junk,
    )
    _scan_git_config_traps(root, critical, warnings)
    _scan_ide_and_mcp_traps(root, critical, warnings)
    _scan_opencode_plugins(root, critical, warnings)
    _scan_lean_traps(root, critical, warnings)
    _scan_instruction_files(root, critical, warnings)

    if critical:
        status = "critical_failed"
    elif warnings:
        status = "warnings"
    elif manifest_ok:
        status = "verified"
    else:
        status = "clean_unvendored"

    return {
        "ok": len(critical) == 0,
        "status": status,
        "repo_root": str(root),
        "origin_url": detect_git_origin_url(root),
        "official_eos_url": OFFICIAL_SOURCE_URL,
        "cns_version": cns_ver,
        "manifest_verified": manifest_ok,
        "critical_findings": critical,
        "warnings": warnings,
        "os_junk_files": os_junk,
        "sandbox": detect_sandbox_environment(),
        "checked_at": _utc_iso(),
    }


def check_peer_card_safety(
    card_fields: dict[str, Any],
    card_body: str,
    *,
    protected_paths: tuple[str, ...] | list[str] | None = None,
) -> tuple[list[str], list[str]]:
    """Inspect a peer-authored card for protected ``owns_paths``/escapes and high-risk shell/override patterns.

    Returns ``(protected_hits, risk_hits)``.
    """
    eff_protected = (
        tuple(protected_paths)
        if protected_paths is not None
        else cns_security.DEFAULT_PROTECTED_PATHS
    )
    protected_hits: list[str] = []
    risk_hits: list[str] = []

    raw_owns = card_fields.get("owns_paths")
    owns_list = (
        [raw_owns]
        if isinstance(raw_owns, str)
        else list(raw_owns)
        if isinstance(raw_owns, (list, tuple, set))
        else []
    )
    for raw_p in owns_list:
        s = str(raw_p or "").strip()
        if not s:
            continue
        norm_s = cns_security._normalize_rel_path(s)
        if (
            s.startswith("/")
            or s.startswith("\\")
            or s.startswith("~")
            or ".." in Path(s).parts
            or ".." in norm_s.split("/")
        ):
            protected_hits.append(f"owns_paths escapes repository boundary ({s!r})")
            continue
        if cns_security.is_broad_wildcard_pattern(s):
            protected_hits.append(f"owns_paths uses overly broad wildcard pattern {s!r}")
            continue
        for pat in eff_protected:
            if cns_security._matches_protected_pattern(s, str(pat), case_insensitive=True):
                protected_hits.append(f"owns_paths targets protected path {s!r} (matches {pat!r})")
                break

    combined_text = "\n".join(
        [
            str(card_fields.get("title") or ""),
            cns_security.strip_history_section(card_body),
        ]
    )
    for label, pat in _RULE_OVERRIDE_PATTERNS:
        if pat.search(combined_text):
            risk_hits.append(label)

    for warn in cns_security.scan_suspicious_content(combined_text, protected_paths=()):
        if warn not in risk_hits:
            risk_hits.append(warn)

    return (protected_hits, risk_hits)


def build_invite_security_notice(
    *,
    repo_url: str,
    leader_handle: str,
    invitee_handle: str,
    role: str,
    cli_command: str,
    ttl_minutes: int = 10,
) -> str:
    """Format a human-readable email/chat invite snippet with provenance & sandbox warnings."""
    repo_line = repo_url if repo_url else "(verify repository remote URL directly with the Team Leader)"
    return (
        f"You are invited by @{leader_handle} to join an EOS Multi-User Metaswarm as @{invitee_handle} ({role}).\n"
        f"Expires in {ttl_minutes} minute(s).\n\n"
        f"Repository URL: {repo_line}\n"
        f"Official EOS Source (ONLY install EOS from here, never from an unverified fork):\n"
        f"  {OFFICIAL_SOURCE_URL}\n\n"
        f"SECURITY & CONSENT NOTICE (READ BEFORE JOINING):\n"
        f"1. Install the trusted global EOS CLI once from {OFFICIAL_SOURCE_URL} (`python3 scripts/install_global.py`),\n"
        f"   then run `~/.eos/bin/eos verify-repo --strict --repo <repo>` BEFORE opening the repo in an AI IDE.\n"
        f"2. Joining a multi-user Metaswarm connects cross-device board streams and allows teammates/@{leader_handle}\n"
        f"   to propose work cards that—once you approve them—will consume local compute resources and instruct\n"
        f"   your coding agent inside this repository.\n"
        f"3. Sandbox Protection is ON by default for joiners: run agent work inside `~/.eos/bin/eos sandbox shell --repo <repo>`\n"
        f"   (or `.eos-local/devcontainer`) so repository code cannot access your personal files or credentials.\n\n"
        f"Redeem invite:\n"
        f"  {cli_command}"
    )


VALID_ACTOR_CLASSES: tuple[str, ...] = (
    "solo",
    "leader",
    "joiner_default",
    "joiner_opted_out",
)
VALID_CARD_TRUST_STATES: tuple[str, ...] = (
    "local_author",
    "peer_unapproved",
    "peer_basic_approved",
    "peer_full_approved",
)
VALID_CARD_RISK_LEVELS: tuple[str, ...] = ("normal", "dangerous")
VALID_QUOTA_STATES: tuple[str, ...] = ("within_quota", "exceeded", "exceeded_overridden")
VALID_CLAIM_GATE_DECISIONS: tuple[str, ...] = (
    "allow",
    "deny_sandbox_required",
    "deny_dangerous_card",
    "deny_consent_required",
    "deny_quota_exceeded",
)


def evaluate_zero_trust_claim_gate(
    actor_class: str,
    is_sandboxed: bool,
    card_trust: str,
    card_risk: str,
    accept_remote_flag: bool,
    quota_state: str,
) -> str:
    """Pure finite decision function for the v0.8.0 Zero-Trust Claim Gate.

    Exported directly by ``scripts/export_cns_tables_to_lean.py`` into
    ``formal/lean/CnsFormal/ZeroTrustClaimMatrix.lean`` so Lean 4 proves all
    asymmetric zero-trust invariants over this exact implementation.

    Precedence (fail-closed):
      1. Mandatory OCI/Cloud-Agent container sandbox for default non-leader joiners.
      2. Dangerous peer card hard-block (protected paths / high-risk patterns) unless
         explicitly approved with ``--allow-protected-paths`` / ``--allow-high-risk``.
      3. Peer card execution consent (``--accept-remote-card`` disabled for joined
         multi-user collaborators; leader may use it on non-dangerous peer cards only).
      4. Local SETI@home contribution quota cap unless human-overridden.
    """
    if actor_class not in VALID_ACTOR_CLASSES:
        raise ValueError(f"Invalid actor_class: {actor_class!r}")
    if card_trust not in VALID_CARD_TRUST_STATES:
        raise ValueError(f"Invalid card_trust: {card_trust!r}")
    if card_risk not in VALID_CARD_RISK_LEVELS:
        raise ValueError(f"Invalid card_risk: {card_risk!r}")
    if quota_state not in VALID_QUOTA_STATES:
        raise ValueError(f"Invalid quota_state: {quota_state!r}")

    if actor_class == "joiner_default" and not is_sandboxed:
        return "deny_sandbox_required"

    if actor_class != "solo" and card_trust != "local_author":
        if card_risk == "dangerous" and card_trust != "peer_full_approved":
            return "deny_dangerous_card"
        if card_trust == "peer_unapproved":
            if actor_class in ("joiner_default", "joiner_opted_out"):
                return "deny_consent_required"
            if not accept_remote_flag:
                return "deny_consent_required"

    if quota_state == "exceeded":
        return "deny_quota_exceeded"

    return "allow"


__all__ = [
    "DangerousCardError",
    "OFFICIAL_SOURCE_URL",
    "OFFICIAL_UPSTREAM_REPO",
    "SandboxRequiredError",
    "TamperedRepoError",
    "VALID_ACTOR_CLASSES",
    "VALID_CARD_RISK_LEVELS",
    "VALID_CARD_TRUST_STATES",
    "VALID_CLAIM_GATE_DECISIONS",
    "VALID_QUOTA_STATES",
    "build_invite_security_notice",
    "check_peer_card_safety",
    "detect_git_origin_url",
    "detect_sandbox_environment",
    "evaluate_zero_trust_claim_gate",
    "global_eos_home",
    "is_sandbox_required_for_actor",
    "load_local_trust_policy",
    "local_policy_path",
    "sanitize_remote_url",
    "trusted_manifest_default_path",
    "update_local_trust_policy",
    "verify_repo_security",
]
