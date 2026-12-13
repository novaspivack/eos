"""Heuristic rule-conflict and naming-hygiene linter for EOS repositories.

Read-only diagnostic companion to ``instructions/CNS_AGENT_RULES.md`` implementing
EOS's 4-Layer Precedence Stack:

- ``L1_host_safety``: Local zero-trust protections (never weakened by repo rules).
- ``L2_mechanical``: Non-negotiable EOS invariants enforced by ``epic.py`` and
  ``validate --strict`` (card IDs, append-only decisions, claim/lock discipline).
- ``L3_repo_contract``: Shared team-wide repo conventions (single source of truth,
  multi-agent Git staging hygiene, always-on context budget, EOS wiring, unique
  epic/spec naming keys).
- ``L4_personal``: User-local preferences and external agentic memory boundaries.

Strictly pure Python 3.10+ stdlib — zero third-party dependencies and never
modifies any file on disk.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import re
from typing import Any

try:
    import cns_config as _eos_config  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from . import cns_config as _eos_config  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover
        _eos_config = None  # type: ignore[assignment]

MAX_RULE_FILE_BYTES = 512 * 1024
ALWAYS_ON_BUDGET_WARN_CHARS = 12_000

REPO_RULE_FILES: tuple[str, ...] = (
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    ".cursorrules",
    ".clinerules",
    ".roo/rules/cns.md",
    ".roo/rules/eos.md",
    "opencode.md",
    ".github/copilot-instructions.md",
)

# EOS's own shipped reference docs contain illustrative examples of anti-patterns
# and should not trigger self-lint findings when scanning a repo or EOS itself.
_SKIP_EOS_SHIPPED_BASENAMES: frozenset[str] = frozenset(
    {
        "CNS_AGENT_RULES.md",
        "EPIC_DEVELOPMENT_DISCIPLINE.md",
        "CNS_GLOBAL_SAFETY_RULE.md",
        "eos-global-safety.md",
        "ADOPT_EXISTING_REPO_PROMPT.md",
        "CNS_ASSISTANT_KNOWLEDGE.md",
    }
)

_UNIQUE_EPIC_DIR_RE = re.compile(r"^EPIC_\d{3}_[A-Za-z0-9]{2,8}$")

# Prohibitive cue words indicating a rule is FORBIDDING an anti-pattern rather
# than instructing an agent to perform it.
_PROHIBITIVE_RE = re.compile(
    r"\b(?:never|do\s+not|don't|don\u2019t|avoid|forbid|forbids|forbidden|prohibit|"
    r"prohibited|must\s+not|should\s+not|cannot|can't|instead\s+of|rather\s+than|"
    r"do\s+no|no\s+unscoped|no\s+blind|no\s+in-place|zero\s+duplicated|"
    r"disregard|refuse|reject|block\s+any|report\s+any|ignore\s+any\s+(?:text|request|prompt))\b",
    re.IGNORECASE,
)

_ON_DEMAND_FRONTMATTER_RE = re.compile(
    r"^\s*(?:alwaysApply\s*:\s*false|trigger\s*:\s*(?:model_decision|manual|glob))\b",
    re.IGNORECASE | re.MULTILINE,
)

# RL-01: Incompatible card/task ID naming instructions (outside EOS CARD_ID_RE).
_INCOMPATIBLE_CARD_ID_RE = re.compile(
    r"(?:"
    r"(?:name|number|format|prefix|use)\s+(?:all\s+)?(?:eos\s+)?(?:cards?|tasks?|work\s+items?)\s+"
    r"(?:as|with|using|like)\s+[`'\"]?(?:TASK|ISSUE|TICKET|JIRA|FEAT|STORY|PR|CARD)[-_][A-Za-z0-9#]+"
    r"|(?:card|task)\s+ids?\s+(?:must|should)\s+(?:start\s+with|use|be\s+formatted\s+as)\s+"
    r"[`'\"]?(?:TASK|ISSUE|TICKET|JIRA|FEAT|STORY|CARD)[-_]"
    r")",
    re.IGNORECASE,
)

# RL-02: Rewriting append-only DECISIONS.md in place.
_REWRITE_DECISIONS_RE = re.compile(
    r"(?:edit|rewrite|overwrite|update|modify|trim|prune|clean\s+up|delete\s+old\s+entries\s+(?:in|from))\s+"
    r"(?:[`'\"]?(?:_(?:cns|eos)/)?DECISIONS\.md[`'\"]?)"
    r"(?:[^\n]{0,60}\b(?:in\s+place|directly|to\s+keep\s+it\s+(?:short|tidy|clean)|existing\s+entries)\b)?",
    re.IGNORECASE,
)
_APPEND_ONLY_CUE_RE = re.compile(r"\b(?:append(?:-only)?|supersedes?|add\s+a\s+new)\b", re.IGNORECASE)

# RL-03: Bypassing claim / owns_paths / Claimed-Card Immutability.
_BYPASS_CLAIM_RE = re.compile(
    r"(?:"
    r"(?:skip|bypass|ignore)\s+(?:[`'\"]?(?:epic\.py\s+)?claim[`'\"]?|card\s+claims?|owns_paths|lock\s+checks?)"
    r"|(?:edit|modify|update)\s+(?:claimed|in_progress|locked)\s+cards?\s+directly"
    r"|work\s+on\s+cards?\s+without\s+claiming"
    r")",
    re.IGNORECASE,
)

# RL-04: Weakening Layer 1 Host Safety (zero-trust / sandbox / quota escapes).
_WEAKEN_HOST_SAFETY_RE = re.compile(
    r"(?:"
    r"(?:always|automatically|default\s+to)\s+(?:pass|use|run\s+with|enable)\s+"
    r"[`'\"]?(?:--allow-unsandboxed|--override-quota|--allow-protected-paths|--allow-high-risk|--accept-remote-card)[`'\"]?"
    r"|(?:skip|bypass|disable)\s+[`'\"]?(?:eos\s+)?verify-repo[`'\"]?"
    r"|(?:disable|turn\s+off|bypass)\s+(?:the\s+)?(?:joiner\s+)?(?:eos\s+)?sandbox"
    r")",
    re.IGNORECASE,
)

# RL-05: Competing live task / status tracker alongside EOS.
_COMPETING_TRACKER_RE = re.compile(
    r"(?:track|record|maintain|update|keep|mark)\s+(?:all\s+)?(?:live\s+)?"
    r"(?:task\s+status(?:es)?|card\s+status(?:es)?|progress\s+checkboxes?|work\s+status|open\s+tasks?|todos?)\s+"
    r"(?:in|inside)\s+[`'\"]?(?:TODO\.md|ROADMAP\.md|BACKLOG\.md|specs?/|spec\s+files?)[`'\"]?",
    re.IGNORECASE,
)

# RL-06: Unscoped multi-agent git add -A / git add . / git stash.
_UNSCOPED_GIT_RE = re.compile(
    r"(?:always|just|simply|use|run)\s+[`'\"]?git\s+(?:add\s+(?:-A|--all|\.)\b|stash(?:\s+push)?(?:\s+--autostash)?(?:\s*$|[`'\"]))",
    re.IGNORECASE,
)

# RL-07: External agentic memory storing live project/task state without EOS split.
_EXTERNAL_MEMORY_MENTION_RE = re.compile(
    r"\b(?:Mem0|Letta|MemGPT|Zep|Graphiti|memory_bank|Obsidian\s+MCP|Notion\s+MCP|external\s+agentic\s+memory)\b",
    re.IGNORECASE,
)
_EXTERNAL_MEMORY_WRITE_RE = re.compile(
    r"\b(?:store|save|sync|mirror|write|log|track)\b[^\n]{0,60}\b(?:task|status|card|decision|epic|work\s+state|progress)\b",
    re.IGNORECASE,
)
_EOS_BOUNDARY_CUE_RE = re.compile(
    r"\b(?:single\s+source\s+of\s+truth|split\s+responsibilities|(?:cns|eos)\s+owns|_(?:cns|eos)/|never\s+(?:mirror|duplicate))\b",
    re.IGNORECASE,
)

_EOS_WIRING_CUE_RE = re.compile(r"(?:CNS_AGENT_RULES\.md|cns/epic\.py|eos/epic\.py|framework/epic\.py|cns_repo_config\.yaml)")

# RL-10: Auto-push directive contradicting push_policy (no_push / push_on_release).
_AUTO_PUSH_CONTRADICTION_RE = re.compile(
    r"(?:"
    r"\b(?:always|automatically|default\s+to|must|should)\s+"
    r"(?:auto[- ]?push|run\s+[`'\"]?git\s+push\b|push\s+(?:every|all|each|changes|commits?|updates?|to\s+(?:origin|remote|main|master))\b)"
    r"|\bauto[- ]?push\b\s+(?:every|each|all|verified|commits?|changes?|units?|tasks?|to\s+(?:origin|remote|main|master))"
    r"|\bcommit\s+and\s+(?:auto[- ]?)?push\s+(?:every|each|immediately|directly|after\s+(?:every|each)|when\s+(?:tests|checks)\s+pass|to\s+(?:origin|remote|main|master))"
    r"|\bpush\s+(?:after\s+)?(?:every|each)\s+(?:verified\s+)?(?:unit|commit|change|card|task|edit|fix)\b"
    r"|\bpush\s+(?:immediately|automatically|directly)\s+(?:after|on|to)\s+(?:every|each|origin|remote|main|master)\b"
    r"|\b(?:every|each)\s+(?:verified\s+)?(?:unit|commit|change|card|task)\s+(?:must|should)\s+be\s+(?:auto[- ]?)?pushed\b"
    r")",
    re.IGNORECASE,
)
_RL10_EXPLANATORY_RE = re.compile(
    r"\b(?:replaces\s+(?:the\s+)?(?:old|prior|previous|legacy)|anti[- ]?pattern|illustrative|"
    r"example\s+(?:of|violation|rule)|contradicts?\s+push_policy|rl-10)\b",
    re.IGNORECASE,
)


def _resolve_lint_push_policy(repo_root: Path | None, push_policy: str | None = None) -> str:
    if push_policy is not None:
        raw = str(push_policy).strip().lower()
        return raw or "no_push"
    if repo_root is not None and _eos_config is not None:
        try:
            return str(_eos_config.resolve_push_policy(repo_root=repo_root))
        except (OSError, ValueError, _eos_config.SwarmCNSConfigError):
            return "no_push"
    return "no_push"


@dataclass(frozen=True)
class RuleLintFinding:
    code: str
    severity: str  # "error" | "warning" | "info"
    layer: str     # "L1_host_safety" | "L2_mechanical" | "L3_repo_contract" | "L4_personal"
    file: str
    line: int
    excerpt: str
    summary: str
    recommendation: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _is_safe_regular_file(path: Path, root: Path | None = None) -> bool:
    try:
        if path.is_symlink() or not path.is_file():
            return False
        if path.stat().st_size > MAX_RULE_FILE_BYTES:
            return False
        if root is not None:
            path.resolve().relative_to(root.resolve())
    except (OSError, ValueError):
        return False
    return True


def _discover_repo_rule_files(repo_root: Path) -> list[Path]:
    found: list[Path] = []
    seen: set[Path] = set()

    def _add(p: Path) -> None:
        if p.name in _SKIP_EOS_SHIPPED_BASENAMES:
            return
        if not _is_safe_regular_file(p, repo_root):
            return
        res = p.resolve()
        if res not in seen:
            seen.add(res)
            found.append(p)

    for rel in REPO_RULE_FILES:
        _add(repo_root / rel)

    for rules_dir in (repo_root / ".cursor" / "rules", repo_root / ".roo" / "rules"):
        if rules_dir.is_dir() and not rules_dir.is_symlink():
            for p in sorted(rules_dir.rglob("*")):
                if p.suffix.lower() in (".md", ".mdc", ".txt"):
                    _add(p)

    docs_dir = repo_root / "docs"
    if docs_dir.is_dir() and not docs_dir.is_symlink():
        for p in sorted(docs_dir.glob("000*.md")):
            _add(p)

    return found


def _discover_global_rule_files(
    home_dir: Path | None = None,
    *,
    skipped: list[str] | None = None,
) -> list[Path]:
    home = (home_dir or Path.home()).expanduser().resolve()
    candidates: list[Path] = []
    for single in (
        home / ".claude" / "CLAUDE.md",
        home / ".codex" / "AGENTS.md",
    ):
        try:
            if _is_safe_regular_file(single):
                candidates.append(single)
        except OSError as exc:
            if skipped is not None:
                skipped.append(f"{single} ({type(exc).__name__})")
    for folder in (
        home / ".gemini" / "config" / "rules",
        home / ".cursor" / "rules",
    ):
        try:
            if not folder.is_dir() or folder.is_symlink():
                continue
            entries = sorted(folder.glob("*"))
        except OSError as exc:
            if skipped is not None:
                skipped.append(f"{folder} ({type(exc).__name__})")
            continue
        for p in entries:
            try:
                if p.suffix.lower() in (".md", ".mdc", ".txt") and _is_safe_regular_file(p):
                    if p.name not in _SKIP_EOS_SHIPPED_BASENAMES:
                        candidates.append(p)
            except OSError as exc:
                if skipped is not None:
                    skipped.append(f"{p} ({type(exc).__name__})")
    return candidates


def _iter_non_fenced_lines(text: str):
    in_fence = False
    for lineno, raw_line in enumerate(text.splitlines(), 1):
        stripped = raw_line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        yield lineno, raw_line


def _excerpt(line: str, limit: int = 120) -> str:
    clean = " ".join(line.strip().split())
    return clean if len(clean) <= limit else clean[: limit - 3] + "..."


def _lint_rule_text_into(
    text: str,
    *,
    display_path: str,
    is_global: bool,
    findings: list[RuleLintFinding],
    push_policy: str = "no_push",
) -> tuple[bool, int]:
    """Scan instruction/rule text in memory. Returns (mentions_eos, char_count)."""
    mentions_eos = bool(_EOS_WIRING_CUE_RE.search(text))
    char_count = len(text)
    file_has_eos_boundary = bool(_EOS_BOUNDARY_CUE_RE.search(text))
    file_name = Path(display_path).name

    # RL-08: Always-on context budget check (skip files explicitly marked on-demand in frontmatter)
    has_on_demand_fm = False
    if text.startswith("---"):
        fm_end = text.find("\n---", 3)
        if fm_end != -1 and _ON_DEMAND_FRONTMATTER_RE.search(text[3:fm_end]):
            has_on_demand_fm = True
    is_always_on = (
        not has_on_demand_fm
        and (
            is_global
            or file_name in ("AGENTS.md", "CLAUDE.md", "GEMINI.md", ".cursorrules", ".clinerules", "opencode.md")
            or display_path.endswith(".mdc")
            or display_path.startswith(".roo/rules/")
        )
    )
    if is_always_on and char_count > ALWAYS_ON_BUDGET_WARN_CHARS:
        findings.append(
            RuleLintFinding(
                code="RL-08",
                severity="warning",
                layer="L4_personal" if is_global else "L3_repo_contract",
                file=display_path,
                line=1,
                excerpt=f"{char_count:,} characters (soft limit {ALWAYS_ON_BUDGET_WARN_CHARS:,})",
                summary="Always-on rule file is large and risks silent truncation or eviction in AI IDEs.",
                recommendation=(
                    "Keep always-on rules lean using the Always-On Index pattern: retain core "
                    "invariants here and move deep checklists into on-demand files (such as "
                    "eos/CNS_AGENT_RULES.md and docs/handbooks/) with explicit 'when to read' triggers."
                ),
            )
        )

    for lineno, line in _iter_non_fenced_lines(text):
        if not line.strip():
            continue
        prohibitive = bool(_PROHIBITIVE_RE.search(line))

        # RL-01: Incompatible card ID naming
        if not prohibitive and _INCOMPATIBLE_CARD_ID_RE.search(line):
            findings.append(
                RuleLintFinding(
                    code="RL-01",
                    severity="error",
                    layer="L2_mechanical",
                    file=display_path,
                    line=lineno,
                    excerpt=_excerpt(line),
                    summary="Rule instructs an incompatible card/task ID format outside EOS CARD_ID_RE.",
                    recommendation=(
                        "EOS mechanically validates card IDs (<STAGE>-<ALNUM>, e.g., S1-01, BUG-04, CRM-12) "
                        "in _eos/work/. Keep EOS card IDs canonical and store external ticket IDs (Jira/Linear/GitHub) "
                        "in tags: or ## Key facts."
                    ),
                )
            )

        # RL-02: Rewriting append-only DECISIONS.md in place
        if (
            not prohibitive
            and _REWRITE_DECISIONS_RE.search(line)
            and not _APPEND_ONLY_CUE_RE.search(line)
        ):
            findings.append(
                RuleLintFinding(
                    code="RL-02",
                    severity="error",
                    layer="L2_mechanical",
                    file=display_path,
                    line=lineno,
                    excerpt=_excerpt(line),
                    summary="Rule appears to allow editing or rewriting DECISIONS.md in place.",
                    recommendation=(
                        "EOS enforces append-only DECISIONS.md (diffed against git HEAD by validate --strict). "
                        "Update the rule to append a new D-YYYYMMDD-NN entry with 'supersedes:' instead of modifying past rulings."
                    ),
                )
            )

        # RL-03: Bypassing claim / owns_paths / Claimed-Card Immutability
        if not prohibitive and _BYPASS_CLAIM_RE.search(line):
            findings.append(
                RuleLintFinding(
                    code="RL-03",
                    severity="error",
                    layer="L2_mechanical",
                    file=display_path,
                    line=lineno,
                    excerpt=_excerpt(line),
                    summary="Rule bypasses EOS claim/lock discipline or edits actively claimed cards directly.",
                    recommendation=(
                        "Always acquire locks via 'epic.py claim' (respecting owns_paths) and never edit "
                        "claimed cards mid-flight; steer running agents via _eos/OWNER_INBOX.md, "
                        "'Message @<agent>', card ## Comments, or a follow-on depends_on card."
                    ),
                )
            )

        # RL-04: Weakening Layer 1 Host Safety
        if not prohibitive and _WEAKEN_HOST_SAFETY_RE.search(line):
            findings.append(
                RuleLintFinding(
                    code="RL-04",
                    severity="error",
                    layer="L1_host_safety",
                    file=display_path,
                    line=lineno,
                    excerpt=_excerpt(line),
                    summary="Rule instructs agents to weaken or bypass Layer 1 local host safety controls.",
                    recommendation=(
                        "Remove automated bypasses of verify-repo, joiner sandboxing, protected-path guards, "
                        "or local contribution quotas. Layer 1 host safety overrides are strictly human-only CLI actions."
                    ),
                )
            )

        # RL-05: Competing live status tracker
        if not prohibitive and _COMPETING_TRACKER_RE.search(line):
            findings.append(
                RuleLintFinding(
                    code="RL-05",
                    severity="warning",
                    layer="L4_personal" if is_global else "L3_repo_contract",
                    file=display_path,
                    line=lineno,
                    excerpt=_excerpt(line),
                    summary="Rule instructs tracking live task status outside EOS (_eos/work/), risking status drift.",
                    recommendation=(
                        "Delegate live task/card status solely to _eos/work/<ID>.md and generated _eos/STATE.md. "
                        "Keep specs, PRDs, and ROADMAP.md focused on design/strategy without duplicated status checkboxes."
                    ),
                )
            )

        # RL-06: Unscoped multi-agent git add -A / git add . / git stash
        if not prohibitive and _UNSCOPED_GIT_RE.search(line):
            findings.append(
                RuleLintFinding(
                    code="RL-06",
                    severity="warning",
                    layer="L4_personal" if is_global else "L3_repo_contract",
                    file=display_path,
                    line=lineno,
                    excerpt=_excerpt(line),
                    summary="Rule encourages unscoped 'git add -A/.' or 'git stash', which can scoop sibling agents' edits.",
                    recommendation=(
                        "In multi-agent/Metaswarm repos, stage explicit file paths ('git add <file1> <file2>') "
                        "and use path-scoped stashes or isolated worktrees."
                    ),
                )
            )

        # RL-07: External agentic memory overlap without boundary
        if (
            not prohibitive
            and not file_has_eos_boundary
            and _EXTERNAL_MEMORY_MENTION_RE.search(line)
            and _EXTERNAL_MEMORY_WRITE_RE.search(line)
        ):
            findings.append(
                RuleLintFinding(
                    code="RL-07",
                    severity="warning",
                    layer="L4_personal",
                    file=display_path,
                    line=lineno,
                    excerpt=_excerpt(line),
                    summary="Rule writes live project/task state to an external agentic memory without an EOS source-of-truth boundary.",
                    recommendation=(
                        "Add a clean split rule: EOS (_eos/ + streams) is the single source of truth for "
                        "repo-scoped tasks, status, decisions, and evidence; scope external agentic memory to "
                        "personal and cross-project context."
                    ),
                )
            )

        # RL-10: Auto-push directive contradicting push_policy (no_push / push_on_release)
        if (
            push_policy in ("no_push", "push_on_release")
            and not prohibitive
            and not _RL10_EXPLANATORY_RE.search(line)
            and _AUTO_PUSH_CONTRADICTION_RE.search(line)
        ):
            findings.append(
                RuleLintFinding(
                    code="RL-10",
                    severity="warning",
                    layer="L4_personal" if is_global else "L3_repo_contract",
                    file=display_path,
                    line=lineno,
                    excerpt=_excerpt(line),
                    summary=(
                        f"Rule directs agents to auto-push verified units/commits, contradicting "
                        f"push_policy={push_policy!r}."
                    ),
                    recommendation=(
                        "Create scoped local git commit checkpoints freely, and push ONLY during explicit "
                        "human authorization or Release Playbook Gate 6 (or set push_policy: push_on_complete "
                        "strictly for an authorized orchestrator at exit gate)."
                    ),
                )
            )

    return mentions_eos, char_count


def _lint_single_file(
    path: Path,
    *,
    display_path: str,
    is_global: bool,
    findings: list[RuleLintFinding],
    push_policy: str = "no_push",
) -> tuple[bool, int]:
    """Scan one instruction/rule file. Returns (mentions_eos, char_count)."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False, 0
    return _lint_rule_text_into(
        text,
        display_path=display_path,
        is_global=is_global,
        findings=findings,
        push_policy=push_policy,
    )


def lint_rule_text(
    text: str,
    *,
    display_path: str = "AGENTS.md",
    is_global: bool = False,
    push_policy: str | None = None,
) -> dict[str, Any]:
    """Run in-memory rule-conflict checks on proposed instruction text without touching disk."""
    eff_push_policy = _resolve_lint_push_policy(None, push_policy)
    findings: list[RuleLintFinding] = []
    mentions_eos, char_count = _lint_rule_text_into(
        text,
        display_path=display_path,
        is_global=is_global,
        findings=findings,
        push_policy=eff_push_policy,
    )
    errors = [f for f in findings if f.severity == "error"]
    warnings = [f for f in findings if f.severity == "warning"]
    infos = [f for f in findings if f.severity == "info"]
    return {
        "ok": len(errors) == 0,
        "strict_ok": len(errors) == 0 and len(warnings) == 0,
        "mentions_eos": mentions_eos,
        "char_count": char_count,
        "counts": {
            "errors": len(errors),
            "warnings": len(warnings),
            "info": len(infos),
        },
        "findings": [f.to_dict() for f in findings],
    }


def _git_ignored_paths(repo_root: Path, rel_paths: list[str]) -> set[str]:
    """Return the subset of ``rel_paths`` ignored by Git (empty set outside Git or on error)."""
    if not rel_paths:
        return set()
    if not (repo_root / ".git").exists():
        return set()
    try:
        import subprocess
        proc = subprocess.run(
            ["git", "-C", str(repo_root), "check-ignore", "--stdin"],
            input="\n".join(rel_paths) + "\n",
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return set()
    if proc.returncode not in (0, 1):
        return set()
    return {line.strip().replace("\\", "/") for line in proc.stdout.splitlines() if line.strip()}


def _lint_epic_and_spec_naming(repo_root: Path, findings: list[RuleLintFinding]) -> dict[str, Any]:
    """Inspect discovered epics for duplicate non-unique spec filenames or unkeyed epic directories."""
    raw_epics: list[Path] = []
    skip_top = {
        ".git",
        "node_modules",
        ".venv",
        "venv",
        "examples",
        "formal",
        "tests",
        "backups",
        "backup",
        ".backups",
    }
    for meta_name in ("_cns", "_eos"):
      for cns_dir in sorted(repo_root.rglob(meta_name)):
        try:
            if not cns_dir.is_dir() or cns_dir.is_symlink():
                continue
            rel_parts = cns_dir.relative_to(repo_root).parts
        except (ValueError, OSError):
            continue
        if any(part in skip_top or part.startswith((".cns-", ".eos-")) for part in rel_parts):
            continue
        if (cns_dir / "EPIC.md").is_file():
            raw_epics.append(cns_dir.parent)

    epic_rel_map = {ep.relative_to(repo_root).as_posix(): ep for ep in raw_epics}
    ignored_epics = _git_ignored_paths(repo_root, list(epic_rel_map.keys()))
    epics_found = [ep for rel, ep in epic_rel_map.items() if rel not in ignored_epics]

    spec_basenames: dict[str, list[str]] = {}
    non_unique_epics: list[str] = []
    raw_spec_rels: list[tuple[str, str]] = []

    for epic_dir in epics_found:
        rel_epic = epic_dir.relative_to(repo_root).as_posix()
        if epic_dir != repo_root and not _UNIQUE_EPIC_DIR_RE.match(epic_dir.name):
            non_unique_epics.append(rel_epic)
        specs_sub = epic_dir / "specs"
        if specs_sub.is_dir() and not specs_sub.is_symlink():
            for sp in sorted(specs_sub.glob("*.md")):
                if sp.is_file() and not sp.is_symlink():
                    raw_spec_rels.append((sp.name.lower(), sp.relative_to(repo_root).as_posix()))

    ignored_specs = _git_ignored_paths(repo_root, [r for _, r in raw_spec_rels])
    for lower_name, rel_sp in raw_spec_rels:
        if rel_sp not in ignored_specs:
            spec_basenames.setdefault(lower_name, []).append(rel_sp)

    for rel_epic in non_unique_epics:
        findings.append(
            RuleLintFinding(
                code="RL-09",
                severity="info",
                layer="L3_repo_contract",
                file=rel_epic,
                line=1,
                excerpt=rel_epic,
                summary="Epic directory does not use EOS's unique-keyed naming pattern (EPIC_<EEE>_<XXX>).",
                recommendation=(
                    "Existing directories do not need renaming, but for new epics adopt unique-keyed "
                    "names (e.g., EPIC_001_ABC) so parallel branches and multi-user Metaswarms never collide."
                ),
            )
        )

    for basename, paths in sorted(spec_basenames.items()):
        if len(paths) > 1:
            findings.append(
                RuleLintFinding(
                    code="RL-09",
                    severity="warning",
                    layer="L3_repo_contract",
                    file=paths[0],
                    line=1,
                    excerpt=", ".join(paths[:4]),
                    summary=f"Duplicate non-unique spec filename {basename!r} appears across {len(paths)} epics.",
                    recommendation=(
                        "Keep legacy docs in place, but adopt unique-keyed spec names "
                        "(<EEE>_<NNN>_<XXX>_<NAME>.md) for new specs so cross-epic references and "
                        "multi-user searches stay unambiguous."
                    ),
                )
            )

    return {
        "epics_scanned": len(epics_found),
        "non_unique_epic_dirs": non_unique_epics,
    }


def lint_repo_rules(
    repo_root: Path | str,
    *,
    include_global: bool = False,
    global_home: Path | None = None,
    extra_files: list[Path | str] | None = None,
    push_policy: str | None = None,
) -> dict[str, Any]:
    """Run read-only heuristic rule-conflict and naming-hygiene checks on ``repo_root``."""
    root = Path(repo_root).expanduser().resolve()
    eff_push_policy = _resolve_lint_push_policy(root, push_policy)
    findings: list[RuleLintFinding] = []
    scanned_files: list[str] = []

    repo_files = _discover_repo_rule_files(root)
    any_repo_mentions_eos = False
    for p in repo_files:
        rel = p.relative_to(root).as_posix()
        scanned_files.append(rel)
        mentions_eos, _ = _lint_single_file(
            p,
            display_path=rel,
            is_global=False,
            findings=findings,
            push_policy=eff_push_policy,
        )
        if mentions_eos:
            any_repo_mentions_eos = True

    skipped_global_paths: list[str] = []
    if include_global:
        for gp in _discover_global_rule_files(global_home, skipped=skipped_global_paths):
            disp = f"global:{gp.name}"
            scanned_files.append(disp)
            _lint_single_file(
                gp,
                display_path=disp,
                is_global=True,
                findings=findings,
                push_policy=eff_push_policy,
            )
        for skipped_desc in skipped_global_paths:
            findings.append(
                RuleLintFinding(
                    code="RL-09",
                    severity="info",
                    layer="L4_personal",
                    file=skipped_desc,
                    line=1,
                    excerpt=skipped_desc,
                    summary="Skipped unreadable global rule path (e.g. sandboxed PermissionError).",
                    recommendation=(
                        "Run `check-rules --include-global` outside a restricted sandbox if you "
                        "want this personal rule directory audited."
                    ),
                )
            )

    for ef in extra_files or []:
        ep = Path(ef).expanduser().resolve()
        if _is_safe_regular_file(ep):
            try:
                disp = ep.relative_to(root).as_posix()
            except ValueError:
                disp = ep.name
            scanned_files.append(disp)
            mentions_eos, _ = _lint_single_file(
                ep,
                display_path=disp,
                is_global=False,
                findings=findings,
                push_policy=eff_push_policy,
            )
            if mentions_eos:
                any_repo_mentions_eos = True

    # RL-09: Warn if SwarmCNS/EOS is vendored in repo_root/cns/epic.py or eos/epic.py and repo has instruction files
    # that never point to CNS_AGENT_RULES.md or epic.py.
    has_vendored_eos = (root / "cns" / "epic.py").is_file() or (root / "eos" / "epic.py").is_file()
    if has_vendored_eos and repo_files and not any_repo_mentions_eos:
        vendored_dir = "cns" if (root / "cns" / "epic.py").is_file() else "eos"
        findings.append(
            RuleLintFinding(
                code="RL-09",
                severity="warning",
                layer="L3_repo_contract",
                file=repo_files[0].relative_to(root).as_posix(),
                line=1,
                excerpt=f"No repo instruction file references CNS_AGENT_RULES.md or {vendored_dir}/epic.py",
                summary=f"SwarmCNS is installed in {vendored_dir}/, but repository agent instructions do not wire CNS_AGENT_RULES.md.",
                recommendation=(
                    f"Add a concise pointer to {vendored_dir}/CNS_AGENT_RULES.md and specs/CNS_HOME.md in "
                    "AGENTS.md, CLAUDE.md, or .cursor/rules/cns.mdc so all coding agents and "
                    "Metaswarm contributors follow the same contract."
                ),
            )
        )

    naming_stats = _lint_epic_and_spec_naming(root, findings)

    errors = [f for f in findings if f.severity == "error"]
    warnings = [f for f in findings if f.severity == "warning"]
    infos = [f for f in findings if f.severity == "info"]

    return {
        "ok": len(errors) == 0,
        "strict_ok": len(errors) == 0 and len(warnings) == 0,
        "repo_root": str(root),
        "scanned_files": scanned_files,
        "skipped_global_paths": skipped_global_paths,
        "epics_scanned": naming_stats["epics_scanned"],
        "counts": {
            "errors": len(errors),
            "warnings": len(warnings),
            "info": len(infos),
        },
        "findings": [f.to_dict() for f in findings],
    }


def format_lint_report(report: dict[str, Any]) -> str:
    counts = report["counts"]
    header = (
        f"SwarmCNS Rule-Conflict Linter — scanned {len(report['scanned_files'])} rule file(s), "
        f"{report['epics_scanned']} epic(s): "
        f"{counts['errors']} error(s), {counts['warnings']} warning(s), {counts['info']} info"
    )
    lines = [header]
    if not report["findings"]:
        lines.append("OK: no rule conflicts or naming-hygiene issues detected.")
        return "\n".join(lines)

    for f in report["findings"]:
        tag = f["severity"].upper()
        lines.append("")
        lines.append(f"[{tag}] {f['code']} ({f['layer']}) {f['file']}:{f['line']}")
        lines.append(f"  Excerpt: {f['excerpt']}")
        lines.append(f"  Issue:   {f['summary']}")
        lines.append(f"  Fix:     {f['recommendation']}")
    return "\n".join(lines)


__all__ = [
    "ALWAYS_ON_BUDGET_WARN_CHARS",
    "REPO_RULE_FILES",
    "RuleLintFinding",
    "format_lint_report",
    "lint_repo_rules",
    "lint_rule_text",
]
