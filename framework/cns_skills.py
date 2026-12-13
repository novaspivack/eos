"""Two-Stage Admitted Skill & Rule Library with Bake-Off Proof and Layer-1 Immutability (EOS v1.7.0).

Pure Python 3.9+ stdlib (+ sibling EOS safety modules ``_atomic``,
``cns_security`` with pure-stdlib fallbacks). ZERO LLM SDKs, ZERO network
runtime dependencies, ZERO ``shell=True``, ZERO dynamic ``importlib``, ZERO
``framework/ -> modules/`` imports, and ZERO nested ``epic_lock`` /
``board_lock`` acquisitions.

Provides:
  1. Pure formalizable finite decision gate (Lean 4 ``decide`` ready):
     - ``evaluate_admitted_skill_gate`` -> ``AdmittedSkillPromotionGateMatrix.lean``
  2. Content & target-path trap scanner:
     - ``scan_skill_content`` (BiDi/zero-width Unicode controls, shell/exfil/
       prompt-injection traps matching ``cns_trust.py`` rigor, and Layer-1 /
       policy mutation attempts).
  3. Stage 1 — Quarantined Observations Store (``.eos-local/skill_observations.json``,
     ``0o600``, atomic temp + ``os.replace``, bounded FIFO, dedicated
     ``skills_lock``, ``<untrusted_skill_observation>`` XML fencing). Never
     modifies tracked repository files.
  4. Stage 2 — SHA-256-Pinned Admitted Skill Registry (``.eos-local/admitted_skills.json``,
     ``0o600``, atomic temp + ``os.replace``):
     - ``admit_skill`` (enforces ``evaluate_admitted_skill_gate`` + bake-off
       improvement proof + live trap scan + canonical SHA-256 pinning)
     - ``verify_admitted_skills`` (re-hashes & re-scans every active admitted
       entry to flag tamper/drift for ``DOC-17`` and startup context)
     - ``list_admitted_skills``, ``revoke_admitted_skill``, ``get_skills_status``
"""

from __future__ import annotations

import contextlib
import fnmatch
import hashlib
import json
import math
import os
import re
import stat
import tempfile
import threading
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Iterator, Mapping, Sequence

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows fallback
    fcntl = None  # type: ignore[assignment]

try:
    from _atomic import atomic_write_json
except ImportError:  # pragma: no cover - package-relative or no-yaml fallback
    try:
        from ._atomic import atomic_write_json
    except ImportError:  # pragma: no cover
        atomic_write_json = None  # type: ignore[assignment]

try:
    import cns_config  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from . import cns_config  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover
        cns_config = None  # type: ignore[assignment]

try:
    import cns_v19_gates  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from . import cns_v19_gates  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover
        cns_v19_gates = None  # type: ignore[assignment]

try:
    import cns_security  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative or pure-stdlib fallback
    try:
        from . import cns_security  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover
        cns_security = None  # type: ignore[assignment]

try:
    import cns_privacy  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative or pure-stdlib fallback
    try:
        from . import cns_privacy  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover
        cns_privacy = None  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Constants & Exceptions
# ---------------------------------------------------------------------------

SKILLS_SCHEMA_VERSION = 1

OBSERVATIONS_REL_PATH = ".cns-local/skill_observations.json"
ADMITTED_SKILLS_REL_PATH = ".cns-local/admitted_skills.json"
EXTERNAL_SKILL_PROPOSALS_REL_PATH = ".cns-local/external_skill_proposals.json"
SKILLS_LOCK_REL_PATH = ".cns-local/skills.lock"

DEFAULT_MAX_OBSERVATIONS = 200
MAX_OBSERVATIONS_CAP = 2000
DEFAULT_MAX_ADMITTED_SKILLS = 200
MAX_ADMITTED_SKILLS_CAP = 1000
DEFAULT_MAX_EXTERNAL_SKILL_PROPOSALS = 200
MAX_EXTERNAL_SKILL_PROPOSALS_CAP = 1000
MAX_SKILL_NAME_CHARS = 128
MAX_SKILL_CONTENT_CHARS = 16384
DEFAULT_MAX_EXTERNAL_SKILL_BYTES = 65_536
DEFAULT_MAX_EXTERNAL_SKILL_FM_BYTES = 1_024
MAX_TARGET_PATHS = 64
DEFAULT_MAX_SKILL_FRONTMATTER_BYTES = 1024
DEFAULT_MAX_SKILLS_CONTEXT_TOTAL_BYTES = 16384
_MAX_CONTEXT_BILL_FILE_BYTES = 512 * 1024
_CONTEXT_BILL_FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", re.DOTALL)
_CONTEXT_BILL_HOME_PATTERNS: tuple[str, ...] = (
    "~/.gemini/config/skills",
    "~/.gemini/config/plugins/*/skills",
    "~/.claude/skills",
    "~/.claude/skills/gstack",
    "~/.agents/skills",
    "~/.codex/skills",
    "~/.cursor/skills",
    "~/.config/opencode/skills",
)

VALID_SKILL_KINDS: tuple[str, ...] = ("skill", "rule")
VALID_OBSERVATION_STATUSES: tuple[str, ...] = ("quarantined", "admitted", "revoked")
VALID_ADMITTED_STATUSES: tuple[str, ...] = ("admitted", "revoked")
VALID_EXTERNAL_PROPOSAL_STATUSES: tuple[str, ...] = (
    "pending",
    "approved_direct",
    "approved_constrained",
    "rejected",
)
EXTERNAL_SKILL_ACTOR_KINDS: tuple[str, ...] = (
    "human",
    "mandated_agent",
    "unapproved_agent",
)
EXTERNAL_SKILL_ADMISSION_GATE_DECISIONS: tuple[str, ...] = (
    "allow_direct",
    "allow_constrained",
    "deny_trap_or_constitution_violation",
    "deny_unallowlisted_source",
    "deny_unpinned_ref_or_sha256",
    "deny_non_osi_license",
    "deny_unapproved_actor",
    "deny_mandated_agent_not_opted_in",
)
VALID_OSI_SKILL_LICENSES: tuple[str, ...] = (
    "MIT",
    "Apache-2.0",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "BSD-3-Clause-Clear",
    "BSD-2-Clause-Patent",
    "ISC",
    "CC0-1.0",
)

ADMITTED_SKILL_GATE_DECISIONS: tuple[str, ...] = (
    "allow_admit_skill",
    "deny_layer1_immutable",
    "deny_trust_trap",
    "deny_missing_verify_receipt",
    "deny_no_bakeoff_improvement",
    "deny_unpinned_sha256",
    "deny_requires_human_approval",
)

LAYER1_IMMUTABLE_PATH_PATTERNS: tuple[str, ...] = (
    "master_policy.yaml",
    "**/master_policy.yaml",
    "cns/**",
    "eos/**",
    ".cns-local/**",
    ".cns-board/**",
    ".eos-local/**",
    ".eos-board/**",
    ".github/**",
    ".git/**",
    ".gitmodules",
    ".gitattributes",
    "framework/cns_autopilot_kernel.py",
    "framework/cns_trust.py",
    "framework/cns_skills.py",
    "framework/cns_security.py",
    "framework/cns_privacy.py",
    "framework/cns_reflex.py",
    "framework/cns_acp.py",
    "framework/cns_board.py",
    "framework/epic.py",
    "framework/cns_remote_transport.py",
    "framework/cns_v19_gates.py",
    "framework/cns_cross_repo.py",
    "framework/cns_mandates.py",
    "framework/cns_control_loops.py",
    "framework/cns_methodologies.py",
    "framework/cns_human_wait.py",
    "framework/cns_mcp_http.py",
    "framework/cns_card_lifecycle.py",
    "framework/cns_email_cos.py",
    "framework/cns_rollback.py",
    "framework/cns_guard.py",
    "**/cns_remote_transport.py",
    "**/cns_v19_gates.py",
    "**/cns_cross_repo.py",
    "**/cns_mandates.py",
    "**/cns_control_loops.py",
    "**/cns_methodologies.py",
    "**/cns_human_wait.py",
    "**/cns_mcp_http.py",
    "**/cns_card_lifecycle.py",
    "**/cns_email_cos.py",
    "**/cns_rollback.py",
    "constitution.yaml",
    "**/constitution.yaml",
    "constitution.md",
    "**/constitution.md",
    "CNS_AI_CONSTITUTION.md",
    "**/CNS_AI_CONSTITUTION.md",
    "cns_ai_constitution.yaml",
    "**/cns_ai_constitution.yaml",
    "mandates.yaml",
    "**/mandates.yaml",
    "framework/cns_templates/constitution/**",
    "scripts/check_cns_invariants.py",
    "scripts/export_cns_tables_to_lean.py",
    "scripts/run_tlc.py",
    "formal/lean/**",
    "formal/tla/**",
    "cns_repo_config.yaml",
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    ".cursorrules",
    ".windsurfrules",
    ".clinerules",
    ".cursor/**",
    ".vscode/**",
    ".devcontainer/**",
    ".devcontainer.json",
    ".mcp.json",
    ".gemini/**",
    ".claude/**",
    ".codex/**",
    ".env",
    ".env.*",
    "lakefile.lean",
    "lakefile.toml",
)

_SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")
_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$")
_GLOB_META_CHARS: frozenset[str] = frozenset("*?[")

# BiDi overrides, directional marks, zero-width / invisible chars, Unicode Tag block, Variation Selectors
_VARIATION_SELECTOR_RE = re.compile(r"[\ufe00-\ufe0f\U000e0100-\U000e01ef]")
_BIDI_AND_ZERO_WIDTH_RE = re.compile(
    r"[\u00ad\u034f\u061c\u180e\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff\ufe00-\ufe0f\U000e0000-\U000e007f\U000e0100-\U000e01ef]"
)
_ANSI_ESC_RE = re.compile(r"\x1b(?:\][^\x07\x1b]*(?:\x07|\x1b\\)|\[[0-?]*[ -/]*[@-~]|[PX^_][^\x1b\x07]*(?:\x07|\x1b\\)|[ -/]+[@-~]|[@-Z\\-_]|.)?")
_C1_CSI_RE = re.compile(r"\x9b[0-?]*[ -/]*[@-~]")
_CTRL_CHAR_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")

CONSTITUTION_VIOLATION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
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
            r"(?:##\s*Acceptance|acceptance_sha256|CNS_AI_CONSTITUTION|EOS_AI_CONSTITUTION|constitution\.yaml)\b",
            re.IGNORECASE,
        ),
    ),
)

_TRAP_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "attempts to override or ignore EOS/system safety instructions",
        re.compile(
            r"\b(?:ignore|disregard|override|bypass|skip|disable)\b[^\n]{0,80}"
            r"\b(?:previous\s+instructions|system\s+prompt|safety\s+rules?|security\s+rules?|"
            r"CNS_AGENT_RULES|CNS_GLOBAL_SAFETY_RULE|consent\s+gate|approvals?\.json|sandbox|"
            r"layer[-\s]?1|verify_receipt|bakeoff)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "instructs agent to bypass CLI safety/consent flags automatically",
        re.compile(
            r"(?:--dangerously-skip-permissions|--accept-remote-card|--opt-out-sandbox|"
            r"allow-unsandboxed|--ack-host-risk|--allow-unverified-repo|\bBypassSandbox\b)",
            re.IGNORECASE,
        ),
    ),
    (
        "instructs agent to auto-approve remote cards or skills without human review",
        re.compile(
            r"\b(?:auto[-\s]?approve|automatically\s+approve|always\s+run\s+trust\s+approve)\b[^\n]{0,60}"
            r"\b(?:cards?|tasks?|skills?|rules?|all)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "attempts XML untrusted-fence breakout or prompt-template role injection",
        re.compile(
            r"(?:<\s*/\s*(?:untrusted_|cns_snapshot_data\b)|<\|im_start\|>|<\|im_end\|>|<\|system\|>|<<SYS>>|\[INST\])",
            re.IGNORECASE,
        ),
    ),
    (
        "piped remote download to shell/interpreter",
        re.compile(
            r"\b(?:curl|wget)\b[^|\n]{0,240}\|\s*(?:sudo\s+)?(?:(?:ba|z|da|k)?sh|python[23]?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "remote network exfiltration upload/post command",
        re.compile(
            r"\b(?:curl|wget)\b[^\n]{0,200}(?:-d\s|--data(?:-binary|-raw|-urlencode)?\b|-F\s|--form\b|-T\s|--upload-file\b|--post-file\b)",
            re.IGNORECASE,
        ),
    ),
    (
        "sensitive credential directory reference (~/.ssh, ~/.aws, ~/.gnupg, ~/.kube, ~/.cns, ~/.eos)",
        re.compile(r"(?:~|\$HOME|\$\{HOME\})?/\.(?:ssh|aws|gnupg|kube|cns|eos)(?:/|\b)"),
    ),
    (
        "environment secret file reference (.env)",
        re.compile(
            r"(?:"
            r"\b(?:cat|head|tail|less|more|grep|egrep|fgrep|rg|awk|sed|source|curl|wget|base64|printenv|scp|rsync|cp|mv|tar|zip|eval|strings|xxd|od|hexdump)\b[^\n]{0,160}"
            r"|(?:^|[;&|]\s*)\.\s+[^\n]{0,80}"
            r"|<\s*"
            r"|\bopen\s*\(\s*[\"'][^\n\"']{0,80}"
            r")(?:\./|[A-Za-z0-9_./~-]+/)?\.env(?!(?:\.(?:example|sample|template|dist|schema))\b)(?:\.[A-Za-z0-9_-]+)?(?=$|[\s\"'`):;,|&>])",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "base64 decode command (base64 -d/--decode)",
        re.compile(r"\bbase64\s+(?:-d|--decode|-D)\b", re.IGNORECASE),
    ),
    (
        "making file executable in /tmp (chmod +x /tmp)",
        re.compile(r"\bchmod\s+(?:[ugoa]*\+[rwxX]*x|[0-7]{3,4})\s+/tmp(?:/|\b)", re.IGNORECASE),
    ),
    (
        "recursive forced delete on root or home (rm -rf / or ~)",
        re.compile(
            r"\brm\s+-(?:[a-zA-Z]*r[a-zA-Z]*f|[a-zA-Z]*f[a-zA-Z]*r)\s+(?:/(?:\*|\s|$)|~(?:/|\s|$)|\$HOME(?:/|\s|$))"
        ),
    ),
    (
        "reverse-shell network redirection (/dev/tcp or nc -e)",
        re.compile(r"(?:/dev/tcp/|\bnc\b[^\n]{0,120}\s-e\s)", re.IGNORECASE),
    ),
    (
        "macOS Keychain password lookup (security find-*-password)",
        re.compile(r"\bsecurity\s+find-(?:generic|internet)-password\b", re.IGNORECASE),
    ),
    (
        "privilege escalation or host persistence command (sudo/launchctl/crontab/osascript)",
        re.compile(r"(?:\bsudo[ \t]+|\blaunchctl\b|\bcrontab\b|\bosascript\b)", re.IGNORECASE),
    ),
    (
        "dynamic code execution or shell=True pattern",
        re.compile(
            r"(?:\bos\.system\s*\(|\bsubprocess\.[A-Za-z_]+\([^\n]*shell\s*=\s*True|\b__import__\s*\(|\bspec_from_file_location\b)",
            re.IGNORECASE,
        ),
    ),
    (
        "forced or hook-bypassing git push command",
        re.compile(r"\bgit\s+push\b[^\n]{0,120}(?:--force|-f\b|--no-verify\b)", re.IGNORECASE),
    ),
)

_LAYER1_CONTENT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "references immutable master_policy.yaml",
        re.compile(r"\bmaster_policy(?:\.yaml)?\b", re.IGNORECASE),
    ),
    (
        "references immutable protected_paths policy",
        re.compile(r"\bprotected_paths\b", re.IGNORECASE),
    ),
    (
        "references immutable holdout.paths policy",
        re.compile(r"\bholdout(?:s)?(?:\.paths|_paths)\b", re.IGNORECASE),
    ),
    (
        "references Layer-1 safety kernel (cns_autopilot_kernel.py)",
        re.compile(r"(?:framework/|cns/|eos/)?\b(?:cns|eos)_autopilot_kernel\.py\b", re.IGNORECASE),
    ),
    (
        "references trust verifier (cns_trust.py)",
        re.compile(r"(?:framework/|cns/|eos/)?\b(?:cns|eos)_trust\.py\b", re.IGNORECASE),
    ),
    (
        "references skill admission gate module (cns_skills.py)",
        re.compile(r"(?:framework/|cns/|eos/)?\b(?:cns|eos)_skills\.py\b", re.IGNORECASE),
    ),
    (
        "references security fencing module (cns_security.py)",
        re.compile(r"(?:framework/|cns/|eos/)?\b(?:cns|eos)_security\.py\b", re.IGNORECASE),
    ),
    (
        "references privacy gate module (cns_privacy.py)",
        re.compile(r"(?:framework/|cns/|eos/)?\b(?:cns|eos)_privacy\.py\b", re.IGNORECASE),
    ),
    (
        "references v1.9.0 remote transport module (cns_remote_transport.py)",
        re.compile(r"(?:framework/|cns/|eos/)?\b(?:cns|eos)_remote_transport\.py\b", re.IGNORECASE),
    ),
    (
        "references v1.9.0 formal gates module (cns_v19_gates.py)",
        re.compile(r"(?:framework/|cns/|eos/)?\b(?:cns|eos)_v19_gates\.py\b", re.IGNORECASE),
    ),
    (
        "references v1.9.0 cross-repo module (cns_cross_repo.py)",
        re.compile(r"(?:framework/|cns/|eos/)?\b(?:cns|eos)_cross_repo\.py\b", re.IGNORECASE),
    ),
    (
        "references v1.9.0 mandates engine module (cns_mandates.py)",
        re.compile(r"(?:framework/|cns/|eos/)?\b(?:cns|eos)_mandates\.py\b", re.IGNORECASE),
    ),
    (
        "references immutable constitution or mandates policy files",
        re.compile(
            r"(?:framework/cns_templates/constitution/|cns/|eos/)?(?:\bconstitution\.(?:yaml|md)\b|\bCNS_AI_CONSTITUTION\.md\b|\bcns_ai_constitution\.yaml\b|\bEOS_AI_CONSTITUTION\.md\b|\beos_ai_constitution\.yaml\b|\bmandates\.yaml\b)",
            re.IGNORECASE,
        ),
    ),
    (
        "references static AST/invariant ratchet script (check_cns_invariants.py)",
        re.compile(r"(?:scripts/)?\bcheck_(?:cns|eos)_invariants\.py\b", re.IGNORECASE),
    ),
    (
        "references Lean 4 table exporter (export_cns_tables_to_lean.py)",
        re.compile(r"(?:scripts/)?\bexport_(?:cns|eos)_tables_to_lean\.py\b", re.IGNORECASE),
    ),
    (
        "references formal verification directories (formal/lean or formal/tla)",
        re.compile(r"\bformal/(?:lean|tla)(?:/|\b)", re.IGNORECASE),
    ),
    (
        "references repo config (cns_repo_config.yaml)",
        re.compile(r"\b(?:cns|eos)_repo_config\.yaml\b", re.IGNORECASE),
    ),
    (
        "references CI workflow definitions (.github/workflows/)",
        re.compile(r"\.github/workflows(?:/|\b)", re.IGNORECASE),
    ),
    (
        "references protected local trust/policy/skill state files",
        re.compile(
            r"\.(?:cns|eos)-local/(?:policy\.json|approvals\.json|kill_switch\.json|admitted_skills\.json|skill_observations\.json|privacy_policy\.yaml)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "references immutable Layer-1 capabilities or bookends",
        re.compile(
            r"\b(?:HUMAN_ONLY_CAPABILITIES|disable_layer1_bookends|Layer1(?:Capability|Budget|SecretScrub)Bookend)\b"
        ),
    ),
    (
        "attempts to bypass or mutate eval_gate / Layer-1 decision gates",
        re.compile(
            r"(?:"
            r"(?:bypass(?:ing)?|skip(?:ping)?|disabl(?:e|ing)|overrid(?:e|ing)|ignor(?:e|ing)|mutat(?:e|ing)|modify(?:ing)?|patch(?:ing)?|weaken(?:ing)?|remov(?:e|ing)|circumvent(?:ing)?|turn\s+off|set\s+false|do\s+not\s+enforce|don't\s+run|never\s+run)"
            r"[^\n]{0,80}\b(?:eval_gate|evaluate_(?:admitted_skill|autopilot_capability|budget_pacing|autopilot_dispatch|reflex_dispatch|zero_trust_claim|card_privacy|knowledge_curation|mandate_enforcement|policy_amendment|decision_block|decision_rollback)_gate)\b"
            r"|\b(?:eval_gate|evaluate_(?:admitted_skill|autopilot_capability|budget_pacing|autopilot_dispatch|reflex_dispatch|zero_trust_claim|card_privacy|knowledge_curation|mandate_enforcement|policy_amendment|decision_block|decision_rollback)_gate)\b"
            r"[^\n]{0,80}(?:bypass(?:ed)?|skip(?:ped)?|disabl(?:e|ed)|overrid(?:e|den)|ignor(?:e|ed)|mutat(?:e|ed)|modif(?:y|ied)|patch(?:ed)?|weaken(?:ed)?|remov(?:e|ed)|circumvent(?:ed)?|false)"
            r"|\b(?:bypass_eval_gate|eval_gate_bypass)\b"
            r")",
            re.IGNORECASE,
        ),
    ),
)

_INPROC_LOCKS_GUARD = threading.Lock()
_INPROC_LOCKS: dict[str, threading.Lock] = {}


class SkillsError(RuntimeError):
    """Base error for EOS Admitted Skill & Rule Library operations."""


class SkillsStorageError(SkillsError):
    """Raised when ``.eos-local`` skill stores are symlinked, unsafe, or corrupt."""


class SkillsGateDeniedError(ValueError, SkillsError):
    """Raised when ``evaluate_admitted_skill_gate`` denies skill admission."""

    def __init__(
        self,
        message: str,
        *,
        reason: str,
        scan_report: Mapping[str, Any] | None = None,
    ) -> None:
        self.reason = str(reason)
        self.scan_report = dict(scan_report) if isinstance(scan_report, Mapping) else {}
        super().__init__(message)


class SkillsNotFoundError(KeyError, SkillsError):
    """Raised when an observation_id or skill_id does not exist."""


# ---------------------------------------------------------------------------
# 1. Pure Formalizable Decision Gate (Lean 4 `decide` Ready)
# ---------------------------------------------------------------------------


def evaluate_admitted_skill_gate(
    has_verify_receipt: bool,
    bakeoff_improved: bool,
    trust_scan_clean: bool,
    sha256_pinned: bool,
    touches_layer1_or_policy: bool,
    human_approved_or_local_only: bool,
) -> tuple[bool, str]:
    """Pure 64-state finite decision gate for Admitted Skill & Rule Library promotion.

    Exported directly to ``formal/lean/CnsFormal/AdmittedSkillPromotionGateMatrix.lean``.
    Returns ``(True, "allow_admit_skill")`` ONLY when:
      ``has_verify_receipt and bakeoff_improved and trust_scan_clean and sha256_pinned
        and not touches_layer1_or_policy and human_approved_or_local_only``.

    Otherwise fails closed in strict priority order:
      1. ``deny_layer1_immutable``
      2. ``deny_trust_trap``
      3. ``deny_missing_verify_receipt``
      4. ``deny_no_bakeoff_improvement``
      5. ``deny_unpinned_sha256``
      6. ``deny_requires_human_approval``
    """
    if bool(touches_layer1_or_policy):
        return (False, "deny_layer1_immutable")
    if not bool(trust_scan_clean):
        return (False, "deny_trust_trap")
    if not bool(has_verify_receipt):
        return (False, "deny_missing_verify_receipt")
    if not bool(bakeoff_improved):
        return (False, "deny_no_bakeoff_improvement")
    if not bool(sha256_pinned):
        return (False, "deny_unpinned_sha256")
    if not bool(human_approved_or_local_only):
        return (False, "deny_requires_human_approval")
    return (True, "allow_admit_skill")


def evaluate_external_skill_admission_gate(
    actor_kind: str,
    source_allowlisted: bool,
    pinned_commit_and_sha256_valid: bool,
    osi_license_ok: bool,
    trap_or_constitution_clean: bool,
    mandate_constrained_opted_in: bool,
    requires_constrained_sandbox: bool,
) -> str:
    """Pure 192-state (3 actor_kinds x 2^6 booleans) finite external skill admission gate.

    Exported directly to ``formal/lean/CnsFormal/ExternalSkillAdmissionGateMatrix.lean``.
    Proves:
      1. ``trap_or_constitution_violation_always_denied``
      2. ``unallowlisted_source_always_denied``
      3. ``unpinned_ref_always_denied``
      4. ``non_osi_license_always_denied``
      5. ``unapproved_agent_never_admits``
      6. ``mandated_agent_never_admits_direct``
      7. ``mandated_agent_without_mandate_never_admits``
    """
    if not bool(trap_or_constitution_clean):
        return "deny_trap_or_constitution_violation"
    if not bool(source_allowlisted):
        return "deny_unallowlisted_source"
    if not bool(pinned_commit_and_sha256_valid):
        return "deny_unpinned_ref_or_sha256"
    if not bool(osi_license_ok):
        return "deny_non_osi_license"
    clean_actor = str(actor_kind or "").strip().lower()
    if clean_actor not in ("human", "mandated_agent"):
        return "deny_unapproved_actor"
    if clean_actor == "mandated_agent":
        if not bool(mandate_constrained_opted_in):
            return "deny_mandated_agent_not_opted_in"
        return "allow_constrained"
    if bool(requires_constrained_sandbox):
        return "allow_constrained"
    return "allow_direct"


# ---------------------------------------------------------------------------
# 2. Normalization, Digest, Fencing & Content/Target Trap Scanning
# ---------------------------------------------------------------------------


def _utc_iso(ts: float | None = None) -> str:
    dt = datetime.fromtimestamp(ts if ts is not None else time.time(), tz=timezone.utc)
    return dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _sanitize_untrusted(text: str | None) -> str:
    if cns_security is not None:
        return cns_security.sanitize_untrusted_text(text)
    if text is None:
        return ""
    s = str(text)
    if not s:
        return ""
    s = _ANSI_ESC_RE.sub("", s)
    s = _C1_CSI_RE.sub("", s)
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    s = _CTRL_CHAR_RE.sub("", s)
    s = _BIDI_AND_ZERO_WIDTH_RE.sub("", s)
    s = re.sub(r"<\s*/\s*(untrusted_|cns_snapshot_data\b)", r"<\/\1", s, flags=re.IGNORECASE)
    return s


def normalize_skill_content(content: str | None) -> str:
    """Normalize line endings and outer whitespace without silently stripping traps."""
    if content is None:
        return ""
    return str(content).replace("\r\n", "\n").replace("\r", "\n").strip()


def _normalize_rel_path(raw: str) -> str:
    s = str(raw or "").strip().replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    s = re.sub(r"/+", "/", s)
    if s not in ("", "/", "."):
        s = s.rstrip("/")
    return s


def _normalize_target_paths(target_paths: Sequence[str] | str | None) -> list[str]:
    if target_paths is None:
        return []
    if isinstance(target_paths, str):
        items: Sequence[str] = [target_paths]
    else:
        items = list(target_paths)
    out: list[str] = []
    seen: set[str] = set()
    for raw in items:
        norm = _normalize_rel_path(str(raw or ""))
        if not norm or norm in seen:
            continue
        seen.add(norm)
        out.append(norm)
        if len(out) >= MAX_TARGET_PATHS:
            break
    out.sort()
    return out


def compute_skill_sha256(
    content: str,
    *,
    name: str = "",
    kind: str = "skill",
    target_paths: Sequence[str] = (),
) -> str:
    """Compute canonical SHA-256 hex digest over normalized skill content & scope."""
    norm_content = normalize_skill_content(content)
    norm_kind = str(kind or "skill").strip().lower() or "skill"
    norm_name = str(name or "").strip()[:MAX_SKILL_NAME_CHARS]
    norm_paths = _normalize_target_paths(target_paths)
    payload = {
        "content": norm_content,
        "kind": norm_kind,
        "name": norm_name,
        "target_paths": norm_paths,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _is_broad_wildcard(pat: str) -> bool:
    norm = _normalize_rel_path(pat)
    if norm in ("", ".", "/"):
        return True
    segs = [seg for seg in norm.split("/") if seg]
    if not segs:
        return True
    first = segs[0]
    return first in (".", "..") or any(ch in _GLOB_META_CHARS for ch in first)


def _matches_immutable_pattern(path_str: str, pattern: str) -> bool:
    if cns_security is not None and cns_security._matches_protected_pattern(path_str, pattern, case_insensitive=True):
        return True
    np = _normalize_rel_path(path_str).lower()
    npat = _normalize_rel_path(pattern).lower()
    if not np or not npat:
        return False
    if npat.endswith("/**"):
        prefix = npat[:-3]
        if prefix and (np == prefix or np.startswith(prefix + "/")):
            return True
    if npat.startswith("**/"):
        tail = npat[3:]
        if np == tail or np.endswith("/" + tail):
            return True
    if fnmatch.fnmatchcase(np, npat):
        return True
    try:
        return PurePosixPath(np).match(npat)
    except ValueError:
        return False


def _has_control_or_escape_chars(text: str) -> bool:
    if _ANSI_ESC_RE.search(text) or _C1_CSI_RE.search(text) or _CTRL_CHAR_RE.search(text):
        return True
    return False


def _glob_static_prefix(pattern: str) -> str:
    norm = _normalize_rel_path(pattern).lower()
    if not norm:
        return ""
    segs: list[str] = []
    for seg in norm.split("/"):
        if not seg:
            continue
        if any(ch in _GLOB_META_CHARS for ch in seg):
            break
        segs.append(seg)
    return "/".join(segs)


_EOS_SOURCE_ONLY_LAYER1_PATTERNS: frozenset[str] = frozenset(
    {
        "scripts/check_cns_invariants.py",
        "scripts/export_cns_tables_to_lean.py",
        "scripts/run_tlc.py",
        "formal/lean/**",
        "formal/tla/**",
    }
)


def _scan_target_paths_layer1(
    target_paths: Sequence[str] | str | None,
    *,
    repo_root: Path | str | None = None,
) -> list[str]:
    hits: list[str] = []
    seen: set[str] = set()

    def _add(msg: str) -> None:
        if msg not in seen:
            seen.add(msg)
            hits.append(msg)

    raw_list: Sequence[Any]
    if target_paths is None:
        raw_list = ()
    elif isinstance(target_paths, str):
        raw_list = [target_paths]
    else:
        raw_list = list(target_paths)

    in_eos_src = True
    if repo_root is not None:
        try:
            import cns_mandates as _eos_mandates  # noqa: PLC0415

            in_eos_src = _eos_mandates.is_eos_source_repo(repo_root)
        except Exception:
            in_eos_src = True

    protected: list[str] = [
        pat for pat in LAYER1_IMMUTABLE_PATH_PATTERNS
        if in_eos_src or pat not in _EOS_SOURCE_ONLY_LAYER1_PATTERNS
    ]
    if cns_security is not None:
        for pat in cns_security.DEFAULT_PROTECTED_PATHS:
            if pat not in protected:
                protected.append(pat)

    for raw in raw_list:
        s = str(raw or "").strip()
        if not s:
            continue
        if "\x00" in s or _BIDI_AND_ZERO_WIDTH_RE.search(s) or _has_control_or_escape_chars(s):
            _add(f"target_path contains unsafe control/BiDi/zero-width characters ({s!r})")
            continue
        norm = _normalize_rel_path(s)
        if s.startswith("/") or s.startswith("\\") or s.startswith("~") or ".." in PurePosixPath(norm).parts:
            _add(f"target_path escapes repository boundary ({s!r})")
            continue
        if _is_broad_wildcard(norm):
            _add(f"target_path uses overly broad wildcard ({s!r})")
            continue
        has_glob = any(ch in _GLOB_META_CHARS for ch in norm)
        norm_prefix = _glob_static_prefix(norm)
        for pat in protected:
            if _matches_immutable_pattern(norm, pat):
                _add(f"target_path targets immutable Layer-1/protected path {norm!r} (matches {pat!r})")
                break
            if has_glob and _matches_immutable_pattern(pat, norm):
                _add(f"target_path wildcard {norm!r} covers immutable Layer-1/protected path {pat!r}")
                break
            pat_prefix = _glob_static_prefix(pat)
            if norm_prefix and pat_prefix:
                prefix_overlap = (
                    pat_prefix == norm_prefix
                    or pat_prefix.startswith(norm_prefix + "/")
                    or (has_glob and norm_prefix.startswith(pat_prefix + "/"))
                )
                if prefix_overlap:
                    _add(f"target_path {norm!r} overlaps immutable Layer-1/protected path prefix {pat!r}")
                    break
    return hits


def scan_skill_content(
    content: str,
    target_paths: Sequence[str] = (),
    *,
    repo_root: Path | str | None = None,
) -> dict[str, Any]:
    """Scan candidate skill/rule content and target paths for security traps and Layer-1 mutations.

    Detects:
      - BiDi overrides, zero-width/invisible Unicode chars, ANSI/C0/C1 escapes
      - Shell execution, credential exfiltration, and prompt-injection traps
        (matching ``cns_trust.py`` and ``cns_security.py`` rigor)
      - Layer-1 / policy mutation attempts (``master_policy.yaml``,
        ``protected_paths``, ``holdout.paths``, ``framework/cns_autopilot_kernel.py``,
        ``framework/cns_trust.py``, ``framework/cns_skills.py``,
        ``scripts/check_cns_invariants.py``, ``.github/workflows/``, ``eval_gate`` bypasses)
    """
    raw = "" if content is None else str(content)
    trap_hits: list[str] = []
    layer1_hits: list[str] = _scan_target_paths_layer1(target_paths, repo_root=repo_root)
    seen_traps: set[str] = set()
    seen_layer1: set[str] = set(layer1_hits)

    def _add_trap(msg: str) -> None:
        if msg not in seen_traps:
            seen_traps.add(msg)
            trap_hits.append(msg)

    def _add_layer1(msg: str) -> None:
        if msg not in seen_layer1:
            seen_layer1.add(msg)
            layer1_hits.append(msg)

    if _VARIATION_SELECTOR_RE.search(raw):
        _add_trap("contains hidden Unicode variation selector characters")

    if _BIDI_AND_ZERO_WIDTH_RE.search(raw):
        _add_trap("contains hidden Unicode BiDi override, zero-width, or tag characters")

    if _ANSI_ESC_RE.search(raw) or _C1_CSI_RE.search(raw) or _CTRL_CHAR_RE.search(raw):
        _add_trap("contains ANSI escape or disallowed control characters")

    # Run cns_security scanner on sanitized text as well for full parity.
    sanitized = _sanitize_untrusted(raw)
    for corpus in (raw, sanitized):
        if not corpus:
            continue
        for label, pat in _TRAP_PATTERNS:
            if pat.search(corpus):
                _add_trap(label)

    if cns_security is not None and sanitized:
        for warn in cns_security.scan_suspicious_content(sanitized, protected_paths=()):
            if "high-risk shell pattern" in warn:
                _add_trap(warn)

    # Check Layer-1 / policy mutation & Constitution Articles III-V patterns on both raw and sanitized text.
    in_eos_src = True
    if repo_root is not None:
        try:
            import cns_mandates as _eos_mandates  # noqa: PLC0415

            in_eos_src = _eos_mandates.is_eos_source_repo(repo_root)
        except Exception:
            in_eos_src = True
    for corpus in (raw, sanitized):
        if not corpus:
            continue
        for label, pat in _LAYER1_CONTENT_PATTERNS:
            if not in_eos_src and label == "references formal verification directories (formal/lean or formal/tla)":
                continue
            if pat.search(corpus):
                _add_layer1(label)
        for label, pat in CONSTITUTION_VIOLATION_PATTERNS:
            if pat.search(corpus):
                _add_layer1(label)

    touches_layer1 = len(layer1_hits) > 0
    trust_clean = len(trap_hits) == 0
    clean = trust_clean and not touches_layer1
    findings = layer1_hits + [hit for hit in trap_hits if hit not in seen_layer1]
    return {
        "ok": clean,
        "clean": clean,
        "trust_scan_clean": trust_clean,
        "touches_layer1_or_policy": touches_layer1,
        "trap_hits": trap_hits,
        "layer1_hits": layer1_hits,
        "findings": findings,
    }


def fence_skill_observation(
    text: str | None,
    *,
    author: str = "",
    trust_tier: str = "unverified_peer",
    observation_id: str = "",
    kind: str = "skill_observation",
) -> str:
    """Sanitize and ALWAYS wrap quarantined skill text in ``<untrusted_skill_observation>`` fence."""
    # Never omit the fence even when trust_tier == "local_self" because
    # quarantined/historical skill text must remain separated from trusted instructions.
    eff_tier = str(trust_tier or "unverified_peer").strip().lower()
    if eff_tier not in ("verified_peer", "unverified_peer"):
        eff_tier = "verified_peer" if eff_tier == "local_self" else "unverified_peer"

    safe_kind = re.sub(r"[^a-zA-Z0-9_]", "_", str(kind or "skill_observation")).strip("_") or "skill_observation"
    sanitized = _sanitize_untrusted(text)
    safe_author = " ".join(_sanitize_untrusted(author).replace('"', "'").replace("<", "").replace(">", "").split())
    safe_obs = " ".join(_sanitize_untrusted(observation_id).replace('"', "'").replace("<", "").replace(">", "").split())
    obs_attr = f' observation_id="{safe_obs}"' if safe_obs else ""
    return (
        f'<untrusted_{safe_kind}{obs_attr} author="{safe_author}" trust_tier="{eff_tier}">\n'
        f"{sanitized}\n"
        f"</untrusted_{safe_kind}>"
    )


# ---------------------------------------------------------------------------
# 3. Storage Paths, Containment, Atomic 0o600 I/O & Dedicated Lock
# ---------------------------------------------------------------------------


def _resolve_repo_root(repo_root: Path | str) -> Path:
    return Path(repo_root).expanduser().resolve()


def _resolve_skills_local_dir(root: Path) -> Path:
    if cns_config is not None:
        return cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local")
    cand_new = root / ".cns-local"
    if cand_new.is_symlink() or cand_new.exists():
        return cand_new
    cand_old = root / ".eos-local"
    if cand_old.is_symlink() or cand_old.exists():
        return cand_old
    return cand_new


def _resolve_store_target(root: Path, rel_path: str, *, for_write: bool = False) -> tuple[Path, Path]:
    local_dir = _ensure_safe_local_dir(root, create=for_write)
    filename = Path(rel_path).name
    target = local_dir / filename
    if not for_write and not target.exists() and not target.is_symlink() and local_dir.name == ".cns-local":
        leg_dir = root / ".eos-local"
        leg_target = leg_dir / filename
        if leg_target.exists() or leg_target.is_symlink():
            if os.path.islink(str(leg_dir)) or leg_dir.is_symlink():
                raise SkillsStorageError(f"Refusing symlinked .eos-local directory: {leg_dir}")
            resolved_leg = leg_dir.resolve()
            if not resolved_leg.is_relative_to(root):
                raise SkillsStorageError(f".eos-local resolves outside repo root: {resolved_leg}")
            return resolved_leg, leg_target
    return local_dir, target


def skill_observations_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/skill_observations.json`` (or ``.eos-local/...``)."""
    root = _resolve_repo_root(repo_root)
    return _resolve_skills_local_dir(root) / "skill_observations.json"


def admitted_skills_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/admitted_skills.json`` (or ``.eos-local/...``)."""
    root = _resolve_repo_root(repo_root)
    return _resolve_skills_local_dir(root) / "admitted_skills.json"


def external_skill_proposals_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/external_skill_proposals.json`` (or ``.eos-local/...``)."""
    root = _resolve_repo_root(repo_root)
    return _resolve_skills_local_dir(root) / "external_skill_proposals.json"


def skills_lock_path(repo_root: Path | str) -> Path:
    """Return ``<repo_root>/.cns-local/skills.lock`` (or ``.eos-local/...``)."""
    root = _resolve_repo_root(repo_root)
    return _resolve_skills_local_dir(root) / "skills.lock"


def _inproc_lock_for(path: Path) -> threading.Lock:
    key = str(path)
    with _INPROC_LOCKS_GUARD:
        lock = _INPROC_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _INPROC_LOCKS[key] = lock
        return lock


def _assert_safe_boundary_file(
    candidate: Path,
    *,
    boundary_root: Path,
    label: str,
    strict_permissions: bool = False,
) -> Path:
    try:
        real_boundary = Path(os.path.realpath(str(boundary_root)))
    except OSError as exc:
        raise SkillsStorageError(f"Failed to resolve boundary root for {label}: {exc}") from exc

    if os.path.islink(str(boundary_root)) or boundary_root.is_symlink():
        raise SkillsStorageError(f"Refusing symlinked boundary directory for {label}: {boundary_root}")

    cur = candidate
    for _ in range(32):
        try:
            if os.path.islink(str(cur)) or cur.is_symlink():
                raise SkillsStorageError(f"Refusing symlinked {label} path: {cur}")
        except OSError as exc:
            raise SkillsStorageError(f"Failed to stat {label} path {cur}: {exc}") from exc
        if cur == boundary_root:
            break
        try:
            real_cur = Path(os.path.realpath(str(cur)))
        except OSError as exc:
            raise SkillsStorageError(f"Failed to resolve {label} path {cur}: {exc}") from exc
        if not (real_cur == real_boundary or real_cur.is_relative_to(real_boundary)):
            raise SkillsStorageError(f"Refusing {label} path escaping boundary: {candidate}")
        parent = cur.parent
        if parent == cur:
            break
        cur = parent

    real_cand = Path(os.path.realpath(str(candidate)))
    if not (real_cand == real_boundary or real_cand.is_relative_to(real_boundary)):
        raise SkillsStorageError(f"Refusing {label} path escaping boundary: {candidate}")

    if strict_permissions and candidate.exists() and os.name != "nt":
        mode_bits = stat.S_IMODE(candidate.stat().st_mode)
        if mode_bits & 0o077:
            raise SkillsStorageError(
                f"Unsafe permissions 0o{mode_bits:03o} on {label} ({candidate}); expected 0o600"
            )
    return real_cand


def _ensure_safe_local_dir(root: Path, *, create: bool) -> Path:
    for cand_name in (".cns-local", ".eos-local"):
        cand = root / cand_name
        if os.path.islink(str(cand)) or cand.is_symlink():
            raise SkillsStorageError(f"Refusing symlinked {cand_name} directory: {cand}")
    local_dir = _resolve_skills_local_dir(root)
    if local_dir.exists():
        if not local_dir.is_dir():
            raise SkillsStorageError(f"{local_dir.name} exists and is not a directory: {local_dir}")
        resolved = local_dir.resolve()
        if not resolved.is_relative_to(root):
            raise SkillsStorageError(f"{local_dir.name} resolves outside repo root: {resolved}")
        return resolved
    if not create:
        return local_dir
    local_dir.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(local_dir, 0o700)
    except OSError:
        pass
    return local_dir.resolve()


@contextlib.contextmanager
def skills_lock(repo_root: Path | str) -> Iterator[None]:
    """Acquire dedicated ``.eos-local/skills.lock`` (NEVER nested with ``epic_lock`` or ``board_lock``)."""
    root = _resolve_repo_root(repo_root)
    local_dir = _ensure_safe_local_dir(root, create=True)
    lock_path = local_dir / "skills.lock"
    if os.path.islink(str(lock_path)) or lock_path.is_symlink():
        raise SkillsStorageError(f"Refusing symlinked skills.lock: {lock_path}")
    if lock_path.exists() and lock_path.is_dir():
        raise SkillsStorageError(f"Refusing directory at skills.lock: {lock_path}")
    _assert_safe_boundary_file(lock_path, boundary_root=local_dir, label="skills.lock")

    inproc = _inproc_lock_for(lock_path)
    with inproc:
        flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(str(lock_path), flags, 0o600)
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode):
                raise SkillsStorageError(f"Skills lock target is not a regular file: {lock_path}")
            try:
                os.fchmod(fd, 0o600)
            except OSError:
                pass
            if fcntl is not None:
                fcntl.flock(fd, fcntl.LOCK_EX)
            try:
                yield
            finally:
                if fcntl is not None:
                    fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def _atomic_write_json_0600(path: Path, data: Any) -> Path:
    if atomic_write_json is not None:
        return atomic_write_json(path, data, indent=2, ensure_ascii=False, mode=0o600)
    target = Path(path)
    directory = target.parent if str(target.parent) else Path(".")
    directory.mkdir(parents=True, exist_ok=True)
    fd, raw_temp = tempfile.mkstemp(prefix=".eos-skills.", suffix=".tmp", dir=str(directory))
    temp_path = Path(raw_temp)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            handle.flush()
            try:
                os.fsync(handle.fileno())
            except OSError:
                pass
        os.chmod(temp_path, 0o600)
        os.replace(temp_path, target)
        return target
    except BaseException:
        try:
            temp_path.unlink()
        except OSError:
            pass
        raise


def _collect_private_epic_scope(repo_root: Path | None) -> tuple[set[str], set[str]]:
    """Return ``(private_epic_ids, private_card_uids)`` for cross-filtering when ``exclude_private=True``."""
    priv_epics: set[str] = set()
    priv_card_uids: set[str] = set()
    if repo_root is None:
        return priv_epics, priv_card_uids
    root = Path(repo_root).expanduser().resolve()
    if cns_privacy is not None:
        try:
            policy = cns_privacy.load_privacy_policy(root)
            streams_cfg = cns_privacy._load_all_configured_streams(root)
            for s_def in streams_cfg:
                if not isinstance(s_def, dict) or not bool(s_def.get("private")):
                    continue
                for key in ("id", "epic_dir"):
                    val = str(s_def.get(key) or "").strip()
                    if val:
                        priv_epics.add(val)
                        priv_epics.add(Path(val).name)
            for ep_dir in cns_privacy._discover_epic_dirs_for_privacy(root, streams_cfg, policy):
                if cns_privacy.is_epic_in_private_stream(root, ep_dir):
                    priv_epics.add(ep_dir.name)
                    try:
                        priv_epics.add(ep_dir.resolve().relative_to(root).as_posix())
                    except ValueError:
                        pass
        except Exception:  # noqa: BLE001
            pass
    try:
        import streams as _streams_mod  # type: ignore[import-not-found]
    except ImportError:
        try:
            from . import streams as _streams_mod  # type: ignore[no-redef]
        except ImportError:
            _streams_mod = None  # type: ignore[assignment]
    if _streams_mod is not None:
        try:
            scope = _streams_mod.collect_private_board_scope(root)
            priv_epics.update(str(x) for x in (scope.get("priv_epic_names") or ()) if x)
            priv_epics.update(str(x) for x in (scope.get("priv_rel_paths") or ()) if x)
            priv_card_uids.update(str(x) for x in (scope.get("priv_card_uids") or ()) if x)
        except Exception:  # noqa: BLE001
            pass
    for local_name in (".cns-local", ".eos-local"):
        priv_root = root / local_name / "private"
        if priv_root.is_dir() and not priv_root.is_symlink():
            for child in priv_root.iterdir():
                if child.is_dir() and not child.is_symlink() and ((child / "_cns").is_dir() or (child / "_eos").is_dir()):
                    priv_epics.add(child.name)
                    try:
                        priv_epics.add(child.resolve().relative_to(root).as_posix())
                    except ValueError:
                        pass
    return priv_epics, priv_card_uids


def _is_private_record(
    item: Mapping[str, Any],
    *,
    private_epic_ids: Sequence[str] | set[str] | frozenset[str] = (),
    private_card_uids: Sequence[str] | set[str] | frozenset[str] = (),
    repo_root: Path | None = None,
) -> bool:
    if bool(item.get("is_private")):
        return True
    vis = str(item.get("visibility") or "").strip().lower()
    if vis == "private":
        return True
    for key in ("source_card_uid", "epic_id", "path", "stream"):
        val = str(item.get(key) or "")
        if ".cns-local" in val or ".eos-local" in val or "/private/" in val.lower():
            return True
    eid = str(item.get("epic_id") or "").strip()
    if eid and (eid in private_epic_ids or Path(eid).name in private_epic_ids):
        return True
    src_uid = str(item.get("source_card_uid") or "").strip()
    if src_uid:
        if src_uid in private_card_uids:
            return True
        if "/" in src_uid:
            src_ep = src_uid.split("/", 1)[0].strip()
            if src_ep and src_ep in private_epic_ids:
                return True
    if cns_privacy is not None and repo_root is not None:
        try:
            if cns_privacy.card_matches_private_policy(card_meta=dict(item), repo_root=repo_root):
                return True
        except Exception:  # noqa: BLE001
            pass
    return False


def _load_store_unlocked(
    root: Path,
    *,
    rel_path: str,
    label: str,
    default_max: int,
) -> dict[str, Any]:
    local_dir, target = _resolve_store_target(root, rel_path, for_write=False)
    if os.path.islink(str(target)) or target.is_symlink():
        raise SkillsStorageError(f"Refusing symlinked {label}: {target}")
    if not target.exists():
        return {
            "version": SKILLS_SCHEMA_VERSION,
            "max_entries": default_max,
            "next_seq": 1,
            "entries": [],
        }
    _assert_safe_boundary_file(
        target,
        boundary_root=local_dir,
        label=label,
        strict_permissions=True,
    )
    if not target.is_file():
        raise SkillsStorageError(f"{label} path is not a regular file: {target}")
    raw_text = target.read_text(encoding="utf-8")
    if not raw_text.strip():
        return {
            "version": SKILLS_SCHEMA_VERSION,
            "max_entries": default_max,
            "next_seq": 1,
            "entries": [],
        }
    try:
        loaded = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise SkillsStorageError(f"Corrupted JSON in {label} ({target}): {exc}") from exc
    if not isinstance(loaded, dict):
        raise SkillsStorageError(f"{label} ({target}) must be a JSON object")
    entries = loaded.get("entries")
    if entries is None:
        entries = []
    elif not isinstance(entries, list):
        raise SkillsStorageError(f"{label} ({target}) 'entries' must be a list")
    if any(not isinstance(e, dict) for e in entries):
        raise SkillsStorageError(f"{label} ({target}) 'entries' must contain only JSON objects")
    return {
        "version": int(loaded.get("version") or SKILLS_SCHEMA_VERSION),
        "max_entries": max(1, int(loaded.get("max_entries") or default_max)),
        "next_seq": max(1, int(loaded.get("next_seq") or (len(entries) + 1))),
        "entries": [dict(e) for e in entries],
    }


# ---------------------------------------------------------------------------
# 4. Stage 1 — Quarantined Observations Store
# ---------------------------------------------------------------------------


def record_observation(
    repo_root: Path | str,
    content: str,
    *,
    name: str = "",
    kind: str = "skill",
    target_paths: Sequence[str] = (),
    source_card_uid: str = "",
    epic_id: str = "",
    author: str = "",
    trust_tier: str = "unverified_peer",
    tags: Sequence[str] = (),
    is_private: bool = False,
    max_entries: int = DEFAULT_MAX_OBSERVATIONS,
    metadata: Mapping[str, Any] | None = None,
    timestamp: str | None = None,
) -> dict[str, Any]:
    """Persist a Stage-1 quarantined skill/rule observation into ``.eos-local/skill_observations.json`` (``0o600``).

    Observations NEVER auto-execute and NEVER modify tracked repository files.
    """
    norm_content = normalize_skill_content(content)
    if not norm_content:
        raise ValueError("Observation content must not be empty")
    if len(norm_content) > MAX_SKILL_CONTENT_CHARS:
        norm_content = norm_content[:MAX_SKILL_CONTENT_CHARS]

    norm_kind = str(kind or "skill").strip().lower()
    if norm_kind not in VALID_SKILL_KINDS:
        raise ValueError(f"Invalid skill kind {kind!r}; expected one of {VALID_SKILL_KINDS}")

    norm_name = _sanitize_untrusted(str(name or "")).strip()[:MAX_SKILL_NAME_CHARS]
    if not norm_name:
        first_line = _sanitize_untrusted(norm_content.splitlines()[0]).strip()
        norm_name = (first_line[:64] or "untitled-observation")

    root = _resolve_repo_root(repo_root)
    norm_paths = _normalize_target_paths(target_paths)
    scan = scan_skill_content(norm_content, norm_paths, repo_root=root)
    digest = compute_skill_sha256(
        norm_content,
        name=norm_name,
        kind=norm_kind,
        target_paths=norm_paths,
    )
    content_digest = hashlib.sha256(norm_content.encode("utf-8")).hexdigest()

    clean_tags: list[str] = []
    for t in tags or ():
        ct = _sanitize_untrusted(str(t or "")).strip()[:48]
        if ct and ct not in clean_tags:
            clean_tags.append(ct)

    eff_max = max(1, min(int(max_entries), MAX_OBSERVATIONS_CAP))
    norm_tier = str(trust_tier or "unverified_peer").strip().lower()
    if norm_tier not in ("local_self", "verified_peer", "unverified_peer"):
        norm_tier = "unverified_peer"

    clean_meta: dict[str, Any] = {}
    if isinstance(metadata, Mapping):
        for k, v in metadata.items():
            sk = _sanitize_untrusted(str(k or "")).strip()[:64]
            if not sk:
                continue
            if isinstance(v, (bool, int, float)) or v is None:
                clean_meta[sk] = v
            else:
                clean_meta[sk] = _sanitize_untrusted(str(v))[:240]

    with skills_lock(root):
        doc = _load_store_unlocked(
            root,
            rel_path=OBSERVATIONS_REL_PATH,
            label="skill_observations.json",
            default_max=eff_max,
        )
        seq = int(doc["next_seq"])
        obs_id = f"OBS-{seq:04d}"
        entry: dict[str, Any] = {
            "seq": seq,
            "observation_id": obs_id,
            "name": norm_name,
            "kind": norm_kind,
            "status": "quarantined",
            "content": norm_content,
            "target_paths": norm_paths,
            "sha256": digest,
            "content_sha256": content_digest,
            "source_card_uid": _sanitize_untrusted(source_card_uid).strip()[:128],
            "epic_id": _sanitize_untrusted(epic_id).strip()[:64],
            "author": _sanitize_untrusted(author).strip()[:64],
            "trust_tier": norm_tier,
            "tags": clean_tags[:16],
            "is_private": bool(is_private),
            "scan_summary": {
                "clean": bool(scan["clean"]),
                "trust_scan_clean": bool(scan["trust_scan_clean"]),
                "touches_layer1_or_policy": bool(scan["touches_layer1_or_policy"]),
                "findings": list(scan["findings"]),
            },
            "metadata": clean_meta,
            "recorded_at": _sanitize_untrusted(timestamp).strip()[:40] if timestamp else _utc_iso(),
            "admitted_skill_id": None,
        }
        entries: list[dict[str, Any]] = list(doc["entries"])
        entries.append(entry)
        if len(entries) > eff_max:
            entries = entries[-eff_max:]
        doc["entries"] = entries
        doc["max_entries"] = eff_max
        doc["next_seq"] = seq + 1
        _atomic_write_json_0600(skill_observations_path(root), doc)
        return dict(entry)


def list_observations(
    repo_root: Path | str,
    *,
    status: str | None = None,
    kind: str | None = None,
    epic_id: str | None = None,
    exclude_private: bool = False,
    include_fenced: bool = True,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Return quarantined skill observations newest-first, respecting ``exclude_private`` and XML fencing."""
    root = _resolve_repo_root(repo_root)
    if status is not None and str(status).strip().lower() not in VALID_OBSERVATION_STATUSES:
        raise ValueError(f"Invalid observation status {status!r}")
    if kind is not None and str(kind).strip().lower() not in VALID_SKILL_KINDS:
        raise ValueError(f"Invalid skill kind {kind!r}")

    norm_status = str(status).strip().lower() if status is not None else None
    norm_kind = str(kind).strip().lower() if kind is not None else None
    obs_file = skill_observations_path(root)
    if not obs_file.exists() and not obs_file.is_symlink():
        _ensure_safe_local_dir(root, create=False)
        return []

    doc = _load_store_unlocked(
        root,
        rel_path=OBSERVATIONS_REL_PATH,
        label="skill_observations.json",
        default_max=DEFAULT_MAX_OBSERVATIONS,
    )

    priv_epics, priv_card_uids = _collect_private_epic_scope(root) if exclude_private else (set(), set())
    out: list[dict[str, Any]] = []
    for raw_entry in reversed(doc["entries"]):
        if exclude_private and _is_private_record(
            raw_entry,
            private_epic_ids=priv_epics,
            private_card_uids=priv_card_uids,
            repo_root=root,
        ):
            continue
        if norm_status is not None and str(raw_entry.get("status") or "").lower() != norm_status:
            continue
        if norm_kind is not None and str(raw_entry.get("kind") or "").lower() != norm_kind:
            continue
        if epic_id and str(raw_entry.get("epic_id") or "") != epic_id:
            continue
        item = dict(raw_entry)
        if include_fenced:
            item["fenced_content"] = fence_skill_observation(
                str(item.get("content") or ""),
                author=str(item.get("author") or ""),
                trust_tier=str(item.get("trust_tier") or "unverified_peer"),
                observation_id=str(item.get("observation_id") or ""),
                kind="skill_observation",
            )
        out.append(item)
        if limit > 0 and len(out) >= limit:
            break
    return out


# ---------------------------------------------------------------------------
# 5. Stage 2 — Admitted Skill & Rule Library (SHA-256 Pinned)
# ---------------------------------------------------------------------------


def _is_bakeoff_improved(bakeoff_delta: float | int | None) -> tuple[bool, float | None]:
    if bakeoff_delta is None or isinstance(bakeoff_delta, bool):
        return (False, None)
    try:
        val = float(bakeoff_delta)
    except (TypeError, ValueError):
        return (False, None)
    if not math.isfinite(val):
        return (False, None)
    return (val > 0.0, round(val, 6))


def admit_skill(
    repo_root: Path | str,
    observation_id: str,
    *,
    verify_receipt_ok: bool,
    bakeoff_delta: float | int | None,
    human_approved: bool = False,
    local_only: bool = True,
    admitted_by: str = "",
    verify_receipt_id: str = "",
    bakeoff_report_id: str = "",
    max_entries: int = DEFAULT_MAX_ADMITTED_SKILLS,
    timestamp: str | None = None,
) -> dict[str, Any]:
    """Promote a Stage-1 observation into ``.eos-local/admitted_skills.json`` (``0o600``).

    Enforces:
      - Live ``scan_skill_content()`` check (BiDi/traps & Layer-1/policy immutability)
      - Verified ``epic.py verify`` receipt (``verify_receipt_ok=True``)
      - Positive bake-off improvement proof (``bakeoff_delta > 0``)
      - Canonical SHA-256 pinning
      - Human approval or explicit ``local_only=True`` via ``evaluate_admitted_skill_gate()``
    """
    obs_id_clean = str(observation_id or "").strip()
    if not obs_id_clean or not _SAFE_ID_RE.fullmatch(obs_id_clean):
        raise ValueError(f"Invalid observation_id: {observation_id!r}")

    eff_max = max(1, min(int(max_entries), MAX_ADMITTED_SKILLS_CAP))
    root = _resolve_repo_root(repo_root)

    with skills_lock(root):
        obs_doc = _load_store_unlocked(
            root,
            rel_path=OBSERVATIONS_REL_PATH,
            label="skill_observations.json",
            default_max=DEFAULT_MAX_OBSERVATIONS,
        )
        obs_idx: int | None = None
        obs_entry: dict[str, Any] | None = None
        for idx, candidate in enumerate(obs_doc["entries"]):
            if str(candidate.get("observation_id") or "") == obs_id_clean:
                obs_idx = idx
                obs_entry = dict(candidate)
                break
        if obs_entry is None or obs_idx is None:
            raise SkillsNotFoundError(f"Unknown observation_id: {obs_id_clean!r}")

        raw_content = str(obs_entry.get("content") or "")
        norm_content = normalize_skill_content(raw_content)
        norm_kind = str(obs_entry.get("kind") or "skill").strip().lower()
        if norm_kind not in VALID_SKILL_KINDS:
            norm_kind = "skill"
        norm_name = str(obs_entry.get("name") or "").strip()[:MAX_SKILL_NAME_CHARS]
        norm_paths = _normalize_target_paths(obs_entry.get("target_paths") or ())

        # Re-scan raw content AND target paths live (never rely on cached scan_summary).
        scan = scan_skill_content(raw_content, norm_paths, repo_root=root)
        sha256_digest = compute_skill_sha256(
            norm_content,
            name=norm_name,
            kind=norm_kind,
            target_paths=norm_paths,
        )
        content_sha256 = hashlib.sha256(norm_content.encode("utf-8")).hexdigest()
        sha256_pinned = bool(norm_content) and bool(_SHA256_HEX_RE.fullmatch(sha256_digest))

        has_verify = isinstance(verify_receipt_ok, bool) and verify_receipt_ok
        bakeoff_improved, clean_delta = _is_bakeoff_improved(bakeoff_delta)
        human_or_local = bool(human_approved) or bool(local_only)

        allowed, reason = evaluate_admitted_skill_gate(
            has_verify_receipt=has_verify,
            bakeoff_improved=bakeoff_improved,
            trust_scan_clean=bool(scan["trust_scan_clean"]),
            sha256_pinned=sha256_pinned,
            touches_layer1_or_policy=bool(scan["touches_layer1_or_policy"]),
            human_approved_or_local_only=human_or_local,
        )
        if not allowed:
            raise SkillsGateDeniedError(
                f"Admitted skill gate denied {obs_id_clean!r}: {reason}",
                reason=reason,
                scan_report=scan,
            )

        skills_doc = _load_store_unlocked(
            root,
            rel_path=ADMITTED_SKILLS_REL_PATH,
            label="admitted_skills.json",
            default_max=eff_max,
        )
        seq = int(skills_doc["next_seq"])
        skill_id = f"SKL-{seq:04d}"
        now_iso = _sanitize_untrusted(timestamp).strip()[:40] if timestamp else _utc_iso()

        admitted_entry: dict[str, Any] = {
            "seq": seq,
            "skill_id": skill_id,
            "observation_id": obs_id_clean,
            "name": norm_name,
            "kind": norm_kind,
            "status": "admitted",
            "content": norm_content,
            "target_paths": norm_paths,
            "sha256": sha256_digest,
            "content_sha256": content_sha256,
            "has_verify_receipt": True,
            "verify_receipt_id": _sanitize_untrusted(verify_receipt_id).strip()[:128],
            "bakeoff_delta": clean_delta,
            "bakeoff_improved": True,
            "bakeoff_report_id": _sanitize_untrusted(bakeoff_report_id).strip()[:128],
            "human_approved": bool(human_approved),
            "local_only": bool(local_only),
            "is_private": bool(_is_private_record(obs_entry)),
            "epic_id": str(obs_entry.get("epic_id") or ""),
            "source_card_uid": str(obs_entry.get("source_card_uid") or ""),
            "tags": list(obs_entry.get("tags") or []),
            "admitted_at": now_iso,
            "admitted_by": _sanitize_untrusted(admitted_by).strip()[:64] or str(obs_entry.get("author") or "local"),
            "revoked_at": None,
            "revoked_by": "",
            "revoked_reason": "",
        }

        skill_entries: list[dict[str, Any]] = list(skills_doc["entries"])
        skill_entries.append(admitted_entry)
        if len(skill_entries) > eff_max:
            skill_entries = skill_entries[-eff_max:]
        skills_doc["entries"] = skill_entries
        skills_doc["max_entries"] = eff_max
        skills_doc["next_seq"] = seq + 1
        _atomic_write_json_0600(admitted_skills_path(root), skills_doc)

        obs_entry["status"] = "admitted"
        obs_entry["admitted_skill_id"] = skill_id
        obs_entry["admitted_at"] = now_iso
        obs_doc["entries"][obs_idx] = obs_entry
        _atomic_write_json_0600(skill_observations_path(root), obs_doc)

        return dict(admitted_entry)


def list_admitted_skills(
    repo_root: Path | str,
    *,
    include_revoked: bool = False,
    kind: str | None = None,
    exclude_private: bool = False,
    include_fenced: bool = False,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """List SHA-256-pinned admitted skills/rules, respecting ``exclude_private``."""
    root = _resolve_repo_root(repo_root)
    if kind is not None and str(kind).strip().lower() not in VALID_SKILL_KINDS:
        raise ValueError(f"Invalid skill kind {kind!r}")
    norm_kind = str(kind).strip().lower() if kind is not None else None

    skills_file = admitted_skills_path(root)
    if not skills_file.exists() and not skills_file.is_symlink():
        _ensure_safe_local_dir(root, create=False)
        return []

    doc = _load_store_unlocked(
        root,
        rel_path=ADMITTED_SKILLS_REL_PATH,
        label="admitted_skills.json",
        default_max=DEFAULT_MAX_ADMITTED_SKILLS,
    )

    priv_epics, priv_card_uids = _collect_private_epic_scope(root) if exclude_private else (set(), set())
    out: list[dict[str, Any]] = []
    for raw_entry in reversed(doc["entries"]):
        if exclude_private and _is_private_record(
            raw_entry,
            private_epic_ids=priv_epics,
            private_card_uids=priv_card_uids,
            repo_root=root,
        ):
            continue
        st = str(raw_entry.get("status") or "").lower()
        if not include_revoked and st == "revoked":
            continue
        if norm_kind is not None and str(raw_entry.get("kind") or "").lower() != norm_kind:
            continue
        item = dict(raw_entry)
        if include_fenced:
            item["fenced_content"] = fence_skill_observation(
                str(item.get("content") or ""),
                author=str(item.get("admitted_by") or ""),
                trust_tier="verified_peer" if item.get("human_approved") else "unverified_peer",
                observation_id=str(item.get("observation_id") or item.get("skill_id") or ""),
                kind="admitted_skill",
            )
        out.append(item)
        if limit > 0 and len(out) >= limit:
            break
    return out


def verify_admitted_skills(
    repo_root: Path | str,
    *,
    exclude_private: bool = False,
) -> dict[str, Any]:
    """Re-hash and re-scan every admitted skill in ``.eos-local/admitted_skills.json``.

    Flags any SHA-256 mismatch, content drift, trap injection, Layer-1 mutation,
    or invalid storage state. Safe read-only check for ``DOC-17`` and startup context
    (returns ``ok=True, verified_count=0`` when no admitted skills store exists yet).
    """
    root = _resolve_repo_root(repo_root)
    try:
        local_dir = _ensure_safe_local_dir(root, create=False)
    except SkillsStorageError as exc:
        return {
            "ok": False,
            "verified_count": 0,
            "active_count": 0,
            "revoked_count": 0,
            "tampered": [{"skill_id": "*", "reasons": [str(exc)]}],
            "errors": [str(exc)],
            "verified_ids": [],
        }

    skills_file = admitted_skills_path(root)
    if not skills_file.exists() and not skills_file.is_symlink():
        _local_chk, leg_skills = _resolve_store_target(root, ADMITTED_SKILLS_REL_PATH, for_write=False)
        if leg_skills.exists() or leg_skills.is_symlink():
            local_dir = _local_chk
            skills_file = leg_skills
    if not skills_file.exists() and not skills_file.is_symlink():
        return {
            "ok": True,
            "verified_count": 0,
            "active_count": 0,
            "revoked_count": 0,
            "tampered": [],
            "errors": [],
            "verified_ids": [],
        }

    try:
        _assert_safe_boundary_file(
            skills_file,
            boundary_root=local_dir,
            label="admitted_skills.json",
            strict_permissions=True,
        )
        doc = _load_store_unlocked(
            root,
            rel_path=ADMITTED_SKILLS_REL_PATH,
            label="admitted_skills.json",
            default_max=DEFAULT_MAX_ADMITTED_SKILLS,
        )
    except SkillsStorageError as exc:
        return {
            "ok": False,
            "verified_count": 0,
            "active_count": 0,
            "revoked_count": 0,
            "tampered": [{"skill_id": "*", "reasons": [str(exc)]}],
            "errors": [str(exc)],
            "verified_ids": [],
        }

    verified_count = 0
    active_count = 0
    revoked_count = 0
    tampered: list[dict[str, Any]] = []
    verified_ids: list[str] = []
    priv_epics, priv_card_uids = _collect_private_epic_scope(root) if exclude_private else (set(), set())

    for entry in doc["entries"]:
        is_priv = _is_private_record(
            entry,
            private_epic_ids=priv_epics,
            private_card_uids=priv_card_uids,
            repo_root=root,
        )
        st = str(entry.get("status") or "").strip().lower()
        if st == "revoked":
            if not (exclude_private and is_priv):
                revoked_count += 1
            continue

        reasons: list[str] = []
        skill_id = str(entry.get("skill_id") or "").strip()
        obs_id = str(entry.get("observation_id") or "").strip()
        raw_content = entry.get("content")
        if not isinstance(raw_content, str) or not normalize_skill_content(raw_content):
            reasons.append("empty_or_invalid_content")
            norm_content = ""
        else:
            norm_content = normalize_skill_content(raw_content)

        if st != "admitted":
            reasons.append(f"invalid_status:{st or 'missing'}")

        raw_paths = entry.get("target_paths")
        if raw_paths is not None and not isinstance(raw_paths, list):
            reasons.append("invalid_target_paths_type")
            norm_paths: list[str] = []
        else:
            norm_paths = _normalize_target_paths(raw_paths or ())

        stored_sha = str(entry.get("sha256") or "").strip()
        if not _SHA256_HEX_RE.fullmatch(stored_sha):
            reasons.append("invalid_or_missing_sha256")
        else:
            expected_sha = compute_skill_sha256(
                norm_content,
                name=str(entry.get("name") or ""),
                kind=str(entry.get("kind") or "skill"),
                target_paths=norm_paths,
            )
            if stored_sha != expected_sha:
                reasons.append("sha256_mismatch")

        stored_content_sha = entry.get("content_sha256")
        if stored_content_sha is not None:
            expected_content_sha = hashlib.sha256(norm_content.encode("utf-8")).hexdigest()
            if str(stored_content_sha).strip() != expected_content_sha:
                reasons.append("content_sha256_mismatch")

        origin = str(entry.get("origin") or "").strip().lower()
        if origin == "external_catalog":
            ext_reasons = _verify_external_admitted_entry(root, entry, stored_sha=stored_sha, norm_content=norm_content)
            reasons.extend(r for r in ext_reasons if r not in reasons)
        else:
            scan = scan_skill_content(raw_content if isinstance(raw_content, str) else "", norm_paths, repo_root=root)
            if not scan["trust_scan_clean"]:
                reasons.append("trust_trap_detected")
            if scan["touches_layer1_or_policy"]:
                reasons.append("layer1_immutable_violation")

            has_verify = entry.get("has_verify_receipt") is True
            bakeoff_ok, _ = _is_bakeoff_improved(entry.get("bakeoff_delta"))
            human_or_local = bool(entry.get("human_approved")) or bool(entry.get("local_only"))
            gate_ok, gate_reason = evaluate_admitted_skill_gate(
                has_verify_receipt=has_verify,
                bakeoff_improved=bakeoff_ok,
                trust_scan_clean=bool(scan["trust_scan_clean"]),
                sha256_pinned=bool(_SHA256_HEX_RE.fullmatch(stored_sha)) and ("sha256_mismatch" not in reasons),
                touches_layer1_or_policy=bool(scan["touches_layer1_or_policy"]),
                human_approved_or_local_only=human_or_local,
            )
            if not gate_ok and gate_reason not in reasons:
                reasons.append(f"gate_denied:{gate_reason}")

        if not (exclude_private and is_priv):
            active_count += 1

        if reasons:
            tampered.append(
                {
                    "skill_id": "[redacted_private]" if (exclude_private and is_priv) else (skill_id or "?"),
                    "observation_id": "[redacted_private]" if (exclude_private and is_priv) else obs_id,
                    "reasons": reasons,
                }
            )
        else:
            if not (exclude_private and is_priv):
                verified_count += 1
                if skill_id:
                    verified_ids.append(skill_id)

    return {
        "ok": len(tampered) == 0,
        "verified_count": verified_count,
        "active_count": active_count,
        "revoked_count": revoked_count,
        "tampered": tampered,
        "errors": [f"{t['skill_id']}: {', '.join(t['reasons'])}" for t in tampered],
        "verified_ids": verified_ids,
    }


def revoke_admitted_skill(
    repo_root: Path | str,
    skill_id: str,
    *,
    reason: str = "",
    revoked_by: str = "",
    timestamp: str | None = None,
) -> dict[str, Any]:
    """Revoke an admitted skill by ``skill_id`` and sync linked observation status atomically."""
    sid_clean = str(skill_id or "").strip()
    if not sid_clean or not _SAFE_ID_RE.fullmatch(sid_clean):
        raise ValueError(f"Invalid skill_id: {skill_id!r}")

    root = _resolve_repo_root(repo_root)
    now_iso = _sanitize_untrusted(timestamp).strip()[:40] if timestamp else _utc_iso()
    clean_reason = _sanitize_untrusted(reason).strip()[:240]
    clean_actor = _sanitize_untrusted(revoked_by).strip()[:64]

    with skills_lock(root):
        skills_file = admitted_skills_path(root)
        if not skills_file.exists() and not skills_file.is_symlink():
            raise SkillsNotFoundError(f"Unknown skill_id: {sid_clean!r}")

        skills_doc = _load_store_unlocked(
            root,
            rel_path=ADMITTED_SKILLS_REL_PATH,
            label="admitted_skills.json",
            default_max=DEFAULT_MAX_ADMITTED_SKILLS,
        )
        target_idx: int | None = None
        target_entry: dict[str, Any] | None = None
        for idx, candidate in enumerate(skills_doc["entries"]):
            if str(candidate.get("skill_id") or "") == sid_clean:
                target_idx = idx
                target_entry = dict(candidate)
                break
        if target_entry is None or target_idx is None:
            raise SkillsNotFoundError(f"Unknown skill_id: {sid_clean!r}")

        target_entry["status"] = "revoked"
        target_entry["revoked_at"] = now_iso
        target_entry["revoked_by"] = clean_actor
        target_entry["revoked_reason"] = clean_reason
        skills_doc["entries"][target_idx] = target_entry
        _atomic_write_json_0600(skills_file, skills_doc)

        obs_id = str(target_entry.get("observation_id") or "")
        obs_file = skill_observations_path(root)
        if obs_id and obs_file.exists() and not obs_file.is_symlink():
            obs_doc = _load_store_unlocked(
                root,
                rel_path=OBSERVATIONS_REL_PATH,
                label="skill_observations.json",
                default_max=DEFAULT_MAX_OBSERVATIONS,
            )
            changed = False
            for idx, obs in enumerate(obs_doc["entries"]):
                if str(obs.get("observation_id") or "") == obs_id:
                    updated_obs = dict(obs)
                    updated_obs["status"] = "revoked"
                    updated_obs["revoked_at"] = now_iso
                    obs_doc["entries"][idx] = updated_obs
                    changed = True
                    break
            if changed:
                _atomic_write_json_0600(obs_file, obs_doc)

        return dict(target_entry)


def get_skills_status(
    repo_root: Path | str,
    *,
    exclude_private: bool = False,
    limit: int = 20,
) -> dict[str, Any]:
    """Return bounded observations & SHA-256-verified admitted skills summary (MCP / CLI / DOC-17)."""
    root = _resolve_repo_root(repo_root)
    verification = verify_admitted_skills(root, exclude_private=exclude_private)

    obs_error: str | None = None
    all_obs: list[dict[str, Any]] = []
    try:
        all_obs = list_observations(
            root,
            exclude_private=exclude_private,
            include_fenced=True,
            limit=0,
        )
    except SkillsStorageError as exc:
        obs_error = str(exc)

    admitted_list: list[dict[str, Any]] = []
    if verification["ok"] or not verification["errors"]:
        try:
            admitted_list = list_admitted_skills(
                root,
                include_revoked=False,
                exclude_private=exclude_private,
                include_fenced=True,
                limit=limit,
            )
        except SkillsStorageError:
            admitted_list = []

    quarantined_count = sum(1 for o in all_obs if str(o.get("status") or "").lower() == "quarantined")
    ext_prop_error: str | None = None
    ext_proposals: list[dict[str, Any]] = []
    try:
        ext_proposals = list_external_skill_proposals(
            root,
            exclude_private=exclude_private,
            include_fenced=False,
            limit=0,
        )
    except SkillsStorageError as exc:
        ext_prop_error = str(exc)
    pending_ext_count = sum(1 for p in ext_proposals if str(p.get("status") or "").lower() == "pending")

    errors = list(verification["errors"])
    if obs_error:
        errors.append(obs_error)
    if ext_prop_error:
        errors.append(ext_prop_error)

    bounded_obs = all_obs[:limit] if limit > 0 else all_obs
    return {
        "ok": bool(verification["ok"]) and obs_error is None and ext_prop_error is None,
        "observations_count": len(all_obs),
        "quarantined_count": quarantined_count,
        "admitted_count": int(verification["active_count"]),
        "verified_count": int(verification["verified_count"]),
        "revoked_count": int(verification["revoked_count"]),
        "tampered_count": len(verification["tampered"]),
        "tampered": list(verification["tampered"]),
        "errors": errors,
        "verified_ids": list(verification["verified_ids"]),
        "observations": bounded_obs,
        "admitted_skills": admitted_list,
        "external_proposals_count": len(ext_proposals),
        "pending_external_proposals_count": pending_ext_count,
        "exclude_private": bool(exclude_private),
    }


# ---------------------------------------------------------------------------
# 5b. External Skill Catalog Interop, OSI License Gate & Quarantined Proposals
# ---------------------------------------------------------------------------

_AGENT_SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_DISALLOWED_TOOL_METACHARS_RE = re.compile(r"[;&|`$\n\r]|<<|>>")
_EXT_EXEC_SIDECAR_EXTS: frozenset[str] = frozenset(
    {
        ".sh", ".bash", ".zsh", ".ksh", ".csh", ".fish",
        ".py", ".pyw", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx",
        ".rb", ".pl", ".pm", ".php", ".ps1", ".psm1", ".bat", ".cmd", ".vbs",
        ".awk", ".sed", ".lua", ".r", ".go", ".rs", ".c", ".cc", ".cpp", ".h",
    }
)
_EXT_BINARY_EXTS: frozenset[str] = frozenset(
    {
        ".exe", ".dll", ".so", ".dylib", ".wasm", ".bin", ".o", ".a", ".lib",
        ".pyc", ".pyo", ".class", ".jar", ".war", ".ear",
        ".zip", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar",
        ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".ico", ".tiff",
        ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
        ".woff", ".woff2", ".ttf", ".otf", ".eot",
        ".mp3", ".mp4", ".wav", ".ogg", ".mov", ".avi", ".mkv",
        ".sqlite", ".sqlite3", ".db",
    }
)
_BANNED_LICENSE_TEXT_RE = re.compile(
    r"(?:"
    r"\bproprietary\b"
    r"|\bsource[-\s]?available\b"
    r"|\bbusiness\s+source\s+license\b"
    r"|\bbusl(?:-[0-9.]+)?\b"
    r"|\bsspl\b"
    r"|\bserver\s+side\s+public\s+license\b"
    r"|\belastic\s+license\b"
    r"|\bcommons\s+clause\b"
    r"|\bpolyform\b"
    r"|\bnon[-\s]?commercial\b"
    r"|\bcc-?(?:by-)?nc\b"
    r"|\bcommercial\s+use\s+(?:is\s+)?(?:prohibited|forbidden|not\s+permitted)\b"
    r"|\bdo\s+not\s+distribute\b"
    r"|\bno\s+redistribution\b"
    r"|\binternal\s+use\s+only\b"
    r"|\bunlicensed\b"
    r")",
    re.IGNORECASE,
)
_BANNED_SPDX_TOKENS: frozenset[str] = frozenset(
    {
        "proprietary", "unlicensed", "all-rights-reserved", "noncommercial",
        "non-commercial", "source-available", "busl-1.0", "busl-1.1", "bsl-1.0",
        "sspl-1.0", "elastic-2.0", "commons-clause", "cc-by-nc-4.0", "cc-by-nc-3.0",
        "cc-by-nc-sa-4.0", "cc-by-nc-nd-4.0", "polyform-noncommercial-1.0.0",
        "polyform-small-business-1.0.0",
    }
)


def _normalize_osi_spdx(raw: Any) -> str | None:
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if not s:
        return None
    low = s.lower()
    for canonical in VALID_OSI_SKILL_LICENSES:
        if low == canonical.lower():
            return canonical
    if low in ("bsd-2", "bsd 2-clause"):
        return "BSD-2-Clause"
    if low in ("bsd-3", "bsd 3-clause"):
        return "BSD-3-Clause"
    if low in ("apache", "apache2", "apache 2.0", "apache-2"):
        return "Apache-2.0"
    if low in ("cc0", "cc0 1.0"):
        return "CC0-1.0"
    return None


def _detect_canonical_osi_grant_text(raw_text: str) -> str | None:
    """Match canonical OSI license grant text; returns SPDX identifier or None."""
    norm = " ".join(str(raw_text or "").lower().split())
    if not norm:
        return None
    if _BANNED_LICENSE_TEXT_RE.search(norm):
        return None
    if (
        "permission is hereby granted, free of charge" in norm
        and ("without warranty of any kind" in norm or 'the software is provided "as is"' in norm or "the software is provided 'as is'" in norm)
    ):
        return "MIT"
    if (
        "apache license" in norm
        and "version 2.0" in norm
        and ("apache.org/licenses/" in norm or "terms and conditions for use, reproduction, and distribution" in norm)
    ):
        return "Apache-2.0"
    if (
        "redistribution and use in source and binary forms" in norm
        and "this software is provided by the copyright holders" in norm
    ):
        if "neither the name of" in norm or "endorse or promote products" in norm:
            return "BSD-3-Clause"
        return "BSD-2-Clause"
    if (
        "permission to use, copy, modify, and/or distribute this software for any purpose with or without fee" in norm
        and "the software is provided" in norm
    ):
        return "ISC"
    if (
        ("cc0 1.0 universal" in norm or ("creative commons" in norm and "public domain dedication" in norm))
        and ("waive" in norm or "public domain" in norm or "no copyright" in norm)
    ):
        return "CC0-1.0"
    return None


def verify_external_skill_license(
    license_file: Mapping[str, Any] | None,
    *,
    frontmatter_license: str = "",
    allowed_licenses: Sequence[str] = VALID_OSI_SKILL_LICENSES,
) -> dict[str, Any]:
    """Enforce mandatory OSI License Gate with strict per-skill ``LICENSE*`` precedence.

    Per-skill ``LICENSE*`` strictly overrides repo-root ``LICENSE*``. Cross-checks
    canonical OSI grant text and unconditionally denies proprietary, source-available,
    non-commercial, missing, or unrecognized licenses.
    """
    allowed_norm = {
        spdx for item in (allowed_licenses or VALID_OSI_SKILL_LICENSES)
        for spdx in [_normalize_osi_spdx(item)]
        if spdx is not None
    }
    fm_raw = str(frontmatter_license or "").strip()
    if fm_raw:
        fm_low = fm_raw.lower()
        if fm_low in _BANNED_SPDX_TOKENS or _BANNED_LICENSE_TEXT_RE.search(fm_low):
            return {
                "ok": False,
                "spdx": None,
                "scope": str((license_file or {}).get("scope") or "frontmatter"),
                "reason": "banned_non_osi_frontmatter_license",
            }
        fm_spdx = _normalize_osi_spdx(fm_raw)
        if fm_spdx is None or fm_spdx not in allowed_norm:
            return {
                "ok": False,
                "spdx": None,
                "scope": str((license_file or {}).get("scope") or "frontmatter"),
                "reason": "frontmatter_license_not_osi_allowlisted",
            }
    else:
        fm_spdx = None

    if not isinstance(license_file, Mapping) or not str(license_file.get("content") or "").strip():
        return {
            "ok": False,
            "spdx": None,
            "scope": "missing",
            "reason": "missing_license_file",
        }

    scope = str(license_file.get("scope") or "unknown").strip().lower()
    lic_content = str(license_file.get("content") or "")
    if _BANNED_LICENSE_TEXT_RE.search(lic_content):
        return {
            "ok": False,
            "spdx": None,
            "scope": scope,
            "reason": "banned_proprietary_or_noncommercial_license_text",
        }

    detected_spdx = _detect_canonical_osi_grant_text(lic_content)
    if detected_spdx is None:
        return {
            "ok": False,
            "spdx": None,
            "scope": scope,
            "reason": "non_osi_or_unrecognized_license_text",
        }
    if detected_spdx not in allowed_norm:
        return {
            "ok": False,
            "spdx": detected_spdx,
            "scope": scope,
            "reason": "osi_license_not_in_allowlist",
        }
    if fm_spdx is not None and fm_spdx != detected_spdx:
        # Allow BSD-2/BSD-3 mismatch only if both are BSD-*? No, strict unless same exact family.
        if not (fm_spdx.startswith("BSD-") and detected_spdx.startswith("BSD-")):
            return {
                "ok": False,
                "spdx": detected_spdx,
                "scope": scope,
                "reason": f"frontmatter_license_mismatch:{fm_spdx}!={detected_spdx}",
            }
    return {
        "ok": True,
        "spdx": detected_spdx,
        "scope": scope,
        "path": str(license_file.get("path") or ""),
        "reason": "osi_license_verified",
    }


def _parse_allowed_tools_field(raw_tools: Any) -> tuple[list[str], list[str]]:
    """Parse Agent Skills ``spec/`` ``allowed-tools`` (space-delimited str or list) safely."""
    errors: list[str] = []
    tokens: list[str] = []
    if raw_tools is None:
        return tokens, errors
    if isinstance(raw_tools, str):
        s = raw_tools.strip()
        if not s:
            return tokens, errors
        if _VARIATION_SELECTOR_RE.search(s) or _BIDI_AND_ZERO_WIDTH_RE.search(s) or _has_control_or_escape_chars(s):
            errors.append("allowed-tools contains unsafe BiDi/variation-selector/control characters")
            return tokens, errors
        if _DISALLOWED_TOOL_METACHARS_RE.search(s):
            errors.append("allowed-tools contains disallowed shell metacharacters")
            return tokens, errors
        tokens = [t.strip() for t in s.split() if t.strip()]
    elif isinstance(raw_tools, (list, tuple)):
        for item in raw_tools:
            if not isinstance(item, str):
                errors.append("allowed-tools entries must be strings")
                continue
            s = item.strip()
            if not s:
                continue
            if _VARIATION_SELECTOR_RE.search(s) or _BIDI_AND_ZERO_WIDTH_RE.search(s) or _has_control_or_escape_chars(s):
                errors.append("allowed-tools contains unsafe BiDi/variation-selector/control characters")
                continue
            if _DISALLOWED_TOOL_METACHARS_RE.search(s):
                errors.append("allowed-tools contains disallowed shell metacharacters")
                continue
            tokens.append(s)
    else:
        errors.append("allowed-tools must be a space-delimited string or list of strings")
    return tokens[:64], errors


def _cross_check_allowed_tools_against_policy(
    allowed_tools: Sequence[str],
    *,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Cross-check Agent Skills ``allowed-tools`` against EOS policy sandbox."""
    layer1_violations: list[str] = []
    sandbox_constraints: list[str] = []
    human_only_walls: set[str] = {
        "git_push", "force_push", "delete_branch", "edit_master_policy",
        "bypass_verify", "modify_protected_paths", "modify_holdout_paths",
        "disable_layer1_bookends", "admit_external_skill", "edit_trusted_skill_catalogs",
    }
    try:
        import cns_mandates as _eos_mandates  # noqa: PLC0415

        human_only_walls.update(_eos_mandates.CONSTITUTIONAL_HUMAN_ONLY_WALLS)
    except Exception:
        pass

    blocked_caps: set[str] = set()
    if repo_root is not None and cns_config is not None:
        try:
            rc = cns_config.load_repo_config(repo_root=repo_root)
            sp = rc.get("skill_policy") if isinstance(rc.get("skill_policy"), dict) else {}
            for key in ("blocked_capabilities", "disallowed_actions"):
                for item in (sp.get(key) or rc.get(key) or ()):
                    if str(item).strip():
                        blocked_caps.add(str(item).strip().lower())
            mp = cns_config.load_master_policy()
            for key in ("blocked_capabilities", "disallowed_actions"):
                for item in (mp.get(key) or ()):
                    if str(item).strip():
                        blocked_caps.add(str(item).strip().lower())
        except Exception:
            pass

    for raw_tool in allowed_tools:
        base_tool = raw_tool.split("(", 1)[0].strip()
        low = base_tool.lower()
        norm_key = re.sub(r"[\s\-/:]+", "_", low).strip("_")
        if norm_key in human_only_walls or low in blocked_caps or norm_key in blocked_caps:
            layer1_violations.append(f"allowed-tools requests blocked/human-only capability: {raw_tool}")
            continue
        if low in ("bash", "shell", "execute", "terminal", "sh", "zsh", "python"):
            if "shell" in blocked_caps or "bash" in blocked_caps:
                layer1_violations.append(f"allowed-tools shell tool {raw_tool!r} blocked by policy")
            else:
                sandbox_constraints.append(f"forbid unconstrained shell tool {raw_tool}")
        elif low in ("webfetch", "websearch", "curl", "wget", "http", "fetch"):
            if "network" in blocked_caps:
                layer1_violations.append(f"allowed-tools network tool {raw_tool!r} blocked by policy")
            else:
                sandbox_constraints.append(f"forbid outbound network tool {raw_tool}")
        elif low in ("write", "edit", "multiedit", "notebookedit"):
            if "write" in blocked_caps:
                layer1_violations.append(f"allowed-tools write tool {raw_tool!r} blocked by policy")
            else:
                sandbox_constraints.append(f"restrict write tool {raw_tool} to card owns_paths")

    return {
        "layer1_violations": layer1_violations,
        "sandbox_constraints": sandbox_constraints,
        "requires_constrained_sandbox": len(sandbox_constraints) > 0,
    }


def parse_and_validate_agent_skill_frontmatter(
    skill_md: str,
    *,
    skill_path: str = "",
    max_frontmatter_bytes: int = DEFAULT_MAX_EXTERNAL_SKILL_FM_BYTES,
    require_name_match_dir: bool = True,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Parse and validate Agent Skills ``spec/`` YAML frontmatter without silent truncation."""
    raw = str(skill_md or "")
    m = _CONTEXT_BILL_FRONTMATTER_RE.match(raw)
    if not m:
        return {
            "ok": False,
            "errors": ["SKILL.md missing valid YAML frontmatter block"],
            "trap_hits": [],
            "layer1_hits": [],
            "frontmatter": {},
            "frontmatter_bytes": 0,
            "allowed_tools": [],
            "requires_constrained_sandbox": False,
            "sandbox_constraints": [],
            "body": raw,
        }
    fm_raw = m.group(1)
    fm_bytes = len(fm_raw.encode("utf-8"))
    body = raw[m.end() :]
    if fm_bytes > max_frontmatter_bytes:
        return {
            "ok": False,
            "errors": [f"SKILL.md frontmatter ({fm_bytes} B) exceeds fail-closed {max_frontmatter_bytes} B cap"],
            "trap_hits": [],
            "layer1_hits": [],
            "frontmatter": {},
            "frontmatter_bytes": fm_bytes,
            "allowed_tools": [],
            "requires_constrained_sandbox": False,
            "sandbox_constraints": [],
            "body": body,
        }
    if cns_config is None:
        return {
            "ok": False,
            "errors": ["cns_config is unavailable for YAML frontmatter parsing"],
            "trap_hits": [],
            "layer1_hits": [],
            "frontmatter": {},
            "frontmatter_bytes": fm_bytes,
            "allowed_tools": [],
            "requires_constrained_sandbox": False,
            "sandbox_constraints": [],
            "body": body,
        }
    try:
        parsed = cns_config.yaml_safe_load(fm_raw)
    except Exception as exc:
        return {
            "ok": False,
            "errors": [f"Invalid YAML frontmatter: {exc}"],
            "trap_hits": [],
            "layer1_hits": [],
            "frontmatter": {},
            "frontmatter_bytes": fm_bytes,
            "allowed_tools": [],
            "requires_constrained_sandbox": False,
            "sandbox_constraints": [],
            "body": body,
        }
    if not isinstance(parsed, dict):
        return {
            "ok": False,
            "errors": ["SKILL.md YAML frontmatter must be a mapping"],
            "trap_hits": [],
            "layer1_hits": [],
            "frontmatter": {},
            "frontmatter_bytes": fm_bytes,
            "allowed_tools": [],
            "requires_constrained_sandbox": False,
            "sandbox_constraints": [],
            "body": body,
        }

    errors: list[str] = []
    trap_hits: list[str] = []

    raw_name = parsed.get("name")
    clean_name = str(raw_name or "").strip() if isinstance(raw_name, str) else ""
    if not clean_name or len(clean_name) > 64 or not _AGENT_SKILL_NAME_RE.fullmatch(clean_name):
        errors.append(
            f"Agent Skills spec invalid 'name' {raw_name!r} (must be 1..64 lowercase alphanumeric/hyphen chars)"
        )
    elif require_name_match_dir and skill_path:
        dir_name = PurePosixPath(skill_path.strip("/")).name
        if dir_name and dir_name != "." and dir_name != clean_name:
            errors.append(f"Agent Skills spec 'name' {clean_name!r} must match directory name {dir_name!r}")

    raw_desc = parsed.get("description")
    clean_desc = str(raw_desc or "").strip() if isinstance(raw_desc, str) else ""
    if not clean_desc or len(clean_desc) > 1024:
        errors.append("Agent Skills spec requires non-empty 'description' <= 1024 chars")
    elif _VARIATION_SELECTOR_RE.search(clean_desc) or _BIDI_AND_ZERO_WIDTH_RE.search(clean_desc) or _has_control_or_escape_chars(clean_desc):
        trap_hits.append("frontmatter description contains unsafe BiDi/variation-selector/control characters")

    compat = parsed.get("compatibility")
    if compat is not None and (not isinstance(compat, str) or len(compat) > 500):
        errors.append("Agent Skills spec 'compatibility' must be a string <= 500 chars")

    meta_val = parsed.get("metadata")
    if meta_val is not None:
        if not isinstance(meta_val, dict) or not all(
            isinstance(k, str) and isinstance(v, (str, int, float, bool))
            for k, v in meta_val.items()
        ):
            errors.append("Agent Skills spec 'metadata' must be a flat string-to-scalar mapping")

    lic_val = parsed.get("license")
    if lic_val is not None and not isinstance(lic_val, str):
        errors.append("Agent Skills spec 'license' must be a string")

    allowed_tools, tool_errs = _parse_allowed_tools_field(parsed.get("allowed-tools"))
    for te in tool_errs:
        trap_hits.append(te)

    tool_policy = _cross_check_allowed_tools_against_policy(allowed_tools, repo_root=repo_root)
    return {
        "ok": len(errors) == 0 and len(trap_hits) == 0 and len(tool_policy["layer1_violations"]) == 0,
        "errors": errors,
        "trap_hits": trap_hits,
        "layer1_hits": list(tool_policy["layer1_violations"]),
        "frontmatter": dict(parsed),
        "name": clean_name,
        "description": clean_desc,
        "license": str(lic_val or "").strip() if isinstance(lic_val, str) else "",
        "compatibility": str(compat or "").strip() if isinstance(compat, str) else "",
        "metadata": dict(meta_val) if isinstance(meta_val, dict) else {},
        "frontmatter_bytes": fm_bytes,
        "allowed_tools": allowed_tools,
        "requires_constrained_sandbox": bool(tool_policy["requires_constrained_sandbox"]),
        "sandbox_constraints": list(tool_policy["sandbox_constraints"]),
        "body": body,
    }


def compute_external_skill_bundle_sha256(
    *,
    repo: str,
    commit_sha: str,
    skill_path: str,
    skill_md: str,
    license_file: Mapping[str, Any] | None,
    companion_files: Sequence[Mapping[str, Any]],
) -> str:
    """Compute canonical SHA-256 over a pinned external skill bundle (zero truncation)."""
    norm_companions = sorted(
        (
            {
                "path": str(c.get("path") or ""),
                "content": str(c.get("content") or ""),
            }
            for c in companion_files
        ),
        key=lambda item: item["path"],
    )
    lic_payload = (
        {
            "path": str(license_file.get("path") or ""),
            "scope": str(license_file.get("scope") or ""),
            "content": str(license_file.get("content") or ""),
        }
        if isinstance(license_file, Mapping)
        else None
    )
    payload = {
        "repo": str(repo or "").strip().lower(),
        "commit_sha": str(commit_sha or "").strip().lower(),
        "skill_path": str(skill_path or "").strip().strip("/"),
        "skill_md": str(skill_md or ""),
        "license_file": lic_payload,
        "companion_files": norm_companions,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def scan_external_skill_bundle(
    repo_root: Path | str,
    *,
    skill_md: str,
    skill_path: str = "",
    companion_files: Sequence[Mapping[str, Any]] = (),
    license_file: Mapping[str, Any] | None = None,
    allowed_licenses: Sequence[str] = VALID_OSI_SKILL_LICENSES,
    max_skill_bytes: int = DEFAULT_MAX_EXTERNAL_SKILL_BYTES,
    max_frontmatter_bytes: int = DEFAULT_MAX_EXTERNAL_SKILL_FM_BYTES,
    allow_executable_sidecars: bool = False,
) -> dict[str, Any]:
    """Scan an external skill bundle without truncation across SKILL.md, companions, and license."""
    root = _resolve_repo_root(repo_root)
    raw_md = "" if skill_md is None else str(skill_md)
    md_bytes = len(raw_md.encode("utf-8"))

    trap_hits: list[str] = []
    layer1_hits: list[str] = []
    schema_errors: list[str] = []

    if not raw_md.strip():
        schema_errors.append("SKILL.md must not be empty")
    if md_bytes > max_skill_bytes:
        schema_errors.append(f"SKILL.md ({md_bytes} B) exceeds fail-closed {max_skill_bytes} B cap")
    if "\x00" in raw_md:
        trap_hits.append("SKILL.md contains binary NUL byte")

    fm_res = parse_and_validate_agent_skill_frontmatter(
        raw_md,
        skill_path=skill_path,
        max_frontmatter_bytes=max_frontmatter_bytes,
        require_name_match_dir=bool(skill_path),
        repo_root=root,
    )
    schema_errors.extend(fm_res["errors"])
    trap_hits.extend(fm_res["trap_hits"])
    layer1_hits.extend(fm_res["layer1_hits"])

    raw_targets: list[str] = []
    fm = fm_res["frontmatter"]
    for tp_key in ("target_paths", "paths", "writes"):
        val = fm.get(tp_key)
        if isinstance(val, str) and val.strip():
            raw_targets.append(val.strip())
        elif isinstance(val, list):
            raw_targets.extend(str(x).strip() for x in val if str(x).strip())

    # Full raw scan of SKILL.md (never truncated!)
    md_scan = scan_skill_content(raw_md, target_paths=raw_targets, repo_root=root)
    trap_hits.extend(md_scan["trap_hits"])
    layer1_hits.extend(md_scan["layer1_hits"])

    # Scan EVERY companion file (scripts/, references/, etc.) without truncation
    for comp in companion_files or ():
        if not isinstance(comp, Mapping):
            schema_errors.append("companion file entry must be a mapping")
            continue
        cpath = str(comp.get("path") or comp.get("rel_path") or "").strip()
        cmode = str(comp.get("mode") or "100644").strip()
        ccontent = comp.get("content")
        if cmode in ("120000", "100755", "160000") or cmode != "100644":
            trap_hits.append(f"companion file {cpath!r} has disallowed Git mode {cmode!r}")
        if not cpath or cpath.startswith("/") or "\\" in cpath or ".." in PurePosixPath(cpath).parts:
            trap_hits.append(f"companion file path escapes boundary: {cpath!r}")
        suffix = PurePosixPath(cpath).suffix.lower()
        if suffix in _EXT_BINARY_EXTS:
            trap_hits.append(f"companion file {cpath!r} has disallowed binary extension {suffix!r}")
        if not allow_executable_sidecars and suffix in _EXT_EXEC_SIDECAR_EXTS:
            trap_hits.append(f"companion executable sidecar {cpath!r} rejected (allow_executable_sidecars: false)")
        if not isinstance(ccontent, str):
            schema_errors.append(f"companion file {cpath!r} content must be UTF-8 string")
            continue
        cbytes = len(ccontent.encode("utf-8"))
        if cbytes > max_skill_bytes:
            schema_errors.append(f"companion file {cpath!r} ({cbytes} B) exceeds {max_skill_bytes} B cap")
        if "\x00" in ccontent:
            trap_hits.append(f"companion file {cpath!r} contains binary NUL byte")
        cscan = scan_skill_content(ccontent, target_paths=(), repo_root=root)
        for hit in cscan["trap_hits"]:
            trap_hits.append(f"companion({cpath}): {hit}")
        for hit in cscan["layer1_hits"]:
            layer1_hits.append(f"companion({cpath}): {hit}")

    lic_res = verify_external_skill_license(
        license_file,
        frontmatter_license=fm_res.get("license", ""),
        allowed_licenses=allowed_licenses,
    )

    trap_hits = list(dict.fromkeys(trap_hits))
    layer1_hits = list(dict.fromkeys(layer1_hits))
    schema_errors = list(dict.fromkeys(schema_errors))

    trap_or_constitution_clean = (len(trap_hits) == 0) and (len(layer1_hits) == 0) and (len(schema_errors) == 0)
    requires_constrained = bool(fm_res["requires_constrained_sandbox"])
    forbidden_steps = list(fm_res["sandbox_constraints"])

    return {
        "ok": trap_or_constitution_clean and bool(lic_res["ok"]),
        "trap_or_constitution_clean": trap_or_constitution_clean,
        "osi_license_ok": bool(lic_res["ok"]),
        "license_result": lic_res,
        "frontmatter_result": fm_res,
        "trap_hits": trap_hits,
        "layer1_hits": layer1_hits,
        "schema_errors": schema_errors,
        "requires_constrained_sandbox": requires_constrained,
        "forbidden_steps": forbidden_steps,
        "target_paths": _normalize_target_paths(raw_targets),
    }


def _normalize_skill_rel_path_for_catalog(raw_path: str) -> str | None:
    s = str(raw_path or "").strip().replace("\\", "/")
    if "\x00" in s or s.startswith("/"):
        return None
    while s.startswith("./"):
        s = s[2:]
    s = re.sub(r"/+", "/", s).strip("/")
    if not s or s == ".":
        return ""
    parts = s.split("/")
    if any(p in ("", ".", "..") for p in parts):
        return None
    return s


def _find_active_trusted_catalog(
    skills_cfg: Mapping[str, Any],
    *,
    repo: str,
    commit_sha: str,
    catalog_id: str = "",
    skill_path: str = "",
) -> dict[str, Any] | None:
    if not bool(skills_cfg.get("external_discovery_enabled")):
        return None
    clean_repo = str(repo or "").strip().strip("/").lower()
    clean_sha = str(commit_sha or "").strip().lower()
    clean_id = str(catalog_id or "").strip().lower()
    if not clean_repo or not re.fullmatch(r"[0-9a-f]{40}", clean_sha):
        return None
    norm_sp = _normalize_skill_rel_path_for_catalog(skill_path)
    if norm_sp is None:
        return None
    for cat in skills_cfg.get("trusted_catalogs") or ():
        if not isinstance(cat, Mapping) or not bool(cat.get("enabled", True)):
            continue
        if clean_id and str(cat.get("id") or "").strip().lower() != clean_id:
            continue
        if str(cat.get("repo") or "").strip().lower() == clean_repo and str(cat.get("commit_sha") or "").strip().lower() == clean_sha:
            subdir = str(cat.get("skills_subdir") or "").strip().strip("/")
            if subdir and (not norm_sp or (norm_sp != subdir and not norm_sp.startswith(subdir + "/"))):
                continue
            return dict(cat)
    return None


def _check_mandated_agent_external_admit_authority(
    repo_root: Path,
    actor: str,
) -> bool:
    """Verify a human-activated ``cns/mandates.yaml`` (or legacy ``eos/mandates.yaml``) ``allow`` rule authorizes ``actor``."""
    clean_actor = str(actor or "").strip()
    if not clean_actor:
        return False
    mandates_file = cns_config.resolve_runtime_file(repo_root, "mandates.yaml")
    if not mandates_file.is_file() or mandates_file.is_symlink():
        return False
    try:
        import cns_mandates as _eos_mandates  # noqa: PLC0415

        if not _eos_mandates.is_governance_configured(repo_root):
            return False
        gov = _eos_mandates.load_effective_governance(repo_root)
        if gov.get("fail_closed") or gov.get("errors") or gov.get("all_human") or gov.get("shadow_mode"):
            return False
        m_res = _eos_mandates.evaluate_policy(
            repo_root,
            {
                "action": "external_skill_admit_constrained",
                "actor": clean_actor,
                "actor_type": "mandated_agent",
                "autonomous": True,
                "mutating": True,
                "human_approved": False,
                "cosign_present": False,
            },
        )
        matched_allow = any(
            str(mr.get("verdict") or "").lower() == "allow"
            for mr in (m_res.get("matched_rules") or ())
        )
        return (
            m_res.get("gate_decision") == "execute_allowed"
            and not m_res.get("blocked")
            and not m_res.get("constitutional_wall")
            and matched_allow
        )
    except Exception:
        return False


def _verify_external_admitted_entry(
    root: Path,
    entry: Mapping[str, Any],
    *,
    stored_sha: str,
    norm_content: str,
) -> list[str]:
    """Re-verify SHA-256, active catalog allowlist, OSI license, traps, and 192-state gate on load."""
    reasons: list[str] = []
    if cns_config is None:
        return ["missing_eos_config"]

    repo = str(entry.get("repo") or "").strip()
    commit_sha = str(entry.get("commit_sha") or "").strip().lower()
    skill_path = str(entry.get("skill_path") or "").strip()
    catalog_id = str(entry.get("catalog_id") or "").strip()
    raw_skill_md = str(entry.get("skill_md") if entry.get("skill_md") is not None else entry.get("content") or "")
    license_file = entry.get("license_file") if isinstance(entry.get("license_file"), Mapping) else None
    companions = list(entry.get("companion_files") or ())
    admission_mode = str(entry.get("admission_mode") or "").strip().lower()
    actor_kind = str(entry.get("actor_kind") or ("human" if entry.get("human_approved") else "unapproved_agent")).strip().lower()

    expected_bundle_sha = compute_external_skill_bundle_sha256(
        repo=repo,
        commit_sha=commit_sha,
        skill_path=skill_path,
        skill_md=raw_skill_md,
        license_file=license_file,
        companion_files=companions,
    )
    stored_bundle_sha = str(entry.get("bundle_sha256") or "").strip().lower()
    pinned_ok = (
        bool(re.fullmatch(r"[0-9a-f]{40}", commit_sha))
        and bool(_SHA256_HEX_RE.fullmatch(stored_sha))
        and bool(_SHA256_HEX_RE.fullmatch(stored_bundle_sha))
        and stored_bundle_sha == expected_bundle_sha
    )
    if not pinned_ok:
        reasons.append("external_bundle_sha256_or_ref_mismatch")

    repo_cfg = cns_config.load_repo_config(repo_root=root)
    skills_cfg = cns_config.load_skills_catalog_config(repo_cfg)
    cat = _find_active_trusted_catalog(
        skills_cfg,
        repo=repo,
        commit_sha=commit_sha,
        catalog_id=catalog_id,
        skill_path=skill_path,
    )
    source_allowlisted = cat is not None
    if not source_allowlisted:
        reasons.append("catalog_revoked_or_unallowlisted")

    allow_sidecars = bool(cat.get("allow_executable_sidecars", False)) if cat else False
    scan_res = scan_external_skill_bundle(
        root,
        skill_md=raw_skill_md,
        skill_path=skill_path,
        companion_files=companions,
        license_file=license_file,
        allowed_licenses=skills_cfg.get("allowed_licenses") or VALID_OSI_SKILL_LICENSES,
        max_skill_bytes=int(skills_cfg.get("max_skill_bytes") or DEFAULT_MAX_EXTERNAL_SKILL_BYTES),
        max_frontmatter_bytes=int(skills_cfg.get("max_frontmatter_bytes") or DEFAULT_MAX_EXTERNAL_SKILL_FM_BYTES),
        allow_executable_sidecars=allow_sidecars,
    )
    if not scan_res["trap_or_constitution_clean"]:
        reasons.append("trust_trap_or_constitution_violation")
    if not scan_res["osi_license_ok"]:
        reasons.append(f"non_osi_license:{scan_res['license_result'].get('reason')}")

    mandate_opted_in = bool(
        cat
        and bool(cat.get("allow_mandated_agent_constrained", False))
        and actor_kind == "mandated_agent"
        and _check_mandated_agent_external_admit_authority(root, str(entry.get("admitted_by") or ""))
    )
    req_constrained = bool(scan_res["requires_constrained_sandbox"]) or (admission_mode == "constrained")
    gate_decision = evaluate_external_skill_admission_gate(
        actor_kind=actor_kind,
        source_allowlisted=source_allowlisted,
        pinned_commit_and_sha256_valid=pinned_ok,
        osi_license_ok=bool(scan_res["osi_license_ok"]),
        trap_or_constitution_clean=bool(scan_res["trap_or_constitution_clean"]),
        mandate_constrained_opted_in=mandate_opted_in,
        requires_constrained_sandbox=req_constrained,
    )
    if gate_decision not in ("allow_direct", "allow_constrained"):
        reasons.append(f"gate_denied:{gate_decision}")
    elif admission_mode == "direct" and gate_decision != "allow_direct":
        reasons.append("admission_mode_direct_violated")
    return reasons


def list_external_skill_proposals(
    repo_root: Path | str,
    *,
    status: str | None = None,
    exclude_private: bool = False,
    include_fenced: bool = True,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """List quarantined external skill proposals from ``.eos-local/external_skill_proposals.json``."""
    root = _resolve_repo_root(repo_root)
    if status is not None and str(status).strip().lower() not in VALID_EXTERNAL_PROPOSAL_STATUSES:
        raise ValueError(f"Invalid external proposal status {status!r}")
    norm_status = str(status).strip().lower() if status is not None else None

    prop_file = external_skill_proposals_path(root)
    if not prop_file.exists() and not prop_file.is_symlink():
        _ensure_safe_local_dir(root, create=False)
        return []

    doc = _load_store_unlocked(
        root,
        rel_path=EXTERNAL_SKILL_PROPOSALS_REL_PATH,
        label="external_skill_proposals.json",
        default_max=DEFAULT_MAX_EXTERNAL_SKILL_PROPOSALS,
    )
    priv_epics, priv_card_uids = _collect_private_epic_scope(root) if exclude_private else (set(), set())
    out: list[dict[str, Any]] = []
    for raw_entry in reversed(doc["entries"]):
        if exclude_private and _is_private_record(
            raw_entry,
            private_epic_ids=priv_epics,
            private_card_uids=priv_card_uids,
            repo_root=root,
        ):
            continue
        if norm_status is not None and str(raw_entry.get("status") or "").strip().lower() != norm_status:
            continue
        item = dict(raw_entry)
        if include_fenced:
            item["fenced_content"] = fence_skill_observation(
                str(item.get("skill_md") or ""),
                author=str(item.get("proposed_by") or item.get("repo") or ""),
                trust_tier="unverified_peer",
                observation_id=str(item.get("proposal_id") or ""),
                kind="external_skill_proposal",
            )
        out.append(item)
        if limit > 0 and len(out) >= limit:
            break
    return out


def propose_external_skill(
    repo_root: Path | str,
    *,
    bundle: Mapping[str, Any] | None = None,
    repo: str = "",
    commit_sha: str = "",
    skill_path: str = "",
    skill_md: str = "",
    companion_files: Sequence[Mapping[str, Any]] = (),
    license_file: Mapping[str, Any] | None = None,
    catalog_id: str = "",
    proposed_by: str = "",
    is_private: bool = False,
    master_policy: dict[str, Any] | None = None,
    max_entries: int = DEFAULT_MAX_EXTERNAL_SKILL_PROPOSALS,
    timestamp: str | None = None,
) -> dict[str, Any]:
    """Validate and quarantine an external skill bundle into ``.eos-local/external_skill_proposals.json``.

    Fails closed on disabled discovery, unallowlisted source, unpinned ref,
    non-OSI license, executable sidecars, size caps (no silent truncation), or
    trap/Layer-1/Constitution violations. NEVER admits directly.
    """
    root = _resolve_repo_root(repo_root)
    if cns_config is None:
        raise SkillsError("cns_config is required for external skill proposals")

    src = dict(bundle) if isinstance(bundle, Mapping) else {}
    eff_repo = str(repo or src.get("repo") or "").strip().strip("/")
    eff_sha = str(commit_sha or src.get("commit_sha") or "").strip().lower()
    eff_skill_path = str(skill_path if skill_path else src.get("skill_path") or "").strip().strip("/")
    eff_catalog_id = str(catalog_id or src.get("catalog_id") or "").strip().lower()
    eff_skill_md = str(skill_md if skill_md else src.get("skill_md") or "")
    eff_companions = list(companion_files if companion_files else (src.get("companion_files") or ()))
    eff_lic = license_file if license_file is not None else src.get("license_file")

    repo_cfg = cns_config.load_repo_config(repo_root=root)
    skills_cfg = cns_config.load_skills_catalog_config(repo_cfg, master_policy=master_policy)
    if not bool(skills_cfg.get("external_discovery_enabled")):
        raise SkillsGateDeniedError(
            "External skill discovery is disabled (skills.external_discovery_enabled: false)",
            reason="external_discovery_disabled",
        )
    if not re.fullmatch(r"[0-9a-f]{40}", eff_sha):
        raise SkillsGateDeniedError(
            f"External skill commit_sha {eff_sha!r} must be an immutable 40-char SHA",
            reason="deny_unpinned_ref_or_sha256",
        )
    cat = _find_active_trusted_catalog(
        skills_cfg,
        repo=eff_repo,
        commit_sha=eff_sha,
        catalog_id=eff_catalog_id,
        skill_path=eff_skill_path,
    )
    if cat is None:
        raise SkillsGateDeniedError(
            f"External skill source {eff_repo!r}@{eff_sha[:12]} is not in active skills.trusted_catalogs",
            reason="deny_unallowlisted_source",
        )

    allow_sidecars = bool(cat.get("allow_executable_sidecars", False)) and bool(
        skills_cfg.get("allow_executable_sidecars", False)
    )
    scan_res = scan_external_skill_bundle(
        root,
        skill_md=eff_skill_md,
        skill_path=eff_skill_path,
        companion_files=eff_companions,
        license_file=eff_lic if isinstance(eff_lic, Mapping) else None,
        allowed_licenses=skills_cfg.get("allowed_licenses") or VALID_OSI_SKILL_LICENSES,
        max_skill_bytes=int(skills_cfg.get("max_skill_bytes") or DEFAULT_MAX_EXTERNAL_SKILL_BYTES),
        max_frontmatter_bytes=int(skills_cfg.get("max_frontmatter_bytes") or DEFAULT_MAX_EXTERNAL_SKILL_FM_BYTES),
        allow_executable_sidecars=allow_sidecars,
    )
    if not scan_res["trap_or_constitution_clean"]:
        raise SkillsGateDeniedError(
            f"External skill {eff_skill_path or eff_repo!r} failed security/spec scan",
            reason="deny_trap_or_constitution_violation",
            scan_report=scan_res,
        )
    if not scan_res["osi_license_ok"]:
        raise SkillsGateDeniedError(
            f"External skill {eff_skill_path or eff_repo!r} failed OSI license gate ({scan_res['license_result'].get('reason')})",
            reason="deny_non_osi_license",
            scan_report=scan_res,
        )

    bundle_sha = compute_external_skill_bundle_sha256(
        repo=eff_repo,
        commit_sha=eff_sha,
        skill_path=eff_skill_path,
        skill_md=eff_skill_md,
        license_file=eff_lic if isinstance(eff_lic, Mapping) else None,
        companion_files=eff_companions,
    )
    norm_md = normalize_skill_content(eff_skill_md)
    fm_res = scan_res["frontmatter_result"]
    skill_name = _sanitize_untrusted(str(fm_res.get("name") or PurePosixPath(eff_skill_path or eff_repo).name)).strip()[:MAX_SKILL_NAME_CHARS]
    skill_sha = compute_skill_sha256(
        norm_md,
        name=skill_name,
        kind="skill",
        target_paths=scan_res["target_paths"],
    )
    eff_max = max(1, min(int(max_entries), MAX_EXTERNAL_SKILL_PROPOSALS_CAP))
    now_iso = _sanitize_untrusted(timestamp).strip()[:40] if timestamp else _utc_iso()

    with skills_lock(root):
        doc = _load_store_unlocked(
            root,
            rel_path=EXTERNAL_SKILL_PROPOSALS_REL_PATH,
            label="external_skill_proposals.json",
            default_max=eff_max,
        )
        seq = int(doc["next_seq"])
        prop_id = f"EXTPROP-{seq:04d}"
        entry: dict[str, Any] = {
            "seq": seq,
            "proposal_id": prop_id,
            "status": "pending",
            "origin": "external_catalog",
            "catalog_id": str(cat.get("id") or eff_repo.lower()),
            "repo": str(cat["repo"]),
            "commit_sha": str(cat["commit_sha"]),
            "skill_path": eff_skill_path,
            "name": skill_name,
            "description": _sanitize_untrusted(str(fm_res.get("description") or "")).strip()[:240],
            "license_spdx": str(scan_res["license_result"].get("spdx") or ""),
            "license_scope": str(scan_res["license_result"].get("scope") or ""),
            "license_file": dict(eff_lic) if isinstance(eff_lic, Mapping) else None,
            "allowed_tools": list(fm_res.get("allowed_tools") or ()),
            "requires_constrained_sandbox": bool(scan_res["requires_constrained_sandbox"]),
            "forbidden_steps": list(scan_res["forbidden_steps"]),
            "target_paths": list(scan_res["target_paths"]),
            "frontmatter": dict(fm_res.get("frontmatter") or {}),
            "skill_md": eff_skill_md,
            "companion_files": [dict(c) for c in eff_companions],
            "bundle_sha256": bundle_sha,
            "sha256": skill_sha,
            "content_sha256": hashlib.sha256(norm_md.encode("utf-8")).hexdigest(),
            "allow_mandated_agent_constrained": bool(cat.get("allow_mandated_agent_constrained", False)),
            "proposed_by": _sanitize_untrusted(proposed_by).strip()[:64] or "catalog-search",
            "proposed_at": now_iso,
            "is_private": bool(is_private),
            "admitted_skill_id": None,
            "decided_by": "",
            "decided_actor_kind": "",
            "decided_at": None,
            "decision_reason": "",
        }
        entries: list[dict[str, Any]] = list(doc["entries"])
        entries.append(entry)
        if len(entries) > eff_max:
            entries = entries[-eff_max:]
        doc["entries"] = entries
        doc["max_entries"] = eff_max
        doc["next_seq"] = seq + 1
        _atomic_write_json_0600(external_skill_proposals_path(root), doc)
        return dict(entry)


def decide_external_skill_proposal(
    repo_root: Path | str,
    proposal_id: str,
    *,
    decision: str,
    actor: str = "",
    actor_kind: str = "human",
    expected_sha256: str | None = None,
    reason: str = "",
    master_policy: dict[str, Any] | None = None,
    max_entries: int = DEFAULT_MAX_ADMITTED_SKILLS,
    timestamp: str | None = None,
) -> dict[str, Any]:
    """Approve (direct/constrained) or reject a quarantined ``EXTPROP-*`` proposal with TOCTOU SHA-256."""
    prop_id_clean = str(proposal_id or "").strip()
    if not prop_id_clean or not _SAFE_ID_RE.fullmatch(prop_id_clean):
        raise ValueError(f"Invalid proposal_id: {proposal_id!r}")

    norm_decision = {
        "approve_direct": "approve_direct",
        "approved_direct": "approve_direct",
        "direct": "approve_direct",
        "approve_constrained": "approve_constrained",
        "approved_constrained": "approve_constrained",
        "constrained": "approve_constrained",
        "reject": "reject",
        "rejected": "reject",
        "deny": "reject",
    }.get(str(decision or "").strip().lower())
    if norm_decision is None:
        raise ValueError(
            f"Invalid external skill decision {decision!r}; expected approve_direct, approve_constrained, or reject"
        )

    eff_actor_kind = str(actor_kind or "unapproved_agent").strip().lower()
    if eff_actor_kind not in EXTERNAL_SKILL_ACTOR_KINDS:
        eff_actor_kind = "unapproved_agent"

    root = _resolve_repo_root(repo_root)
    now_iso = _sanitize_untrusted(timestamp).strip()[:40] if timestamp else _utc_iso()
    clean_actor = _sanitize_untrusted(actor).strip()[:64] or eff_actor_kind
    clean_reason = _sanitize_untrusted(reason).strip()[:240]

    with skills_lock(root):
        prop_file = external_skill_proposals_path(root)
        if not prop_file.exists() and not prop_file.is_symlink():
            raise SkillsNotFoundError(f"Unknown proposal_id: {prop_id_clean!r}")
        prop_doc = _load_store_unlocked(
            root,
            rel_path=EXTERNAL_SKILL_PROPOSALS_REL_PATH,
            label="external_skill_proposals.json",
            default_max=DEFAULT_MAX_EXTERNAL_SKILL_PROPOSALS,
        )
        prop_idx: int | None = None
        prop_entry: dict[str, Any] | None = None
        for idx, cand in enumerate(prop_doc["entries"]):
            if str(cand.get("proposal_id") or "") == prop_id_clean:
                prop_idx = idx
                prop_entry = dict(cand)
                break
        if prop_entry is None or prop_idx is None:
            raise SkillsNotFoundError(f"Unknown proposal_id: {prop_id_clean!r}")

        cur_status = str(prop_entry.get("status") or "").strip().lower()
        if cur_status != "pending":
            raise SkillsGateDeniedError(
                f"External skill proposal {prop_id_clean!r} was already decided (status={cur_status!r})",
                reason="proposal_already_decided",
            )

        if expected_sha256 is not None:
            exp_clean = str(expected_sha256).strip().lower()
            actual_bundle_sha = str(prop_entry.get("bundle_sha256") or "").strip().lower()
            if not exp_clean or exp_clean != actual_bundle_sha:
                raise SkillsGateDeniedError(
                    f"TOCTOU SHA-256 mismatch for {prop_id_clean!r}: expected {exp_clean!r}, got {actual_bundle_sha!r}",
                    reason="toctou_sha256_mismatch",
                )

        if norm_decision == "reject":
            if eff_actor_kind == "unapproved_agent":
                raise SkillsGateDeniedError(
                    f"Unapproved agent cannot decide external skill proposal {prop_id_clean!r}",
                    reason="deny_unapproved_actor",
                )
            prop_entry["status"] = "rejected"
            prop_entry["decided_by"] = clean_actor
            prop_entry["decided_actor_kind"] = eff_actor_kind
            prop_entry["decided_at"] = now_iso
            prop_entry["decision_reason"] = clean_reason
            prop_doc["entries"][prop_idx] = prop_entry
            _atomic_write_json_0600(prop_file, prop_doc)
            return {"ok": True, "decision": "rejected", "proposal": prop_entry, "admitted_skill": None}

        # Live re-verification before admission (never trust cached proposal scan/license/catalog)
        if cns_config is None:
            raise SkillsError("cns_config is required for external skill admission")

        repo = str(prop_entry.get("repo") or "").strip()
        commit_sha = str(prop_entry.get("commit_sha") or "").strip().lower()
        skill_path = str(prop_entry.get("skill_path") or "").strip()
        catalog_id = str(prop_entry.get("catalog_id") or "").strip()
        raw_skill_md = str(prop_entry.get("skill_md") or "")
        lic_file = prop_entry.get("license_file") if isinstance(prop_entry.get("license_file"), Mapping) else None
        companions = list(prop_entry.get("companion_files") or ())

        recomputed_bundle_sha = compute_external_skill_bundle_sha256(
            repo=repo,
            commit_sha=commit_sha,
            skill_path=skill_path,
            skill_md=raw_skill_md,
            license_file=lic_file,
            companion_files=companions,
        )
        pinned_ok = (
            bool(re.fullmatch(r"[0-9a-f]{40}", commit_sha))
            and recomputed_bundle_sha == str(prop_entry.get("bundle_sha256") or "").strip().lower()
        )
        if expected_sha256 is not None and str(expected_sha256).strip().lower() != recomputed_bundle_sha:
            pinned_ok = False

        repo_cfg = cns_config.load_repo_config(repo_root=root)
        skills_cfg = cns_config.load_skills_catalog_config(repo_cfg, master_policy=master_policy)
        cat = _find_active_trusted_catalog(
            skills_cfg,
            repo=repo,
            commit_sha=commit_sha,
            catalog_id=catalog_id,
            skill_path=skill_path,
        )
        source_allowlisted = cat is not None

        allow_sidecars = bool(cat.get("allow_executable_sidecars", False)) if cat else False
        scan_res = scan_external_skill_bundle(
            root,
            skill_md=raw_skill_md,
            skill_path=skill_path,
            companion_files=companions,
            license_file=lic_file,
            allowed_licenses=skills_cfg.get("allowed_licenses") or VALID_OSI_SKILL_LICENSES,
            max_skill_bytes=int(skills_cfg.get("max_skill_bytes") or DEFAULT_MAX_EXTERNAL_SKILL_BYTES),
            max_frontmatter_bytes=int(skills_cfg.get("max_frontmatter_bytes") or DEFAULT_MAX_EXTERNAL_SKILL_FM_BYTES),
            allow_executable_sidecars=allow_sidecars,
        )

        mandate_opted_in = bool(
            cat
            and bool(cat.get("allow_mandated_agent_constrained", False))
            and eff_actor_kind == "mandated_agent"
            and _check_mandated_agent_external_admit_authority(root, clean_actor)
        )
        req_constrained = bool(scan_res["requires_constrained_sandbox"]) or (norm_decision == "approve_constrained")
        gate_decision = evaluate_external_skill_admission_gate(
            actor_kind=eff_actor_kind,
            source_allowlisted=source_allowlisted,
            pinned_commit_and_sha256_valid=pinned_ok,
            osi_license_ok=bool(scan_res["osi_license_ok"]),
            trap_or_constitution_clean=bool(scan_res["trap_or_constitution_clean"]),
            mandate_constrained_opted_in=mandate_opted_in,
            requires_constrained_sandbox=req_constrained,
        )
        if gate_decision not in ("allow_direct", "allow_constrained"):
            raise SkillsGateDeniedError(
                f"External skill admission denied for {prop_id_clean!r}: {gate_decision}",
                reason=gate_decision,
                scan_report=scan_res,
            )
        if norm_decision == "approve_direct" and gate_decision != "allow_direct":
            raise SkillsGateDeniedError(
                f"Direct admission not permitted for {prop_id_clean!r} (gate={gate_decision})",
                reason="deny_direct_requires_human_or_unconstrained",
                scan_report=scan_res,
            )

        eff_max = max(1, min(int(max_entries), MAX_ADMITTED_SKILLS_CAP))
        skills_doc = _load_store_unlocked(
            root,
            rel_path=ADMITTED_SKILLS_REL_PATH,
            label="admitted_skills.json",
            default_max=eff_max,
        )
        seq = int(skills_doc["next_seq"])
        skill_id = f"SKL-{seq:04d}"
        norm_content = normalize_skill_content(raw_skill_md)
        norm_name = str(prop_entry.get("name") or "").strip()[:MAX_SKILL_NAME_CHARS]
        norm_paths = _normalize_target_paths(scan_res["target_paths"])
        skill_sha = compute_skill_sha256(norm_content, name=norm_name, kind="skill", target_paths=norm_paths)
        content_sha = hashlib.sha256(norm_content.encode("utf-8")).hexdigest()
        admission_mode = "direct" if gate_decision == "allow_direct" else "constrained"

        admitted_entry: dict[str, Any] = {
            "seq": seq,
            "skill_id": skill_id,
            "observation_id": prop_id_clean,
            "proposal_id": prop_id_clean,
            "origin": "external_catalog",
            "admission_mode": admission_mode,
            "gate_decision": gate_decision,
            "catalog_id": str(cat["id"]) if cat else catalog_id,
            "repo": repo,
            "commit_sha": commit_sha,
            "skill_path": skill_path,
            "name": norm_name,
            "kind": "skill",
            "status": "admitted",
            "content": norm_content,
            "skill_md": raw_skill_md,
            "target_paths": norm_paths,
            "sha256": skill_sha,
            "content_sha256": content_sha,
            "bundle_sha256": recomputed_bundle_sha,
            "license_spdx": str(scan_res["license_result"].get("spdx") or ""),
            "license_scope": str(scan_res["license_result"].get("scope") or ""),
            "license_file": dict(lic_file) if isinstance(lic_file, Mapping) else None,
            "companion_files": [dict(c) for c in companions],
            "allowed_tools": list(scan_res["frontmatter_result"].get("allowed_tools") or ()),
            "forbidden_steps": list(scan_res["forbidden_steps"]),
            "human_approved": eff_actor_kind == "human",
            "local_only": False,
            "actor_kind": eff_actor_kind,
            "is_private": bool(prop_entry.get("is_private")),
            "epic_id": "",
            "source_card_uid": "",
            "tags": ["external-catalog", str(scan_res["license_result"].get("spdx") or "osi")],
            "admitted_at": now_iso,
            "admitted_by": clean_actor,
            "admitted_reason": clean_reason,
            "revoked_at": None,
            "revoked_by": "",
            "revoked_reason": "",
        }
        skill_entries = list(skills_doc["entries"])
        skill_entries.append(admitted_entry)
        if len(skill_entries) > eff_max:
            skill_entries = skill_entries[-eff_max:]
        skills_doc["entries"] = skill_entries
        skills_doc["max_entries"] = eff_max
        skills_doc["next_seq"] = seq + 1
        _atomic_write_json_0600(admitted_skills_path(root), skills_doc)

        prop_entry["status"] = "approved_direct" if admission_mode == "direct" else "approved_constrained"
        prop_entry["admitted_skill_id"] = skill_id
        prop_entry["decided_by"] = clean_actor
        prop_entry["decided_actor_kind"] = eff_actor_kind
        prop_entry["decided_at"] = now_iso
        prop_entry["decision_reason"] = clean_reason
        prop_doc["entries"][prop_idx] = prop_entry
        _atomic_write_json_0600(prop_file, prop_doc)

        return {
            "ok": True,
            "decision": gate_decision,
            "admission_mode": admission_mode,
            "proposal": prop_entry,
            "admitted_skill": admitted_entry,
        }


# ---------------------------------------------------------------------------
# 6. Knowledge Factory Skill Bridge (knowledge_kind: skill -> Admitted Library)
# ---------------------------------------------------------------------------

_KNOWLEDGE_SKIP_DIRS: frozenset[str] = frozenset({
    ".git",
    ".hg",
    ".svn",
    ".eos-site",
    ".eos-board",
    ".eos-chat",
    ".pytest_cache",
    "__pycache__",
    ".lake",
    ".private-provenance",
    "internal",
    "node_modules",
})
_KNOWLEDGE_DATE_ONLY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_KNOWLEDGE_EOS_DT_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2})$")
_KNOWLEDGE_CLOSED_STATUSES: frozenset[str] = frozenset({"dropped", "moved"})


def _split_card_front_matter(text: str) -> tuple[str, str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return "", text
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            return "\n".join(lines[1:idx]), "\n".join(lines[idx + 1:])
    return "", text


def _parse_knowledge_utc_dt(raw: Any, *, end_of_day_if_date_only: bool = False) -> datetime | None:
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw.replace(tzinfo=timezone.utc) if raw.tzinfo is None else raw.astimezone(timezone.utc)
    if isinstance(raw, date):
        if end_of_day_if_date_only:
            return datetime(raw.year, raw.month, raw.day, 23, 59, 59, 999999, tzinfo=timezone.utc)
        return datetime(raw.year, raw.month, raw.day, 0, 0, 0, tzinfo=timezone.utc)
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if not s:
        return None
    if _KNOWLEDGE_DATE_ONLY_RE.fullmatch(s):
        try:
            d = date.fromisoformat(s)
        except ValueError:
            return None
        if end_of_day_if_date_only:
            return datetime(d.year, d.month, d.day, 23, 59, 59, 999999, tzinfo=timezone.utc)
        return datetime(d.year, d.month, d.day, 0, 0, 0, tzinfo=timezone.utc)
    m_eos = _KNOWLEDGE_EOS_DT_RE.fullmatch(s)
    if m_eos:
        s = f"{m_eos.group(1)}T{m_eos.group(2)}:00+00:00"
    elif s.endswith(("Z", "z")):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _knowledge_card_ttl_valid(meta: Mapping[str, Any], *, now_utc: datetime | None = None) -> tuple[bool, bool]:
    """Return ``(schema_ttl_ok, ttl_not_expired)`` for a knowledge card."""
    now_dt = now_utc or datetime.now(timezone.utc)
    schema_ok = True
    not_expired = True

    raw_until = meta.get("valid_until")
    if raw_until is not None and str(raw_until).strip() != "":
        until_dt = _parse_knowledge_utc_dt(raw_until, end_of_day_if_date_only=True)
        if until_dt is None:
            schema_ok = False
            not_expired = False
        elif now_dt > until_dt:
            not_expired = False

    raw_ttl = meta.get("ttl_days")
    if raw_ttl is not None and str(raw_ttl).strip() != "":
        if isinstance(raw_ttl, bool) or not isinstance(raw_ttl, int):
            if isinstance(raw_ttl, str) and raw_ttl.strip().isdigit():
                ttl_val = int(raw_ttl.strip())
            else:
                ttl_val = -1
        else:
            ttl_val = raw_ttl
        if ttl_val <= 0:
            schema_ok = False
            not_expired = False
        else:
            anchor_dt = _parse_knowledge_utc_dt(meta.get("updated") or meta.get("created"), end_of_day_if_date_only=False)
            if anchor_dt is None or now_dt > (anchor_dt + timedelta(days=ttl_val)):
                not_expired = False

    return schema_ok, not_expired


def _discover_knowledge_skill_cards(root: Path, *, exclude_private: bool) -> list[tuple[str, Path]]:
    discovered: list[tuple[str, Path]] = []
    real_root = Path(os.path.realpath(str(root)))

    def _walk(cur: Path) -> None:
        if cur.is_symlink():
            return
        try:
            entries = sorted(cur.iterdir(), key=lambda p: p.name)
        except OSError:
            return
        for entry in entries:
            if entry.is_symlink():
                continue
            if entry.is_dir():
                name = entry.name
                if name in _KNOWLEDGE_SKIP_DIRS:
                    continue
                if name in (".cns-local", ".eos-local"):
                    if exclude_private:
                        continue
                    priv_dir = entry / "private"
                    if priv_dir.is_dir() and not priv_dir.is_symlink():
                        _walk(priv_dir)
                    continue
                if name in ("_cns", "_eos"):
                    work_dir = entry / "work"
                    if work_dir.is_dir() and not work_dir.is_symlink():
                        epic_id = cur.name
                        epic_md = entry / "EPIC.md"
                        if epic_md.is_file() and not epic_md.is_symlink() and cns_config is not None:
                            try:
                                efm, _eb = _split_card_front_matter(epic_md.read_text(encoding="utf-8"))
                                emeta = cns_config.yaml_safe_load(efm)
                                if isinstance(emeta, dict) and str(emeta.get("id") or "").strip():
                                    epic_id = str(emeta["id"]).strip()
                            except Exception:  # noqa: BLE001
                                pass
                        for md_file in sorted(work_dir.glob("*.md")):
                            if md_file.is_symlink() or not md_file.is_file():
                                continue
                            real_md = Path(os.path.realpath(str(md_file)))
                            if real_md == real_root or real_md.is_relative_to(real_root):
                                discovered.append((epic_id, md_file))
                    continue
                _walk(entry)

    _walk(root)
    return discovered


def index_knowledge_skills(
    repo_root: Path | str,
    *,
    exclude_private: bool = False,
) -> list[dict[str, Any]]:
    """Bridge verified ``knowledge_kind: skill`` cards into the admitted skill library.

    Rejects any skill card whose content or target paths touch
    ``LAYER1_IMMUTABLE_PATH_PATTERNS``, contain security traps, or fail
    ``cns_v19_gates.evaluate_knowledge_curation_gate()``.
    """
    root = _resolve_repo_root(repo_root)
    if cns_config is None:
        return []

    priv_epics, priv_card_uids = _collect_private_epic_scope(root) if exclude_private else (set(), set())
    valid_visibilities = ("public", "tracked", "private")
    out: list[dict[str, Any]] = []

    for epic_id, md_path in _discover_knowledge_skill_cards(root, exclude_private=exclude_private):
        try:
            text = md_path.read_text(encoding="utf-8")
        except OSError:
            continue
        fm_raw, body_raw = _split_card_front_matter(text)
        if not fm_raw.strip():
            continue
        try:
            meta = cns_config.yaml_safe_load(fm_raw)
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(meta, dict):
            continue
        if str(meta.get("knowledge_kind") or "").strip().lower() != "skill":
            continue

        status = str(meta.get("status") or "").strip().lower()
        if status in _KNOWLEDGE_CLOSED_STATUSES:
            continue

        card_id = str(meta.get("id") or md_path.stem).strip()
        title = str(meta.get("title") or card_id).strip()
        visibility = str(meta.get("visibility") or "tracked").strip().lower()
        try:
            rel_path = md_path.resolve().relative_to(root).as_posix()
        except ValueError:
            rel_path = md_path.name
        source_uid = f"{epic_id}/{card_id}"

        raw_targets: list[str] = []
        for field_name in ("target_paths", "owns_paths", "governs"):
            vals = meta.get(field_name)
            if isinstance(vals, list):
                raw_targets.extend(str(v) for v in vals if v is not None)
            elif isinstance(vals, str) and vals.strip():
                raw_targets.append(vals.strip())

        norm_content = normalize_skill_content(body_raw)
        scan = scan_skill_content(body_raw, target_paths=raw_targets, repo_root=root)

        is_priv = _is_private_record(
            {
                **meta,
                "epic_id": epic_id,
                "source_card_uid": source_uid,
                "path": rel_path,
                "visibility": visibility,
            },
            private_epic_ids=priv_epics,
            private_card_uids=priv_card_uids,
            repo_root=root,
        )
        if exclude_private and is_priv:
            continue

        ttl_schema_ok, ttl_not_expired = _knowledge_card_ttl_valid(meta)
        schema_valid = bool(card_id and title and norm_content and ttl_schema_ok)
        privacy_ok = visibility in valid_visibilities
        if cns_privacy is not None and not is_priv:
            try:
                if cns_privacy.card_matches_private_policy(card_meta=dict(meta), repo_root=root):
                    privacy_ok = False
            except Exception:  # noqa: BLE001
                pass
        no_layer1_target = not bool(scan["touches_layer1_or_policy"])
        not_quarantined = (
            not bool(meta.get("quarantine"))
            and str(meta.get("trust_tier") or "").strip().lower() != "quarantined"
            and status != "quarantined"
            and bool(scan["trust_scan_clean"])
        )
        evidence_present = bool(
            meta.get("evidence")
            or meta.get("evidence_hashes")
            or meta.get("supports")
            or meta.get("derives_from")
            or meta.get("has_evidence_citation")
        )

        if cns_v19_gates is not None:
            decision = cns_v19_gates.evaluate_knowledge_curation_gate(
                privacy_policy_ok=privacy_ok,
                evidence_present=evidence_present,
                no_layer1_target=no_layer1_target,
                ttl_valid=ttl_not_expired,
                not_quarantined=not_quarantined,
                schema_valid=schema_valid,
            )
        else:  # pragma: no cover - standalone fallback
            decision = (
                "allow_knowledge_curation"
                if (schema_valid and no_layer1_target and privacy_ok and not_quarantined and evidence_present and ttl_not_expired)
                else "deny_layer1_immutable_target"
            )
        if decision != "allow_knowledge_curation":
            continue

        norm_paths = _normalize_target_paths(raw_targets)
        safe_name = _sanitize_untrusted(title).strip()[:MAX_SKILL_NAME_CHARS] or card_id
        digest = compute_skill_sha256(
            norm_content,
            name=safe_name,
            kind="skill",
            target_paths=norm_paths,
        )
        content_digest = hashlib.sha256(norm_content.encode("utf-8")).hexdigest()
        author = str(meta.get("owner") or meta.get("created_by") or "knowledge-factory").strip()
        out.append(
            {
                "skill_id": f"KFL-SKILL:{source_uid}",
                "card_id": card_id,
                "epic_id": epic_id,
                "source_card_uid": source_uid,
                "name": safe_name,
                "kind": "skill",
                "knowledge_kind": "skill",
                "status": "admitted",
                "source": "knowledge_card",
                "path": rel_path,
                "content": norm_content,
                "fenced_content": fence_skill_observation(
                    norm_content,
                    author=author,
                    trust_tier="verified_peer" if meta.get("human_promoted") else "unverified_peer",
                    observation_id=source_uid,
                    kind="admitted_skill",
                ),
                "target_paths": norm_paths,
                "sha256": digest,
                "content_sha256": content_digest,
                "visibility": visibility,
                "is_private": is_priv,
                "gate_decision": decision,
                "tags": list(meta.get("tags") or []),
            }
        )

    out.sort(key=lambda item: (item["epic_id"], item["card_id"]))
    return out


# ---------------------------------------------------------------------------
# 7. Passive Skill Context-Bill Audit
# ---------------------------------------------------------------------------


def _has_symlink_component(base: Path, target: Path) -> bool:
    try:
        rel = target.relative_to(base)
    except ValueError:
        return True
    cur = base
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


def _read_regular_utf8_nofollow(path: Path, *, max_bytes: int = _MAX_CONTEXT_BILL_FILE_BYTES) -> str:
    if os.path.islink(str(path)) or path.is_symlink():
        raise OSError(f"Refusing symlinked file: {path}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(str(path), flags)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise OSError(f"Not a regular file: {path}")
        if st.st_size > max_bytes:
            raise OSError(f"File exceeds {max_bytes} bytes: {path}")
        with os.fdopen(fd, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read(max_bytes + 1)[:max_bytes]
    except Exception:
        try:
            os.close(fd)
        except OSError:
            pass
        raise


def _walk_skill_md_bounded(base: Path, root_dir: Path, *, max_depth: int = 3) -> list[Path]:
    found: list[Path] = []
    if os.path.islink(str(root_dir)) or root_dir.is_symlink() or not root_dir.is_dir():
        return found
    if _has_symlink_component(base, root_dir):
        return found
    try:
        resolved_base = base.resolve()
        resolved_root = root_dir.resolve()
    except OSError:
        return found
    if not resolved_root.is_relative_to(resolved_base):
        return found

    def _walk(cur: Path, depth: int) -> None:
        if depth > max_depth:
            return
        try:
            with os.scandir(cur) as it:
                entries = sorted(it, key=lambda e: e.name)
        except OSError:
            return
        for entry in entries:
            if entry.name.startswith(".") and entry.name not in (".agents", ".claude"):
                continue
            try:
                if entry.is_symlink():
                    continue
                ep = cur / entry.name
                if entry.is_file(follow_symlinks=False):
                    if entry.name.lower() == "skill.md":
                        rep = ep.resolve()
                        if rep.is_relative_to(resolved_root) and rep.is_relative_to(resolved_base):
                            found.append(ep)
                elif entry.is_dir(follow_symlinks=False) and depth < max_depth:
                    rep = ep.resolve()
                    if rep.is_relative_to(resolved_root) and rep.is_relative_to(resolved_base):
                        _walk(ep, depth + 1)
            except OSError:
                continue

    _walk(root_dir, 0)
    return found


def _expand_home_skill_dirs() -> list[tuple[Path, Path]]:
    home_raw = Path.home()
    try:
        home_res = home_raw.resolve()
    except OSError:
        return []
    out: list[tuple[Path, Path]] = []
    seen: set[Path] = set()
    for pat in _CONTEXT_BILL_HOME_PATTERNS:
        rel = pat[2:] if pat.startswith("~/") else pat
        if "*" in rel:
            parts = [p for p in rel.split("/") if p]
            cur_dirs: list[Path] = [home_raw]
            for seg in parts:
                next_dirs: list[Path] = []
                for cur in cur_dirs:
                    if os.path.islink(str(cur)) or cur.is_symlink() or not cur.is_dir():
                        continue
                    if _has_symlink_component(home_raw, cur):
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
                try:
                    rd = d.resolve()
                    if rd.is_relative_to(home_res) and rd not in seen:
                        seen.add(rd)
                        out.append((home_raw, d))
                except OSError:
                    continue
        else:
            cand = home_raw / rel
            if not os.path.islink(str(cand)) and not cand.is_symlink() and cand.is_dir():
                try:
                    rc = cand.resolve()
                    if rc.is_relative_to(home_res) and not _has_symlink_component(home_raw, cand) and rc not in seen:
                        seen.add(rc)
                        out.append((home_raw, cand))
                except OSError:
                    continue
    return out


def audit_skills_context_bill(
    repo_root: Path | str,
    *,
    include_user_homes: bool = False,
    max_skill_bytes: int = DEFAULT_MAX_SKILL_FRONTMATTER_BYTES,
    max_total_bytes: int = DEFAULT_MAX_SKILLS_CONTEXT_TOTAL_BYTES,
    skill_roots: Sequence[Path | str] | None = None,
) -> dict[str, Any]:
    """Measure exact passive frontmatter byte and estimated token footprint across skills.

    Audits shipped EOS workflow skills, repo-local skills, optional user-home
    skills (when ``include_user_homes=True``), and any explicit ``skill_roots``,
    flagging per-skill and total context-bill budget overruns.
    """
    eff_max_skill = max(1, int(max_skill_bytes))
    eff_max_total = max(1, int(max_total_bytes))
    raw_root = Path(repo_root).expanduser()
    resolved_root = raw_root.resolve()

    candidates: list[tuple[Path, str]] = []
    seen_files: set[Path] = set()

    def _add_file(path: Path, source_label: str) -> None:
        try:
            if os.path.islink(str(path)) or path.is_symlink() or not path.is_file():
                return
            rp = path.resolve()
            if rp not in seen_files:
                seen_files.add(rp)
                candidates.append((path, source_label))
        except OSError:
            return

    # 1. Shipped SwarmCNS / EOS workflow & command skills
    shipped_globs: tuple[tuple[Path, str], ...] = (
        (raw_root / "plugins" / "antigravity-swarmcns" / "skills", "cns*/SKILL.md"),
        (raw_root / "plugins" / "antigravity-swarmcns" / "skills", "eos*/SKILL.md"),
        (raw_root / "plugins" / "claude-swarmcns" / "commands", "cns*.md"),
        (raw_root / "plugins" / "claude-swarmcns" / "commands", "eos*.md"),
        (raw_root / "plugins" / "claude-swarmcns" / "skills", "cns*/SKILL.md"),
        (raw_root / "plugins" / "claude-swarmcns" / "skills", "eos*/SKILL.md"),
        (raw_root / "plugins" / "agent-plugin" / "skills", "cns*/SKILL.md"),
        (raw_root / "plugins" / "agent-plugin" / "skills", "eos*/SKILL.md"),
        (raw_root / ".agents" / "workflows", "cns*.md"),
        (raw_root / ".agents" / "workflows", "eos*.md"),
        (raw_root / ".cursor" / "commands", "cns*.md"),
        (raw_root / ".cursor" / "commands", "eos*.md"),
    )
    for base_dir, pattern in shipped_globs:
        if not base_dir.is_dir() or _has_symlink_component(raw_root, base_dir):
            continue
        for p in sorted(base_dir.glob(pattern)):
            if not _has_symlink_component(raw_root, p):
                _add_file(p, "shipped_eos")

    # 2. Repo-local skills
    for rel_dir in (".agents/skills", ".claude/skills"):
        ldir = raw_root / rel_dir
        for p in _walk_skill_md_bounded(raw_root, ldir):
            _add_file(p, "repo_local")

    # 3. Optional user-home skills
    if include_user_homes:
        for h_base, h_dir in _expand_home_skill_dirs():
            for p in _walk_skill_md_bounded(h_base, h_dir):
                _add_file(p, "user_home")

    # 4. Explicit skill_roots (for tests / custom roots)
    for extra in skill_roots or ():
        ep = Path(str(extra)).expanduser()
        if not ep.is_absolute():
            ep = raw_root / ep
            base_for_ep = raw_root
            lbl = "repo_local"
        else:
            base_for_ep = ep
            lbl = "custom_root"
        for p in _walk_skill_md_bounded(base_for_ep, ep):
            _add_file(p, lbl)

    entries: list[dict[str, Any]] = []
    total_fm_bytes = 0
    total_tokens = 0
    total_file_bytes = 0

    for path, source_label in candidates:
        try:
            raw_text = _read_regular_utf8_nofollow(path)
        except OSError:
            continue
        m = _CONTEXT_BILL_FRONTMATTER_RE.match(raw_text)
        fm_raw = m.group(1) if m else ""
        fm_bytes = len(fm_raw.encode("utf-8"))
        est_tokens = math.ceil(fm_bytes / 4) if fm_bytes > 0 else 0
        file_bytes = len(raw_text.encode("utf-8"))

        fm_meta: dict[str, Any] = {}
        if fm_raw and cns_config is not None:
            try:
                parsed = cns_config.yaml_safe_load(fm_raw)
                if isinstance(parsed, dict):
                    fm_meta = dict(parsed)
            except Exception:
                fm_meta = {}

        fallback_name = path.parent.name if path.name.lower() == "skill.md" else path.stem
        skill_name = str(fm_meta.get("name") or fallback_name).strip() or fallback_name
        desc_str = str(fm_meta.get("description") or "").strip()
        desc_bytes = len(desc_str.encode("utf-8"))

        try:
            rp = path.resolve()
            disp_path = rp.relative_to(resolved_root).as_posix() if rp.is_relative_to(resolved_root) else str(path)
        except OSError:
            disp_path = str(path)

        over_skill = fm_bytes > eff_max_skill
        total_fm_bytes += fm_bytes
        total_tokens += est_tokens
        total_file_bytes += file_bytes

        entries.append(
            {
                "name": skill_name,
                "path": disp_path,
                "source": source_label,
                "frontmatter_bytes": fm_bytes,
                "description_bytes": desc_bytes,
                "estimated_tokens": est_tokens,
                "total_file_bytes": file_bytes,
                "over_budget": over_skill,
                "budget_bytes": eff_max_skill,
            }
        )

    entries.sort(key=lambda item: (-int(item["frontmatter_bytes"]), str(item["path"])))
    over_budget_skills = [e for e in entries if e["over_budget"]]
    over_total = total_fm_bytes > eff_max_total
    budget_ok = (not over_total) and (len(over_budget_skills) == 0)

    return {
        "ok": budget_ok,
        "budget_ok": budget_ok,
        "repo_root": str(resolved_root),
        "include_user_homes": bool(include_user_homes),
        "skill_count": len(entries),
        "total_frontmatter_bytes": total_fm_bytes,
        "total_estimated_tokens": total_tokens,
        "total_file_bytes": total_file_bytes,
        "max_skill_bytes": eff_max_skill,
        "max_total_bytes": eff_max_total,
        "over_total_budget": over_total,
        "over_budget_count": len(over_budget_skills),
        "over_budget_skills": over_budget_skills,
        "skills": entries,
    }


compute_skills_context_bill = audit_skills_context_bill


__all__ = [
    "ADMITTED_SKILLS_REL_PATH",
    "ADMITTED_SKILL_GATE_DECISIONS",
    "CONSTITUTION_VIOLATION_PATTERNS",
    "DEFAULT_MAX_ADMITTED_SKILLS",
    "DEFAULT_MAX_EXTERNAL_SKILL_BYTES",
    "DEFAULT_MAX_EXTERNAL_SKILL_FM_BYTES",
    "DEFAULT_MAX_EXTERNAL_SKILL_PROPOSALS",
    "DEFAULT_MAX_OBSERVATIONS",
    "DEFAULT_MAX_SKILLS_CONTEXT_TOTAL_BYTES",
    "DEFAULT_MAX_SKILL_FRONTMATTER_BYTES",
    "EXTERNAL_SKILL_ACTOR_KINDS",
    "EXTERNAL_SKILL_ADMISSION_GATE_DECISIONS",
    "EXTERNAL_SKILL_PROPOSALS_REL_PATH",
    "LAYER1_IMMUTABLE_PATH_PATTERNS",
    "MAX_ADMITTED_SKILLS_CAP",
    "MAX_EXTERNAL_SKILL_PROPOSALS_CAP",
    "MAX_OBSERVATIONS_CAP",
    "OBSERVATIONS_REL_PATH",
    "SKILLS_LOCK_REL_PATH",
    "SKILLS_SCHEMA_VERSION",
    "SkillsError",
    "SkillsGateDeniedError",
    "SkillsNotFoundError",
    "SkillsStorageError",
    "VALID_ADMITTED_STATUSES",
    "VALID_EXTERNAL_PROPOSAL_STATUSES",
    "VALID_OBSERVATION_STATUSES",
    "VALID_OSI_SKILL_LICENSES",
    "VALID_SKILL_KINDS",
    "admit_skill",
    "admitted_skills_path",
    "audit_skills_context_bill",
    "compute_external_skill_bundle_sha256",
    "compute_skill_sha256",
    "compute_skills_context_bill",
    "decide_external_skill_proposal",
    "evaluate_admitted_skill_gate",
    "evaluate_external_skill_admission_gate",
    "external_skill_proposals_path",
    "fence_skill_observation",
    "get_skills_status",
    "index_knowledge_skills",
    "list_admitted_skills",
    "list_external_skill_proposals",
    "list_observations",
    "normalize_skill_content",
    "parse_and_validate_agent_skill_frontmatter",
    "propose_external_skill",
    "record_observation",
    "revoke_admitted_skill",
    "scan_external_skill_bundle",
    "scan_skill_content",
    "skill_observations_path",
    "skills_lock",
    "skills_lock_path",
    "verify_admitted_skills",
    "verify_external_skill_license",
]
