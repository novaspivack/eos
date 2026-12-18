"""Offline read-only 5-plane pre-publication audit for EOS repositories.

Pure Python 3.9+ stdlib + PyYAML + sibling EOS modules (zero network imports,
zero ``shell=True``, strictly read-only against Git objects, index, and tracked
files). Writes a prioritized P0/P1/P2 punch list with ``0o600`` permissions
into ``.eos-local/publish_audit_<ts>.md`` (or an explicit untracked output
path) and emits 3 human-only dry-run remediation paths (never auto-executed).
"""

from __future__ import annotations

import configparser
import logging
import os
import re
import shlex
import stat
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_LOG = logging.getLogger(__name__)

try:
    from _atomic import atomic_write_text
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_text

try:
    import cns_config
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_config

try:
    import cns_privacy
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_privacy

try:
    import cns_secret_patterns
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_secret_patterns


DEFAULT_MAX_BLOBS = 2000
DEFAULT_MAX_BYTES = 512 * 1024
DEFAULT_MAX_COMMITS = 5000

_TEMPLATE_ENV_NAMES: frozenset[str] = frozenset(
    {
        ".env.example",
        ".env.sample",
        ".env.template",
        ".env.dist",
    }
)

_CREDENTIAL_EXACT_NAMES: frozenset[str] = frozenset(
    {
        ".env",
        "id_rsa",
        "id_ed25519",
        "id_ecdsa",
        "id_dsa",
        ".netrc",
        ".npmrc",
        ".pypirc",
    }
)

_CREDENTIAL_SUFFIXES: tuple[str, ...] = (
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".jks",
    ".keystore",
    ".kdbx",
)

OPAQUE_BINARY_SUFFIXES: tuple[str, ...] = (
    ".pdf",
    ".xlsx",
    ".xls",
    ".docx",
    ".sqlite",
    ".sqlite3",
    ".db",
    ".zip",
    ".tar.gz",
    ".tgz",
    ".pkl",
    ".pickle",
    ".parquet",
)

_LOCAL_PRIVATE_PREFIXES: tuple[str, ...] = (
    ".cns-local/",
    ".eos-local/",
    "internal/founder-private/",
    ".private-provenance/",
)

_HISTORICAL_PRIVATE_PREFIXES: tuple[str, ...] = (
    "internal/",
    "private/",
)

_EOS_RUNTIME_PROSE_SKIP_PREFIXES: tuple[str, ...] = (
    "cns/cns_templates/",
    "cns/site_assets/",
    "eos/cns_templates/",
    "eos/site_assets/",
    "framework/cns_templates/",
    "framework/site_assets/",
    "instructions/",
    "modules/",
)

_EOS_RUNTIME_PROSE_SKIP_EXACT: frozenset[str] = frozenset(
    {
        "AGENTS.cns.example.md",
        "AGENTS.cns.example.md",
        "AGENTS.eos.example.md",
        "cns/CNS_AGENT_RULES.md",
        "cns/CNS_ASSISTANT_KNOWLEDGE.md",
        "cns/EPIC_DEVELOPMENT_DISCIPLINE.md",
        "cns/CNS_MANIFEST.json",
        "cns/_atomic.py",
        "cns/audit_state.py",
        "cns/claim_store.py",
        "cns/epic.py",
        "cns/streams.py",
        "eos/CNS_AGENT_RULES.md",
        "eos/CNS_ASSISTANT_KNOWLEDGE.md",
        "eos/EPIC_DEVELOPMENT_DISCIPLINE.md",
        "eos/CNS_MANIFEST.json",
        "eos/_atomic.py",
        "eos/audit_state.py",
        "eos/claim_store.py",
        "eos/epic.py",
        "eos/streams.py",
        "framework/_atomic.py",
        "framework/audit_state.py",
        "framework/claim_store.py",
        "framework/epic.py",
        "framework/streams.py",
    }
)


def _is_eos_runtime_or_template_path(rel_path: str) -> bool:
    """Return True for SwarmCNS/EOS-bundled runtime/template/rule files (never repo config or user specs)."""
    norm = _norm_rel(rel_path)
    if norm in _EOS_RUNTIME_PROSE_SKIP_EXACT:
        return True
    if any(norm.startswith(pfx) for pfx in _EOS_RUNTIME_PROSE_SKIP_PREFIXES):
        return True
    if norm.endswith(".py") and (
        norm.startswith("cns/cns_")
        or norm.startswith("eos/cns_")
        or norm.startswith("eos/eos_")
        or norm.startswith("framework/cns_")
        or norm.startswith("framework/eos_")
    ):
        return True
    return False


_WALK_SKIP_DIRS: frozenset[str] = frozenset(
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
    }
)

_PROSE_CONFIDENTIAL_RE = re.compile(
    r"\b(?:STRICTLY\s+CONFIDENTIAL|CONFIDENTIAL|NON-DISCLOSURE|NDA|INTERNAL\s+ONLY|"
    r"ATTORNEY-CLIENT\s+PRIVILEGED|DO\s+NOT\s+DISTRIBUTE)\b",
    re.IGNORECASE,
)
_PROSE_SENSITIVE_BUSINESS_RE = re.compile(
    r"\b(?:salary|compensation|payroll|bank\s+account|routing\s+number|wire\s+transfer|"
    r"invoice\s*#\d+|term\s+sheet|cap\s+table|patient\s+record|medical\s+diagnosis|"
    r"hipaa|personnel\s+file|termination\s+notice)\b",
    re.IGNORECASE,
)
_INTERNAL_URL_RE = re.compile(
    r"https?://[^\s'\"`|)>]*(?:\.internal|\.local|\.corp|\.intranet|"
    r"\b10\.\d{1,3}\.\d{1,3}\.\d{1,3}\b|"
    r"\b192\.168\.\d{1,3}\.\d{1,3}\b|"
    r"\b172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}\b)",
    re.IGNORECASE,
)
_OI_LINE_RE = re.compile(r"\b(OI-\d{8}-\d{6}-\d{3})\b")
_CRM_PATH_RE = re.compile(r"(?:^|/)(?:CRM-[A-Za-z0-9_-]+\.md|[^/]*_CRM(?:/|$)|CRM(?:/|$))", re.IGNORECASE)
_SENSITIVE_REF_RE = re.compile(
    r"(?:^|/|-|_)(?:crm|private|founder-private|confidential|secret|internal|nda)(?:$|/|-|_)",
    re.IGNORECASE,
)
_NOREPLY_EMAIL_SUFFIXES: tuple[str, ...] = (
    "@users.noreply.github.com",
    "@noreply.github.com",
)

PLANE5_HOSTING_SURFACES: tuple[dict[str, str], ...] = (
    {
        "surface": "github_pr_refs",
        "title": "GitHub Pull Request Refs (refs/pull/*)",
        "risk": "GitHub caches read-only refs/pull/<n>/head and refs/pull/<n>/merge across force-pushes and history rewrites.",
        "action": "If PR history ever held secrets or private files, do NOT rely on force-pushing the existing repo; create a fresh public repo (Path A) or request GitHub Support ref purge.",
    },
    {
        "surface": "forks",
        "title": "Existing Forks & Clones",
        "risk": "Any existing fork or downstream clone preserves pre-rewrite Git objects indefinitely.",
        "action": "Verify zero private forks exist before flipping visibility, or publish to a fresh repository.",
    },
    {
        "surface": "issues_pr_comments",
        "title": "Issues, PR Descriptions & Review Comments",
        "risk": "Issue bodies, PR descriptions, inline comments, and edit histories are not part of Git objects.",
        "action": "Audit and delete/edit any Issues or PR comments containing pasted credentials, customer PII, or internal URLs.",
    },
    {
        "surface": "discussions",
        "title": "GitHub Discussions",
        "risk": "Discussions and Q&A threads may reference confidential strategy, partner names, or private paths.",
        "action": "Review all Discussion categories and archive/delete confidential threads before public visibility.",
    },
    {
        "surface": "ci_logs_artifacts",
        "title": "GitHub Actions CI Logs & Artifacts",
        "risk": "Workflow run logs, build artifacts, and caches can leak environment variables or private fixtures.",
        "action": "Delete sensitive workflow run logs, artifacts, and Actions caches before making the repository public.",
    },
    {
        "surface": "releases_assets",
        "title": "Releases & Uploaded Assets",
        "risk": "GitHub Releases and uploaded tarballs/binaries persist outside the active branch tree.",
        "action": "Audit every release description and uploaded binary asset; remove or recreate stale releases.",
    },
    {
        "surface": "git_lfs",
        "title": "Git LFS Objects",
        "risk": "git-filter-repo does not purge remote Git LFS object storage.",
        "action": "Audit .gitattributes and remote LFS objects separately and purge any confidential datasets or binaries.",
    },
    {
        "surface": "webhooks_deploy_keys",
        "title": "Webhooks, Deploy Keys & Repository Secrets",
        "risk": "Internal webhook endpoints, deploy keys, and environment rules may expose private infrastructure metadata.",
        "action": "Review and rotate webhooks, deploy keys, and GitHub Actions secrets/environments prior to publication.",
    },
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _norm_rel(path: str) -> str:
    s = str(path or "").strip().replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    return s.lstrip("/")


def _is_credential_filename(rel_path: str) -> tuple[bool, bool]:
    """Return ``(is_hard_credential_file, is_template_env_file)``."""
    norm = _norm_rel(rel_path)
    base = Path(norm).name.lower()
    if base in _TEMPLATE_ENV_NAMES:
        return False, True
    if base in _CREDENTIAL_EXACT_NAMES or base.startswith(".env."):
        return True, False
    if base.endswith(_CREDENTIAL_SUFFIXES):
        return True, False
    if base.startswith(("id_rsa", "id_ed25519", "id_ecdsa", "id_dsa")) and not base.endswith(".pub"):
        return True, False
    return False, False


def _is_opaque_binary(rel_path: str) -> bool:
    low = _norm_rel(rel_path).lower()
    return low.endswith(OPAQUE_BINARY_SUFFIXES)


def _looks_binary_bytes(raw: bytes) -> bool:
    if not raw:
        return False
    return b"\x00" in raw[:8192]


def _safe_redact(text: str) -> str:
    return cns_secret_patterns.redact_secrets(str(text or ""))


def _run_git(
    root: Path,
    args: list[str],
    *,
    input_bytes: bytes | None = None,
    timeout: int = 30,
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", "-C", str(root), *args],
        input=input_bytes,
        capture_output=True,
        timeout=timeout,
        check=False,
    )


def _has_git_commits(root: Path) -> bool:
    try:
        proc = _run_git(root, ["rev-parse", "--verify", "HEAD"], timeout=5)
        if proc.returncode == 0:
            return True
        refs = _run_git(root, ["for-each-ref", "--count=1", "refs/"], timeout=5)
        return refs.returncode == 0 and bool(refs.stdout.strip())
    except (OSError, subprocess.SubprocessError):
        return False


def _walk_non_git_files(root: Path) -> list[str]:
    rels: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        cur = Path(dirpath)
        if cur != root and (cur / ".git").exists():
            dirnames[:] = []
            continue
        dirnames[:] = sorted(
            d for d in dirnames if d not in _WALK_SKIP_DIRS and not (cur / d).is_symlink()
        )
        for fname in sorted(filenames):
            fp = cur / fname
            if fp.is_symlink() or not fp.is_file():
                continue
            try:
                rels.append(fp.relative_to(root).as_posix())
            except ValueError:
                continue
    return sorted(set(rels))


def _parse_cat_file_batch(stdout_bytes: bytes) -> list[tuple[str, str, int, bytes]]:
    """Parse ``git cat-file --batch`` binary stdout into ``(sha, obj_type, size, content)``."""
    out: list[tuple[str, str, int, bytes]] = []
    offset = 0
    total = len(stdout_bytes)
    while offset < total:
        nl = stdout_bytes.find(b"\n", offset)
        if nl == -1:
            break
        header = stdout_bytes[offset:nl].decode("utf-8", errors="replace").strip()
        offset = nl + 1
        if not header:
            continue
        parts = header.split(" ")
        if len(parts) >= 2 and parts[1] == "missing":
            continue
        if len(parts) < 3:
            continue
        sha = parts[0]
        obj_type = parts[1]
        try:
            size = int(parts[2])
        except ValueError:
            break
        if size < 0 or offset + size > total:
            break
        content = stdout_bytes[offset : offset + size]
        offset += size
        if offset < total and stdout_bytes[offset : offset + 1] == b"\n":
            offset += 1
        out.append((sha, obj_type, size, content))
    return out


class _FindingCollector:
    def __init__(self) -> None:
        self.findings: dict[str, list[dict[str, Any]]] = {"P0": [], "P1": [], "P2": []}
        self._seen: set[tuple[str, str, str, str]] = set()
        self.sensitive_paths: list[str] = []
        self._seen_paths: set[str] = set()

    def add(
        self,
        severity: str,
        plane: str,
        code: str,
        path: str,
        summary: str,
        remediation: str,
        *,
        details: dict[str, Any] | None = None,
        track_scrub_path: bool = False,
    ) -> None:
        sev = severity if severity in ("P0", "P1", "P2") else "P1"
        clean_path = _safe_redact(_norm_rel(path)) if path else "<repository>"
        clean_summary = _safe_redact(summary)
        clean_remed = _safe_redact(remediation)
        dedup_key = (sev, plane, code, clean_path)
        if dedup_key in self._seen:
            return
        self._seen.add(dedup_key)
        idx = len(self.findings[sev]) + 1
        item: dict[str, Any] = {
            "id": f"PUB-{sev}-{idx:03d}",
            "severity": sev,
            "plane": plane,
            "code": code,
            "path": clean_path,
            "summary": clean_summary,
            "remediation": clean_remed,
        }
        if details:
            item["details"] = details
        self.findings[sev].append(item)
        if track_scrub_path and clean_path and clean_path != "<repository>" and clean_path not in self._seen_paths:
            self._seen_paths.add(clean_path)
            self.sensitive_paths.append(clean_path)


def _read_text_bounded(path: Path, max_bytes: int) -> tuple[str | None, bool, bool]:
    """Return ``(text, is_binary, is_oversize)`` for a working-tree file."""
    if path.is_symlink() or not path.is_file():
        return None, False, False
    try:
        st_size = path.stat().st_size
    except OSError:
        return None, False, False
    if st_size > max_bytes:
        return None, False, True
    try:
        raw = path.read_bytes()
    except OSError:
        return None, False, False
    if _looks_binary_bytes(raw):
        return None, True, False
    return raw.decode("utf-8", errors="replace"), False, False


def _inspect_special_eos_files(
    rel: str,
    text: str,
    *,
    allowed_emails: frozenset[str],
    collector: _FindingCollector,
) -> None:
    base = Path(rel).name.upper()
    if base == "STATE.MD":
        in_pending_inbox = False
        leaked_ids: list[str] = []
        for raw_line in text.splitlines():
            stripped = raw_line.strip()
            if stripped.startswith("### "):
                in_pending_inbox = "pending owner inbox" in stripped.lower()
                continue
            if stripped == "<!-- eos:auto:end -->":
                in_pending_inbox = False
            if re.match(r"^\s*-\s+\*\*message:\*\*", raw_line, re.IGNORECASE) or re.match(
                r"^##\s+OI-\d{8}-\d{6}-\d{3}\b", stripped
            ):
                leaked_ids.append(stripped[:48])
                continue
            m = _OI_LINE_RE.search(raw_line)
            if m and "(metadata only" not in raw_line.lower():
                if in_pending_inbox or ":" in raw_line or "—" in raw_line:
                    leaked_ids.append(m.group(1))
        if leaked_ids:
            collector.add(
                "P1",
                "plane1_working_tree",
                "OWNER_INBOX_LEAK",
                rel,
                f"Tracked STATE.md embeds raw OWNER_INBOX body content ({len(leaked_ids)} reference(s): {', '.join(leaked_ids[:3])}).",
                f"Re-render {rel} with `cns state` (metadata-only summary) and scrub prior commits if raw directives were sensitive.",
                details={"leaked_refs": leaked_ids[:10]},
                track_scrub_path=True,
            )

    elif base == "DECISIONS.MD":
        blocks = re.split(r"(?m)^(?=##\s+D-\d{8}-\d{2}\b)", text)
        local_priv_hits: list[str] = []
        repo_priv_hits: list[str] = []
        for blk in blocks:
            hdr = blk.splitlines()[0].strip() if blk.strip() else ""
            if not hdr.startswith("## D-"):
                continue
            low_blk = blk.lower()
            if (
                re.search(r"(?:^|\n)\s*[-*]?\s*\*\*visibility:\*\*\s*(?:local_private|private)\b", low_blk)
                or re.search(r"(?:^|\n)\s*visibility:\s*(?:local_private|private)\b", low_blk)
                or re.search(r"(?:^|\n)\s*private:\s*true\b", low_blk)
            ):
                local_priv_hits.append(hdr[:60])
            elif (
                re.search(r"(?:^|\n)\s*[-*]?\s*\*\*visibility:\*\*\s*(?:repo_private|tracked)\b", low_blk)
                or re.search(r"(?:^|\n)\s*visibility:\s*(?:repo_private|tracked)\b", low_blk)
                or "private_email" in low_blk
                or _PROSE_CONFIDENTIAL_RE.search(blk)
                or _PROSE_SENSITIVE_BUSINESS_RE.search(blk)
            ):
                repo_priv_hits.append(hdr[:60])
        if local_priv_hits:
            collector.add(
                "P0",
                "plane1_working_tree",
                "PRIVATE_DECISION_TRACKED",
                rel,
                f"Tracked DECISIONS.md contains local_private/private decision(s): {', '.join(local_priv_hits[:3])}.",
                f"Move private decisions into gitignored `.eos-local/` storage and scrub {rel} history.",
                details={"decisions": local_priv_hits[:10]},
                track_scrub_path=True,
            )
        if repo_priv_hits:
            collector.add(
                "P1",
                "plane1_working_tree",
                "PRIVATE_DECISION_TRACKED",
                rel,
                f"Tracked DECISIONS.md contains confidential or repo_private decision(s): {', '.join(repo_priv_hits[:3])}.",
                f"Split confidential decision records into private storage before publishing {rel}.",
                details={"decisions": repo_priv_hits[:10]},
                track_scrub_path=True,
            )

    elif base == "WATCHLIST.MD":
        low = text.lower()
        reasons: list[str] = []
        if re.search(r"\bvisibility:\s*(?:local_private|private)\b|\bprivate:\s*true\b", low):
            collector.add(
                "P0",
                "plane1_working_tree",
                "WATCHLIST_PRIVATE_ENTRY",
                rel,
                "Tracked WATCHLIST.md contains explicit local_private/private entry.",
                f"Remove private entries from {rel} into `.eos-local/`.",
                track_scrub_path=True,
            )
        if re.search(r"\bvisibility:\s*(?:repo_private|tracked)\b", low):
            reasons.append("repo_private visibility marker")
        if _PROSE_CONFIDENTIAL_RE.search(text):
            reasons.append("confidential/NDA marker")
        if _PROSE_SENSITIVE_BUSINESS_RE.search(text):
            reasons.append("sensitive business/HR/financial marker")
        if _INTERNAL_URL_RE.search(text):
            reasons.append("internal/private network URL")
        pii_hits = cns_secret_patterns.scan_pii(text, allowed_emails=allowed_emails)
        non_hard_pii = [p for p in pii_hits if p["kind"] not in ("ssn", "payment_pan")]
        if non_hard_pii:
            reasons.append(f"unallowlisted PII ({', '.join(sorted({p['kind'] for p in non_hard_pii}))})")
        if reasons:
            collector.add(
                "P1",
                "plane1_working_tree",
                "WATCHLIST_SENSITIVE_ENTRY",
                rel,
                f"Tracked WATCHLIST.md contains sensitive entries ({'; '.join(reasons)}).",
                f"Sanitize or relocate sensitive entries out of {rel} before making repository public.",
                details={"reasons": reasons},
                track_scrub_path=True,
            )

    elif Path(rel).name.lower() == "cns_repo_config.yaml":
        reasons = []
        email_hits = [
            p
            for p in cns_secret_patterns.scan_pii(text, allowed_emails=allowed_emails)
            if p["kind"] == "email"
        ]
        if email_hits:
            reasons.append(f"{len(email_hits)} unallowlisted email(s)")
        if _INTERNAL_URL_RE.search(text):
            reasons.append("internal/private URL")
        if reasons:
            collector.add(
                "P1",
                "plane1_working_tree",
                "CONFIG_SENSITIVE_METADATA",
                rel,
                f"Tracked cns_repo_config.yaml contains {', '.join(reasons)} not in allowed_public_emails.",
                f"Remove internal URLs or move public contact emails into `privacy.allowed_public_emails` in {rel}.",
                details={"reasons": reasons},
                track_scrub_path=True,
            )


def _scan_plane1_working_tree(
    root: Path,
    *,
    is_git: bool,
    tracked_files: set[str],
    staged_files: set[str],
    policy: dict[str, Any],
    configured_streams: list[dict[str, Any]],
    max_bytes: int,
    exceptions_path: Path | None,
    collector: _FindingCollector,
) -> dict[str, Any]:
    allowed_emails = (
        frozenset(
            str(e).strip().lower() for e in (policy.get("allowed_public_emails") or []) if str(e).strip()
        )
        | cns_privacy.DEFAULT_PUBLIC_ROLE_EMAILS
    )
    posture = str(policy.get("repo_posture") or "private_may_publish").strip().lower()
    if is_git:
        candidate_files = sorted(tracked_files | staged_files)
    else:
        candidate_files = _walk_non_git_files(root)

    scanned_files = 0
    opaque_binaries: list[str] = []
    oversize_files: list[str] = []

    # Configured streams audit in Plane 1
    for s in configured_streams:
        sid = str(s.get("id") or "<unnamed>").strip()
        vis_norm = str(s.get("_normalized_visibility") or ("local_private" if s.get("private") else "public"))
        is_local_priv = bool(s.get("private", False)) or vis_norm == "local_private"
        is_repo_priv = vis_norm == "repo_private"
        for sp in cns_privacy._stream_paths(s, root):
            hits = cns_privacy._path_has_tracked_or_staged_files(sp, tracked_files | staged_files) if is_git else []
            if is_local_priv and hits:
                collector.add(
                    "P0",
                    "plane1_working_tree",
                    "LOCAL_PRIVATE_STREAM_TRACKED",
                    sp,
                    f"local_private stream {sid!r} has {len(hits)} tracked/staged file(s) in Git.",
                    f"Untrack (`git rm -r --cached {sp}`) and add `{sp}/` to `.gitignore`.",
                    details={"stream_id": sid, "sample_files": hits[:10]},
                    track_scrub_path=True,
                )
            elif is_repo_priv and hits:
                collector.add(
                    "P1",
                    "plane1_working_tree",
                    "REPO_PRIVATE_STREAM_TRACKED",
                    sp,
                    f"repo_private stream {sid!r} has {len(hits)} tracked/staged file(s) in Git.",
                    f"Strip or exclude repo_private stream `{sp}` before flipping repository public.",
                    details={"stream_id": sid, "sample_files": hits[:10]},
                    track_scrub_path=True,
                )

    for rel in candidate_files:
        norm = _norm_rel(rel)
        low = norm.lower()
        is_synth = cns_secret_patterns.is_synthetic_fixture_path(norm)
        full_path = root / norm

        # 1. Credential/key files
        is_hard_cred, is_tmpl_env = _is_credential_filename(norm)
        if is_hard_cred and not is_synth:
            collector.add(
                "P0",
                "plane1_working_tree",
                "CREDENTIAL_FILE_TRACKED",
                norm,
                f"Credential or private key file {norm!r} is present in tracked/working tree.",
                f"Rotate credentials immediately, remove `{norm}` from Git, and scrub Git history.",
                track_scrub_path=True,
            )
        elif is_tmpl_env and not is_synth:
            collector.add(
                "P2",
                "plane1_working_tree",
                "ENV_TEMPLATE_REVIEW",
                norm,
                f"Template environment file {norm!r} is tracked; confirm it contains only placeholders.",
                f"Review `{norm}` to confirm zero real defaults or tokens are present.",
            )

        # 2. Local private storage paths in tracked/staged tree
        if any(low.startswith(pfx) for pfx in _LOCAL_PRIVATE_PREFIXES) or low.startswith("internal/private/"):
            collector.add(
                "P0" if any(low.startswith(pfx) for pfx in _LOCAL_PRIVATE_PREFIXES) else "P1",
                "plane1_working_tree",
                "PRIVATE_PATH_TRACKED",
                norm,
                f"Private-storage path {norm!r} is tracked/staged in Git.",
                f"Untrack (`git rm --cached {norm}`), ensure `.gitignore` covers it, and scrub history.",
                track_scrub_path=True,
            )

        # 3. Opaque binary files
        if _is_opaque_binary(norm) and not is_synth:
            opaque_binaries.append(norm)
            collector.add(
                "P2",
                "plane1_working_tree",
                "OPAQUE_BINARY_TRACKED",
                norm,
                f"Opaque binary asset {norm!r} cannot be text-scanned for embedded metadata or secrets.",
                f"Inspect `{norm}` manually for EXIF/author metadata, embedded data, or confidential content before publishing.",
            )

        text, is_bin, is_oversize = _read_text_bounded(full_path, max_bytes)
        if is_oversize:
            oversize_files.append(norm)
            collector.add(
                "P2",
                "plane1_working_tree",
                "OVERSIZE_WORKING_FILE",
                norm,
                f"Tracked file {norm!r} exceeds max_bytes ({max_bytes}); content was not scanned.",
                "Re-run with higher `--max-bytes` or inspect the file manually.",
            )
            continue
        if is_bin or text is None:
            continue

        scanned_files += 1

        # 4. Special EOS governance files
        if not is_synth:
            _inspect_special_eos_files(
                norm,
                text,
                allowed_emails=allowed_emails,
                collector=collector,
            )

        # 5. Card / EPIC frontmatter visibility checks
        if low.endswith(".md"):
            fm, _body = cns_privacy._split_card_front_matter(full_path)
            if fm:
                vis_raw = fm.get("visibility")
                norm_vis = ""
                if vis_raw is not None:
                    try:
                        norm_vis = cns_privacy.normalize_visibility(vis_raw)
                    except ValueError:
                        norm_vis = "local_private"
                if norm_vis == "local_private" or str(fm.get("source_visibility") or "").lower() == "private_email" or fm.get("private_department") is True:
                    collector.add(
                        "P0",
                        "plane1_working_tree",
                        "LOCAL_PRIVATE_CARD_TRACKED",
                        norm,
                        f"Tracked Markdown artifact {norm!r} carries local_private/private_email metadata.",
                        f"Move `{norm}` into gitignored `.cns-local/streams/` via `cns privacy move` and scrub history.",
                        track_scrub_path=True,
                    )
                elif norm_vis == "repo_private":
                    collector.add(
                        "P1",
                        "plane1_working_tree",
                        "REPO_PRIVATE_CARD_TRACKED",
                        norm,
                        f"Tracked Markdown artifact {norm!r} carries `visibility: repo_private` (not safe for public release).",
                        f"Exclude, split, or move `{norm}` to private storage before making repository public.",
                        track_scrub_path=True,
                    )
                elif not is_synth and (
                    Path(norm).parent.name == "work" and Path(norm).parent.parent.name in ("_cns", "_eos")
                ):
                    reasons = cns_privacy._explain_private_policy_match(
                        visibility=fm.get("visibility"),
                        stream_id=fm.get("stream"),
                        tags=fm.get("tags") if isinstance(fm.get("tags"), list) else [],
                        card_meta=fm,
                        policy=policy,
                        repo_root=root,
                    )
                    if reasons:
                        collector.add(
                            "P1",
                            "plane1_working_tree",
                            "PRIVATE_POLICY_CARD_TRACKED",
                            norm,
                            f"Tracked card {norm!r} matches private policy ({'; '.join(reasons[:3])}).",
                            f"Move `{norm}` into a gitignored private stream via `cns privacy move`.",
                            details={"reasons": reasons},
                            track_scrub_path=True,
                        )

        if is_synth:
            continue

        # 5b. Tracked CRM path outside synthetic fixtures -> P1
        if _CRM_PATH_RE.search(norm):
            collector.add(
                "P1",
                "plane1_working_tree",
                "REPO_PRIVATE_CRM_PATH",
                norm,
                f"Tracked CRM path {norm!r} is present in working tree.",
                f"Move `{norm}` into gitignored private storage or exclude before making repository public.",
                track_scrub_path=True,
            )

        # 6. Secret & PII scans + classify_content_privacy
        secret_hits = cns_secret_patterns.scan_secrets(text)
        if secret_hits:
            kinds = sorted({h["kind"] for h in secret_hits})
            previews = [h["match_preview_redacted"] for h in secret_hits[:3]]
            collector.add(
                "P0",
                "plane1_working_tree",
                "RAW_SECRET_TRACKED",
                norm,
                f"Detected {len(secret_hits)} raw secret/credential(s) ({', '.join(kinds)}) in {norm!r}; previews: {', '.join(previews)}.",
                f"ROTATE exposed credentials immediately, remove from `{norm}`, and scrub Git history.",
                details={"kinds": kinds, "previews": previews, "count": len(secret_hits)},
                track_scrub_path=True,
            )

        pii_hits = cns_secret_patterns.scan_pii(text, allowed_emails=allowed_emails)
        hard_pii = [p for p in pii_hits if p["kind"] in ("ssn", "payment_pan")]
        soft_pii = [p for p in pii_hits if p["kind"] not in ("ssn", "payment_pan")]
        if hard_pii:
            kinds = sorted({p["kind"] for p in hard_pii})
            previews = [p["match_preview_redacted"] for p in hard_pii[:3]]
            collector.add(
                "P0",
                "plane1_working_tree",
                "HARD_PII_TRACKED",
                norm,
                f"Detected hard-never-commit PII ({', '.join(kinds)}) in {norm!r}; previews: {', '.join(previews)}.",
                f"Remove SSN/payment PAN data from `{norm}` and scrub Git history.",
                details={"kinds": kinds, "previews": previews, "count": len(hard_pii)},
                track_scrub_path=True,
            )

        if _is_eos_runtime_or_template_path(norm):
            continue

        classified = cns_privacy.classify_content_privacy(
            text,
            rel_path=norm,
            policy=policy,
            repo_root=root,
            exceptions_path=exceptions_path,
        )
        if classified.get("content_class") == "local_private_only":
            collector.add(
                "P0",
                "plane1_working_tree",
                "LOCAL_PRIVATE_CONTENT",
                norm,
                f"Content classifier marked {norm!r} as local_private_only.",
                f"Move `{norm}` into gitignored `.eos-local/` storage and scrub history.",
                track_scrub_path=True,
            )
        elif classified.get("warnings"):
            warn_codes = [str(w.get("rule_code") or w.get("kind") or "warning") for w in classified["warnings"]]
            collector.add(
                "P1",
                "plane1_working_tree",
                "CONFIDENTIAL_OR_PII_PROSE",
                norm,
                f"Tracked file {norm!r} triggered privacy warnings ({', '.join(sorted(set(warn_codes)))}).",
                f"Review `{norm}` and either redact PII/confidential prose, move to private storage, or grant a human exception.",
                details={"warnings": classified["warnings"][:10]},
                track_scrub_path=True,
            )
        elif soft_pii and not cns_privacy._path_is_explicit_public_stream(norm, root):
            # Fallback if classify_content_privacy skipped soft_pii due to an edge rule
            kinds = sorted({p["kind"] for p in soft_pii})
            collector.add(
                "P1",
                "plane1_working_tree",
                "PII_DETECTED",
                norm,
                f"Tracked file {norm!r} contains unallowlisted PII ({', '.join(kinds)}).",
                f"Remove PII or add public contact emails to `privacy.allowed_public_emails`.",
                details={"kinds": kinds, "count": len(soft_pii)},
                track_scrub_path=True,
            )

    posture_source = str(policy.get("repo_posture_source") or "").strip().lower()
    if posture == "private_team":
        collector.add(
            "P1",
            "plane1_working_tree",
            "POSTURE_PRIVATE_TEAM",
            "eos/cns_repo_config.yaml",
            "Repository posture is configured as `private_team` (permits repo_private files in Git).",
            "Switch `privacy.repo_posture` to `public` or `private_may_publish` and re-pin via `cns privacy posture --set <posture>` before publishing.",
        )
    elif posture == "local_only" and posture_source in ("cns_repo_config", "local_privacy_policy"):
        collector.add(
            "P1",
            "plane1_working_tree",
            "POSTURE_LOCAL_ONLY_EXPLICIT",
            "eos/cns_repo_config.yaml",
            "Repository posture is explicitly configured as `local_only`.",
            "Switch `privacy.repo_posture` to `public` or `private_may_publish` and re-pin via `cns privacy posture --set <posture>` before publishing.",
        )

    return {
        "files_checked": len(candidate_files),
        "text_files_scanned": scanned_files,
        "opaque_binaries": opaque_binaries,
        "oversize_files": oversize_files,
    }


def _git_stderr_excerpt(proc: subprocess.CompletedProcess[bytes], limit: int = 240) -> str:
    raw = (proc.stderr or b"").decode("utf-8", errors="replace").strip()
    return _safe_redact(raw[:limit]) or f"exit {proc.returncode}"


def _detect_incomplete_clone(root: Path) -> dict[str, Any]:
    """Detect shallow and partial (promisor/filtered) clones whose history is incomplete locally.

    ``actions/checkout`` defaults to ``fetch-depth: 1``; such a clone silently hides every older
    commit and blob from ``rev-list --all``, so a history audit must treat it as truncated.
    """
    shallow = False
    try:
        proc = _run_git(root, ["rev-parse", "--is-shallow-repository"], timeout=10)
        if proc.returncode == 0:
            shallow = proc.stdout.decode("utf-8", errors="replace").strip().lower() == "true"
        else:
            # Older Git without --is-shallow-repository: fall back to the shallow marker file.
            git_dir_proc = _run_git(root, ["rev-parse", "--git-dir"], timeout=10)
            if git_dir_proc.returncode == 0:
                git_dir = Path(git_dir_proc.stdout.decode("utf-8", errors="replace").strip())
                if not git_dir.is_absolute():
                    git_dir = root / git_dir
                shallow = (git_dir / "shallow").is_file()
    except (OSError, subprocess.SubprocessError):
        shallow = False

    promisor_remotes: list[str] = []
    partial_ext = ""
    try:
        ext_proc = _run_git(root, ["config", "--get", "extensions.partialclone"], timeout=10)
        if ext_proc.returncode == 0:
            partial_ext = ext_proc.stdout.decode("utf-8", errors="replace").strip()
        prom_proc = _run_git(
            root,
            ["config", "--get-regexp", r"^remote\..*\.(promisor|partialclonefilter)$"],
            timeout=10,
        )
        if prom_proc.returncode == 0:
            for line in prom_proc.stdout.decode("utf-8", errors="replace").splitlines():
                key, _, value = line.strip().partition(" ")
                if not key:
                    continue
                if key.lower().endswith(".promisor") and value.strip().lower() not in ("true", "yes", "on", "1"):
                    continue
                remote_name = key[len("remote.") :].rsplit(".", 1)[0]
                if remote_name and remote_name not in promisor_remotes:
                    promisor_remotes.append(remote_name)
    except (OSError, subprocess.SubprocessError):
        pass

    return {
        "shallow": shallow,
        "partial_clone": bool(partial_ext or promisor_remotes),
        "partial_clone_remote": partial_ext,
        "promisor_remotes": promisor_remotes,
    }


def _collect_unique_git_blobs(root: Path) -> list[tuple[str, list[str], int]]:
    """Return sorted ``[(sha, paths, size), ...]`` across all branches and tags.

    Compatibility wrapper; audits must use ``_collect_unique_git_blobs_with_status`` so a failed
    enumeration is reported instead of looking like an empty (clean) history.
    """
    blobs, _status = _collect_unique_git_blobs_with_status(root)
    return blobs


def _collect_unique_git_blobs_with_status(
    root: Path,
    *,
    partial_clone: bool = False,
) -> tuple[list[tuple[str, list[str], int]], dict[str, Any]]:
    """Return ``(blobs, status)`` where ``status`` records enumeration failures.

    ``status`` keys: ``revlist_failed`` (bool), ``revlist_error`` (redacted stderr excerpt),
    ``batch_check_failed_shas`` (objects whose ``cat-file --batch-check`` chunk failed).
    """
    status: dict[str, Any] = {"revlist_failed": False, "revlist_error": "", "batch_check_failed_shas": 0}
    rev_args = ["rev-list", "--all", "--objects"]
    if partial_clone:
        # Never lazily fetch filtered-out objects from the promisor remote (audit is offline).
        rev_args.append("--missing=allow-promisor")
    try:
        rev_proc = _run_git(root, rev_args, timeout=60)
    except (OSError, subprocess.SubprocessError) as exc:
        status["revlist_failed"] = True
        status["revlist_error"] = _safe_redact(f"{type(exc).__name__}: {exc}")[:240]
        return [], status
    if rev_proc.returncode != 0:
        status["revlist_failed"] = True
        status["revlist_error"] = _git_stderr_excerpt(rev_proc)
        return [], status
    sha_to_paths: dict[str, list[str]] = {}
    # ``rev-list --objects`` prints each path only up to its first newline (older Git versions may
    # emit the remainder as a continuation line, which the shared parser re-joins instead of misreading
    # it as an object SHA). Full newline-safe paths come from ``git log --raw -z`` below.
    for sha, raw_path in cns_privacy._parse_rev_list_objects(rev_proc.stdout):
        rep_path = _norm_rel(raw_path) if raw_path else ""
        bucket = sha_to_paths.setdefault(sha, [])
        if rep_path and rep_path not in bucket:
            bucket.append(rep_path)
    if not partial_clone:
        # Skipped for partial clones: walking trees there could lazily fetch from the promisor remote.
        full_paths: dict[str, list[str]] = {}
        introduced, log_err = cns_privacy._git_range_introduced_paths(root, ["--all"])
        if log_err:
            # Object enumeration itself succeeded; only full path names degrade to rev-list's.
            status["path_enumeration_error"] = log_err
            _LOG.warning("audit-public: %s; reporting rev-list path names (may be cut at newlines)", log_err)
        for sha, raw_path in introduced:
            rep_path = _norm_rel(raw_path) if raw_path else ""
            if rep_path and sha in sha_to_paths:
                bucket = full_paths.setdefault(sha, [])
                if rep_path not in bucket:
                    bucket.append(rep_path)
        for sha, paths in full_paths.items():
            sha_to_paths[sha] = paths

    if not sha_to_paths:
        return [], status

    ordered_shas = list(sha_to_paths.keys())
    blobs: list[tuple[str, list[str], int]] = []
    chunk_size = 2000
    for i in range(0, len(ordered_shas), chunk_size):
        chunk = ordered_shas[i : i + chunk_size]
        payload = ("\n".join(chunk) + "\n").encode("utf-8")
        try:
            chk_proc = _run_git(root, ["cat-file", "--batch-check"], input_bytes=payload, timeout=60)
        except (OSError, subprocess.SubprocessError):
            status["batch_check_failed_shas"] += len(chunk)
            continue
        if chk_proc.returncode != 0:
            status["batch_check_failed_shas"] += len(chunk)
            continue
        for raw_out in chk_proc.stdout.splitlines():
            parts = raw_out.decode("utf-8", errors="replace").strip().split(" ")
            if len(parts) == 2 and parts[1] == "missing":
                # Listed by rev-list but absent from the object store: history is incomplete.
                status["batch_check_failed_shas"] += 1
                continue
            if len(parts) < 3:
                continue
            sha, obj_type, size_str = parts[0], parts[1], parts[2]
            if obj_type != "blob":
                continue
            try:
                size = int(size_str)
            except ValueError:
                continue
            paths = sha_to_paths.get(sha) or [""]
            blobs.append((sha, paths, size))

    blobs.sort(key=lambda item: (item[1][0] if item[1] else "", item[0]))
    return blobs, status


def _scan_plane2_git_history(
    root: Path,
    *,
    is_git: bool,
    tracked_files: set[str],
    policy: dict[str, Any],
    configured_streams: list[dict[str, Any]],
    max_blobs: int,
    max_bytes: int,
    collector: _FindingCollector,
    strict: bool = False,
    allow_truncated_history: bool = False,
) -> tuple[dict[str, Any], dict[str, int]]:
    eff_max_blobs = max(0, int(max_blobs))
    eff_max_bytes = max(0, int(max_bytes))
    allowed_emails = (
        frozenset(
            str(e).strip().lower() for e in (policy.get("allowed_public_emails") or []) if str(e).strip()
        )
        | cns_privacy.DEFAULT_PUBLIC_ROLE_EMAILS
    )

    if not is_git or not _has_git_commits(root):
        stats = {
            "total_unique_blobs": 0,
            "scanned_blobs": 0,
            "skipped_binary_blobs": 0,
            "skipped_oversize_blobs": 0,
            "unscanned_blobs": 0,
            "max_blobs": eff_max_blobs,
            "max_bytes": eff_max_bytes,
        }
        return {"is_git_repo": is_git, "historical_findings_count": 0}, stats

    clone_state = _detect_incomplete_clone(root)
    all_blobs, enum_status = _collect_unique_git_blobs_with_status(
        root, partial_clone=bool(clone_state["partial_clone"])
    )
    total_unique = len(all_blobs)
    blobs_to_inspect = all_blobs[:eff_max_blobs]
    beyond_limit = max(0, total_unique - len(blobs_to_inspect))

    private_stream_prefixes: list[tuple[str, bool]] = []
    for s in configured_streams:
        vis_norm = str(s.get("_normalized_visibility") or ("local_private" if s.get("private") else "public"))
        is_local = bool(s.get("private", False)) or vis_norm == "local_private"
        is_repo_priv = vis_norm == "repo_private"
        if is_local or is_repo_priv:
            for sp in cns_privacy._stream_paths(s, root):
                clean_sp = _norm_rel(sp).rstrip("/")
                if clean_sp:
                    private_stream_prefixes.append((clean_sp + "/", is_local))

    scanned_blobs = 0
    skipped_binary_blobs = 0
    skipped_oversize_blobs = 0
    content_fetch_list: list[tuple[str, list[str], int]] = []

    def _check_blob_paths(sha: str, paths: list[str]) -> bool:
        """Check historical path-based rules; returns True if all paths are synthetic fixtures."""
        all_synth = bool(paths) and all(cns_secret_patterns.is_synthetic_fixture_path(p) for p in paths if p)
        for p in paths:
            if not p:
                continue
            low = p.lower()
            is_synth = cns_secret_patterns.is_synthetic_fixture_path(p)
            is_deleted = p not in tracked_files
            hist_tag = "deleted historical" if is_deleted else "historical"

            is_cred, _is_tmpl = _is_credential_filename(p)
            if is_cred and not is_synth:
                collector.add(
                    "P0",
                    "plane2_git_history",
                    "HISTORICAL_CREDENTIAL_FILE",
                    p,
                    f"Git history contains {hist_tag} credential/key file {p!r} (blob {sha[:12]}).",
                    f"Rotate any secrets that ever lived in `{p}` and scrub history (Path A fresh repo or Path C `git-filter-repo`).",
                    details={"blob_sha": sha, "deleted_from_head": is_deleted},
                    track_scrub_path=True,
                )

            if any(low.startswith(pfx) for pfx in _LOCAL_PRIVATE_PREFIXES) and not is_synth:
                collector.add(
                    "P0",
                    "plane2_git_history",
                    "HISTORICAL_LOCAL_PRIVATE_FILE",
                    p,
                    f"Git history contains {hist_tag} local-private path {p!r} (blob {sha[:12]}).",
                    f"Remove `{p}` across all commits using Path A or Path C.",
                    details={"blob_sha": sha, "deleted_from_head": is_deleted},
                    track_scrub_path=True,
                )
            elif (
                not is_synth
                and (
                    any(low.startswith(pfx) for pfx in _HISTORICAL_PRIVATE_PREFIXES)
                    or _CRM_PATH_RE.search(p)
                )
            ):
                collector.add(
                    "P1",
                    "plane2_git_history",
                    "HISTORICAL_PRIVATE_PATH",
                    p,
                    f"Git history contains {hist_tag} internal/CRM path {p!r} (blob {sha[:12]}).",
                    f"Review and scrub `{p}` from Git history before publishing.",
                    details={"blob_sha": sha, "deleted_from_head": is_deleted},
                    track_scrub_path=True,
                )

            for stream_pfx, is_local_stream in private_stream_prefixes:
                if low.startswith(stream_pfx.lower()) and not is_synth:
                    collector.add(
                        "P0" if is_local_stream else "P1",
                        "plane2_git_history",
                        "HISTORICAL_PRIVATE_STREAM_FILE",
                        p,
                        f"Git history contains {hist_tag} private-stream file {p!r} (blob {sha[:12]}).",
                        f"Scrub `{p}` from Git history before publishing.",
                        details={"blob_sha": sha, "deleted_from_head": is_deleted},
                        track_scrub_path=True,
                    )
        return all_synth

    for sha, paths, size in blobs_to_inspect:
        _check_blob_paths(sha, paths)
        if size > eff_max_bytes:
            skipped_oversize_blobs += 1
            collector.add(
                "P2",
                "plane2_git_history",
                "HISTORICAL_OVERSIZE_BLOB",
                paths[0] if paths and paths[0] else sha[:12],
                f"Historical blob {sha[:12]} ({paths[0] if paths else '?'}) size {size} exceeds max_bytes ({eff_max_bytes}); skipped.",
                "Re-run with larger `--max-bytes` or inspect/purge this blob manually.",
                details={"blob_sha": sha, "size": size},
            )
            continue
        content_fetch_list.append((sha, paths, size))

    sha_map = {sha: paths for sha, paths, _sz in content_fetch_list}
    batch_chunk = 500
    failed_chunk_blobs = 0
    failed_chunks = 0
    first_batch_err = ""
    for i in range(0, len(content_fetch_list), batch_chunk):
        sub = content_fetch_list[i : i + batch_chunk]
        payload = ("\n".join(item[0] for item in sub) + "\n").encode("utf-8")
        batch_proc = _run_git(root, ["cat-file", "--batch"], input_bytes=payload, timeout=90)
        if batch_proc.returncode != 0:
            failed_chunk_blobs += len(sub)
            failed_chunks += 1
            if not first_batch_err:
                err_lines = (batch_proc.stderr or b"").decode("utf-8", errors="replace").strip().splitlines()
                first_batch_err = _safe_redact(err_lines[0][:160]) if err_lines else f"exit code {batch_proc.returncode}"
            continue
        for sha, _obj_type, _sz, raw_bytes in _parse_cat_file_batch(batch_proc.stdout):
            paths = sha_map.get(sha) or [""]
            rep_path = paths[0] if paths and paths[0] else f"blob:{sha[:12]}"
            if _looks_binary_bytes(raw_bytes):
                skipped_binary_blobs += 1
                continue
            scanned_blobs += 1
            if paths and all(cns_secret_patterns.is_synthetic_fixture_path(p) for p in paths if p):
                continue
            text = raw_bytes.decode("utf-8", errors="replace")

            secret_hits = cns_secret_patterns.scan_secrets(text)
            if secret_hits:
                kinds = sorted({h["kind"] for h in secret_hits})
                previews = [h["match_preview_redacted"] for h in secret_hits[:3]]
                collector.add(
                    "P0",
                    "plane2_git_history",
                    "HISTORICAL_RAW_SECRET",
                    rep_path,
                    f"Historical Git blob {sha[:12]} ({rep_path}) contains {len(secret_hits)} raw secret(s) ({', '.join(kinds)}); previews: {', '.join(previews)}.",
                    f"ROTATE exposed credentials immediately and rewrite/replace history (Path A fresh repo or Path C).",
                    details={"blob_sha": sha, "paths": paths[:5], "kinds": kinds, "previews": previews},
                    track_scrub_path=bool(paths and paths[0]),
                )

            hard_pii = [
                p
                for p in cns_secret_patterns.scan_pii(text, allowed_emails=allowed_emails)
                if p["kind"] in ("ssn", "payment_pan")
            ]
            if hard_pii:
                kinds = sorted({p["kind"] for p in hard_pii})
                collector.add(
                    "P0",
                    "plane2_git_history",
                    "HISTORICAL_HARD_PII",
                    rep_path,
                    f"Historical Git blob {sha[:12]} ({rep_path}) contains hard-never-commit PII ({', '.join(kinds)}).",
                    "Scrub historical blob via Path A or Path C.",
                    details={"blob_sha": sha, "paths": paths[:5], "kinds": kinds},
                    track_scrub_path=bool(paths and paths[0]),
                )

            if any(p.lower().endswith(".md") for p in paths) and text.lstrip().startswith("---"):
                parts = text.split("---", 2)
                if len(parts) >= 3:
                    try:
                        fm = cns_config.yaml_safe_load(parts[1]) or {}
                    except Exception:  # noqa: BLE001
                        fm = {}
                    if isinstance(fm, dict):
                        vis_raw = fm.get("visibility")
                        vis_norm = ""
                        if vis_raw is not None:
                            try:
                                vis_norm = cns_privacy.normalize_visibility(vis_raw)
                            except ValueError:
                                vis_norm = "local_private"
                        if (
                            vis_norm == "local_private"
                            or str(fm.get("source_visibility") or "").lower() == "private_email"
                            or fm.get("private_department") is True
                        ):
                            collector.add(
                                "P0",
                                "plane2_git_history",
                                "HISTORICAL_LOCAL_PRIVATE_CARD",
                                rep_path,
                                f"Historical Markdown blob {sha[:12]} ({rep_path}) carries local_private/private_email metadata.",
                                "Scrub historical card via Path A or Path C.",
                                details={"blob_sha": sha, "paths": paths[:5]},
                                track_scrub_path=bool(paths and paths[0]),
                            )
                        elif vis_norm == "repo_private":
                            collector.add(
                                "P1",
                                "plane2_git_history",
                                "HISTORICAL_REPO_PRIVATE_CARD",
                                rep_path,
                                f"Historical Markdown blob {sha[:12]} ({rep_path}) carries `visibility: repo_private`.",
                                "Scrub historical card before public release (Path A or Path C).",
                                details={"blob_sha": sha, "paths": paths[:5]},
                                track_scrub_path=bool(paths and paths[0]),
                            )

    unscanned_blobs = beyond_limit + skipped_oversize_blobs + failed_chunk_blobs
    is_shallow = bool(clone_state.get("shallow"))
    is_partial = bool(clone_state.get("partial_clone"))
    revlist_failed = bool(enum_status.get("revlist_failed"))
    batch_check_failed = int(enum_status.get("batch_check_failed_shas") or 0)
    history_incomplete = is_shallow or is_partial or revlist_failed or batch_check_failed > 0
    # Strict audits fail closed on any unscanned or locally-incomplete history unless overridden.
    truncation_overridden = bool(allow_truncated_history and (unscanned_blobs > 0 or history_incomplete))
    truncation_severity = "P1" if (strict and not allow_truncated_history) else "P2"
    override_suffix = (
        " WARNING: incomplete history explicitly accepted via --allow-truncated-history."
        if allow_truncated_history
        else ""
    )
    if allow_truncated_history and history_incomplete:
        _LOG.warning(
            "audit-public --allow-truncated-history: Git history is incomplete locally "
            "(shallow=%s, partial_clone=%s, rev-list failed=%s, batch-check failed objects=%d); "
            "historical secrets may be missed.",
            is_shallow,
            is_partial,
            revlist_failed,
            batch_check_failed,
        )
    if is_shallow:
        collector.add(
            truncation_severity,
            "plane2_git_history",
            "SHALLOW_CLONE_HISTORY",
            "<git-history>",
            "Repository is a shallow clone; commits and blobs older than the shallow boundary were not scanned."
            + override_suffix,
            "Run `git fetch --unshallow` (in CI: `actions/checkout` with `fetch-depth: 0`) and re-run "
            "`cns audit-public`, or pass `--allow-truncated-history` to accept incomplete coverage explicitly.",
            details={"shallow": True},
        )
    if is_partial:
        collector.add(
            truncation_severity,
            "plane2_git_history",
            "PARTIAL_CLONE_HISTORY",
            "<git-history>",
            "Repository is a partial (filtered/promisor) clone; filtered-out historical objects are not present "
            "locally and were not scanned." + override_suffix,
            "Re-run on a full clone (`git clone --no-filter` or `git fetch --refetch`), or pass "
            "`--allow-truncated-history` to accept incomplete coverage explicitly.",
            details={
                "partial_clone_remote": clone_state.get("partial_clone_remote") or "",
                "promisor_remotes": list(clone_state.get("promisor_remotes") or [])[:10],
            },
        )
    if revlist_failed or batch_check_failed > 0:
        err = str(enum_status.get("revlist_error") or "")
        summary = (
            f"`git rev-list --all --objects` failed ({err}); no historical blobs could be enumerated."
            if revlist_failed
            else f"`git cat-file --batch-check` could not resolve {batch_check_failed} historical object(s)."
        )
        collector.add(
            truncation_severity,
            "plane2_git_history",
            "HISTORY_ENUMERATION_FAILED",
            "<git-history>",
            summary + override_suffix,
            "Verify Git object integrity (`git fsck --full`) and re-run `cns audit-public`, or publish via "
            "clean orphan Path A.",
            details={
                "revlist_failed": revlist_failed,
                "revlist_error": err,
                "batch_check_failed_objects": batch_check_failed,
            },
        )
    if truncation_overridden and unscanned_blobs > 0:
        _LOG.warning(
            "audit-public --allow-truncated-history: %d historical blob(s) were NOT content-scanned "
            "(%d beyond max_blobs, %d over max_bytes, %d failed cat-file); history coverage is incomplete.",
            unscanned_blobs,
            beyond_limit,
            skipped_oversize_blobs,
            failed_chunk_blobs,
        )
    if failed_chunk_blobs > 0:
        collector.add(
            truncation_severity,
            "plane2_git_history",
            "HISTORY_BATCH_SCAN_FAILED",
            "<git-history>",
            f"`git cat-file --batch` failed for {failed_chunk_blobs} historical blob(s) across {failed_chunks} chunk(s) ({first_batch_err}).",
            "Verify Git object integrity (`git fsck`) and re-run `cns audit-public`, or publish via clean orphan Path A.",
            details={
                "failed_chunk_blobs": failed_chunk_blobs,
                "failed_chunks": failed_chunks,
                "error": first_batch_err,
            },
        )
    if unscanned_blobs > 0:
        override_note = (
            " WARNING: truncated history explicitly accepted via --allow-truncated-history; coverage is incomplete."
            if truncation_overridden
            else ""
        )
        rerun_flags = f"--max-blobs {total_unique}"
        if skipped_oversize_blobs > 0:
            rerun_flags += f" --max-bytes <bytes larger than the biggest skipped blob; currently {eff_max_bytes}>"
        collector.add(
            truncation_severity,
            "plane2_git_history",
            "UNSCANNED_HISTORY_BLOBS",
            "<git-history>",
            f"{unscanned_blobs} historical Git blob(s) were not content-scanned ({beyond_limit} beyond max_blobs={eff_max_blobs}, {skipped_oversize_blobs} > max_bytes={eff_max_bytes}, {failed_chunk_blobs} failed cat-file).{override_note}",
            f"Re-run with `{rerun_flags}` (or publish via clean orphan Path A) for complete history coverage, or pass `--allow-truncated-history` to accept incomplete coverage explicitly.",
            details={
                "total_unique_blobs": total_unique,
                "beyond_max_blobs": beyond_limit,
                "skipped_oversize_blobs": skipped_oversize_blobs,
                "failed_chunk_blobs": failed_chunk_blobs,
                "unscanned_blobs": unscanned_blobs,
            },
        )

    stats = {
        "total_unique_blobs": total_unique,
        "scanned_blobs": scanned_blobs,
        "skipped_binary_blobs": skipped_binary_blobs,
        "skipped_oversize_blobs": skipped_oversize_blobs,
        "unscanned_blobs": unscanned_blobs,
        "max_blobs": eff_max_blobs,
        "max_bytes": eff_max_bytes,
    }
    return {
        "is_git_repo": True,
        "beyond_max_blobs": beyond_limit,
        "truncation_overridden": truncation_overridden,
        "shallow_clone": is_shallow,
        "partial_clone": is_partial,
        "history_enumeration_failed": bool(revlist_failed or batch_check_failed > 0),
    }, stats


def _scan_plane3_git_metadata(
    root: Path,
    *,
    is_git: bool,
    policy: dict[str, Any],
    configured_streams: list[dict[str, Any]],
    collector: _FindingCollector,
    max_commits: int = DEFAULT_MAX_COMMITS,
    strict: bool = False,
    allow_truncated_history: bool = False,
) -> dict[str, Any]:
    truncation_severity = "P1" if (strict and not allow_truncated_history) else "P2"
    override_suffix = (
        " WARNING: truncated commit-log coverage explicitly accepted via --allow-truncated-history."
        if allow_truncated_history
        else ""
    )
    allowed_emails = (
        frozenset(
            str(e).strip().lower() for e in (policy.get("allowed_public_emails") or []) if str(e).strip()
        )
        | cns_privacy.DEFAULT_PUBLIC_ROLE_EMAILS
    )
    private_epic_ids: set[str] = set()
    private_stream_paths: list[str] = []
    for s in configured_streams:
        if bool(s.get("private", False)) or s.get("_normalized_visibility") in ("local_private", "repo_private"):
            for sp in cns_privacy._stream_paths(s, root):
                clean_sp = _norm_rel(sp).rstrip("/")
                if clean_sp and clean_sp not in private_stream_paths:
                    private_stream_paths.append(clean_sp)
    for ep_dir in cns_privacy._discover_epic_dirs_for_privacy(root, configured_streams, policy):
        if cns_privacy.is_epic_in_private_stream(root, ep_dir, policy=policy, configured_streams=configured_streams):
            private_epic_ids.add(ep_dir.name)
            m = re.match(r"^(EPIC_\d+_[A-Z0-9]{3})", ep_dir.name)
            if m:
                private_epic_ids.add(m.group(1))

    if not is_git or not _has_git_commits(root):
        return {
            "is_git_repo": is_git,
            "commits_scanned": 0,
            "commits_truncated": False,
            "author_emails": [],
            "branches_checked": 0,
            "tags_checked": 0,
            "submodules": [],
        }

    log_proc = _run_git(
        root,
        [
            "log",
            "--all",
            f"--max-count={max_commits + 1}",
            "--format=%H%x1f%an%x1f%ae%x1f%cn%x1f%ce%x1f%s%x1f%b%x1e",
        ],
        timeout=60,
    )
    log_failed = log_proc.returncode != 0
    if log_failed:
        collector.add(
            truncation_severity,
            "plane3_git_metadata",
            "GIT_LOG_FAILED",
            "<git-log>",
            f"`git log --all` failed ({_git_stderr_excerpt(log_proc)}); commit messages and author emails were not scanned."
            + override_suffix,
            "Verify Git object integrity (`git fsck --full`) and re-run `cns audit-public`, or publish via clean orphan Path A.",
        )
    raw_records = [r for r in log_proc.stdout.decode("utf-8", errors="replace").split("\x1e") if r.strip()]
    commits_truncated = len(raw_records) > max_commits
    records = raw_records[:max_commits]

    email_index: dict[str, dict[str, Any]] = {}
    for rec in records:
        fields = rec.lstrip("\r\n").split("\x1f")
        if len(fields) < 7:
            continue
        sha, a_name, a_email, c_name, c_email, subject, body = fields[:7]
        for role_name, role_email in ((a_name, a_email), (c_name, c_email)):
            em = role_email.strip()
            if not em:
                continue
            em_low = em.lower()
            is_noreply = em_low.endswith(_NOREPLY_EMAIL_SUFFIXES) or em_low.startswith("noreply@")
            is_allowed = em_low in allowed_emails
            entry = email_index.setdefault(
                em_low,
                {
                    "email": em,
                    "names": [],
                    "commit_count": 0,
                    "is_noreply": is_noreply,
                    "is_allowed_public": is_allowed,
                },
            )
            clean_name = _safe_redact(role_name.strip())
            if clean_name and clean_name not in entry["names"]:
                entry["names"].append(clean_name)
            entry["commit_count"] += 1

        msg = f"{subject}\n{body}".strip()
        if msg:
            secret_hits = cns_secret_patterns.scan_secrets(msg)
            if secret_hits:
                kinds = sorted({h["kind"] for h in secret_hits})
                collector.add(
                    "P0",
                    "plane3_git_metadata",
                    "COMMIT_MSG_SECRET",
                    f"commit:{sha[:12]}",
                    f"Commit {sha[:12]} message contains raw secret/credential ({', '.join(kinds)}).",
                    "ROTATE exposed credentials and rewrite commit history (Path A orphan release or Path C).",
                    details={"commit_sha": sha, "kinds": kinds},
                )
            priv_hits: list[str] = []
            for pfx in (".eos-local/", "internal/private/", "internal/founder-private/"):
                if pfx in msg.lower():
                    priv_hits.append(pfx)
            for sp in private_stream_paths:
                if sp.lower() in msg.lower():
                    priv_hits.append(sp)
            for ep_id in sorted(private_epic_ids):
                if re.search(rf"\b{re.escape(ep_id)}\b", msg):
                    priv_hits.append(ep_id)
            if cns_secret_patterns.LOCAL_HOME_PATH_PATTERN.search(msg):
                priv_hits.append("local_home_path")
            if priv_hits:
                collector.add(
                    "P1",
                    "plane3_git_metadata",
                    "COMMIT_MSG_PRIVATE_REF",
                    f"commit:{sha[:12]}",
                    f"Commit {sha[:12]} message references private path/slug ({', '.join(sorted(set(priv_hits))[:4])}).",
                    "Rewrite commit messages or start from a clean orphan public commit (Path A).",
                    details={"commit_sha": sha, "matches": sorted(set(priv_hits))[:10]},
                )

    if commits_truncated:
        if allow_truncated_history:
            _LOG.warning(
                "audit-public --allow-truncated-history: commit-message scan stopped at max_commits=%d.",
                max_commits,
            )
        collector.add(
            truncation_severity,
            "plane3_git_metadata",
            "COMMIT_LOG_TRUNCATED",
            "<git-log>",
            f"Commit message scan stopped at max_commits={max_commits}; older commit messages were not scanned."
            + override_suffix,
            "Publish via clean orphan Path A or run an unfiltered git log audit manually, or pass "
            "`--allow-truncated-history` to accept incomplete coverage explicitly.",
        )

    author_emails_list = sorted(email_index.values(), key=lambda x: x["email"].lower())
    signoff_emails = [
        e for e in author_emails_list if not e["is_noreply"] and not e["is_allowed_public"]
    ]
    if signoff_emails:
        sample = ", ".join(e["email"] for e in signoff_emails[:8])
        more = f" (+{len(signoff_emails) - 8} more)" if len(signoff_emails) > 8 else ""
        collector.add(
            "P2",
            "plane3_git_metadata",
            "COMMIT_AUTHOR_EMAILS",
            "<git-log>",
            f"{len(signoff_emails)} unique non-noreply author/committer email(s) appear in Git commit history: {sample}{more}.",
            "Confirm these emails are safe to expose publicly, add intentionally public ones to `allowed_public_emails`, or squash into an orphan release (Path A).",
            details={"emails": [e["email"] for e in signoff_emails], "total_unique": len(author_emails_list)},
        )

    def _scan_refs(ref_prefix: str, ref_kind: str) -> list[str]:
        proc = _run_git(root, ["for-each-ref", "--format=%(refname:short)", ref_prefix], timeout=15)
        if proc.returncode != 0:
            return []
        refs = [ln.strip() for ln in proc.stdout.decode("utf-8", errors="replace").splitlines() if ln.strip()]
        for ref_name in refs:
            safe_ref_name = _safe_redact(ref_name)
            if cns_secret_patterns.scan_secrets(ref_name):
                collector.add(
                    "P0",
                    "plane3_git_metadata",
                    f"{ref_kind.upper()}_NAME_SECRET",
                    f"{ref_kind}:{safe_ref_name}",
                    f"Git {ref_kind} name contains a secret-like token.",
                    f"Rotate token and delete/recreate {ref_kind}.",
                )
                continue
            matched_priv = any(ep in ref_name for ep in private_epic_ids) or bool(
                _SENSITIVE_REF_RE.search(ref_name)
            )
            if matched_priv and ref_name not in ("main", "master"):
                collector.add(
                    "P1",
                    "plane3_git_metadata",
                    f"{ref_kind.upper()}_NAME_SENSITIVE",
                    f"{ref_kind}:{safe_ref_name}",
                    f"Git {ref_kind} name {safe_ref_name!r} exposes an internal/CRM/private slug.",
                    f"Rename or delete local {ref_kind} before pushing to a public remote.",
                )
        return refs

    branches = _scan_refs("refs/heads", "branch")
    tags = _scan_refs("refs/tags", "tag")

    submodules: list[dict[str, str]] = []
    gm_path = root / ".gitmodules"
    if gm_path.is_file() and not gm_path.is_symlink():
        raw_gm = gm_path.read_text(encoding="utf-8", errors="replace")
        if cns_secret_patterns.scan_secrets(raw_gm):
            collector.add(
                "P0",
                "plane3_git_metadata",
                "GITMODULES_SECRET",
                ".gitmodules",
                "Submodule configuration `.gitmodules` contains embedded credentials.",
                "Remove credentials from `.gitmodules` and scrub Git history.",
                track_scrub_path=True,
            )
        cp = configparser.RawConfigParser()
        try:
            cp.read_string(raw_gm)
            for sec in cp.sections():
                sm_url = cp.get(sec, "url", fallback="").strip()
                sm_path = cp.get(sec, "path", fallback=sec).strip()
                if sm_url or sm_path:
                    submodules.append({"section": sec, "path": sm_path, "url": _safe_redact(sm_url)})
                if sm_url:
                    if cns_secret_patterns.LOCAL_HOME_PATH_PATTERN.search(sm_url) or sm_url.startswith(("file://", "/", "../")):
                        collector.add(
                            "P1",
                            "plane3_git_metadata",
                            "GITMODULES_LOCAL_URL",
                            ".gitmodules",
                            f"Submodule {sm_path!r} points to a local/relative path.",
                            "Replace with a public HTTPS URL or remove the private submodule before publishing.",
                            track_scrub_path=True,
                        )
                    elif _INTERNAL_URL_RE.search(sm_url):
                        collector.add(
                            "P1",
                            "plane3_git_metadata",
                            "GITMODULES_INTERNAL_URL",
                            ".gitmodules",
                            f"Submodule {sm_path!r} points to an internal/private network URL.",
                            "Ensure all submodules reference public repositories or remove private submodules.",
                            track_scrub_path=True,
                        )
                    else:
                        collector.add(
                            "P2",
                            "plane3_git_metadata",
                            "GITMODULES_PUBLIC_REVIEW",
                            ".gitmodules",
                            f"Submodule {sm_path!r} ({_safe_redact(sm_url)}) should be verified public and accessible.",
                            "Confirm target submodule repository is public before publishing.",
                        )
        except configparser.Error:
            pass

    return {
        "is_git_repo": True,
        "commits_scanned": len(records),
        "commits_truncated": commits_truncated,
        "git_log_failed": log_failed,
        "truncation_overridden": bool(allow_truncated_history and (commits_truncated or log_failed)),
        "author_emails": author_emails_list,
        "signoff_emails_count": len(signoff_emails),
        "branches_checked": len(branches),
        "tags_checked": len(tags),
        "submodules": submodules,
    }


def _scan_plane4_cross_boundary(
    root: Path,
    **kwargs: Any,
) -> dict[str, Any]:
    """Plane 4 under one ``repo_scan_scope`` so PRIV-06 epic scope is derived once, not per file."""
    with cns_privacy.repo_scan_scope():
        return _scan_plane4_cross_boundary_impl(root, **kwargs)


def _scan_plane4_cross_boundary_impl(
    root: Path,
    *,
    is_git: bool,
    tracked_files: set[str],
    staged_files: set[str],
    policy: dict[str, Any],
    max_bytes: int,
    exceptions_path: Path | None,
    ledger_path: Path | None,
    collector: _FindingCollector,
) -> dict[str, Any]:
    candidate_files = sorted(tracked_files | staged_files) if is_git else _walk_non_git_files(root)

    priv06_count = 0
    local_home_count = 0

    for rel in candidate_files:
        norm = _norm_rel(rel)
        if cns_secret_patterns.is_synthetic_fixture_path(norm):
            continue
        full_p = root / norm
        text, is_bin, is_oversize = _read_text_bounded(full_p, max_bytes)
        if is_bin or is_oversize or text is None:
            continue

        if norm.lower().endswith(".md"):
            fm, body = cns_privacy._split_card_front_matter(full_p)
            p6_hits = cns_privacy.check_priv06_references(
                root,
                card_path=full_p,
                meta=fm,
                body=body,
                policy=policy,
                redact_findings=True,
            )
            for hit in p6_hits:
                priv06_count += 1
                collector.add(
                    "P1",
                    "plane4_cross_boundary",
                    "PRIV-06",
                    norm,
                    str(hit.get("reason") or f"PRIV-06 cross-boundary private reference in {norm!r}."),
                    str(hit.get("remediation") or "Remove private path/epic references from public artifacts."),
                    details=hit.get("details"),
                    track_scrub_path=True,
                )

        home_matches = list(cns_secret_patterns.LOCAL_HOME_PATH_PATTERN.finditer(text))
        if home_matches:
            local_home_count += len(home_matches)
            line_nums = sorted({text[: m.start()].count("\n") + 1 for m in home_matches})
            collector.add(
                "P1",
                "plane4_cross_boundary",
                "LOCAL_HOME_PATH",
                norm,
                f"Detected {len(home_matches)} local machine home-directory path(s) in {norm!r} (line(s) {', '.join(str(n) for n in line_nums[:5])}).",
                f"Replace local machine paths in `{norm}` with repo-relative or placeholder paths.",
                details={"lines": line_nums[:20], "count": len(home_matches)},
                track_scrub_path=True,
            )

    active_exceptions: list[dict[str, Any]] = []
    exceptions_error = ""
    try:
        active_exceptions = cns_privacy.list_privacy_exceptions(
            root,
            include_expired=False,
            exceptions_path=exceptions_path,
        )
    except cns_privacy.PrivacyPolicyError as exc:
        exceptions_error = str(exc)
        collector.add(
            "P1",
            "plane4_cross_boundary",
            "PRIVACY_EXCEPTIONS_TAMPERED",
            ".eos/privacy_exceptions.json",
            f"Out-of-band privacy exceptions ledger failed security verification: {exc}",
            "Inspect permissions (`0o600`) and integrity of `privacy_exceptions.json` before publishing.",
        )

    for exc_rec in active_exceptions:
        exc_id = str(exc_rec.get("id") or "?")
        exc_rule = str(exc_rec.get("rule_code") or "?")
        exc_rel = str(exc_rec.get("rel_path") or "?")
        exc_reason = str(exc_rec.get("reason") or "")
        collector.add(
            "P2",
            "plane4_cross_boundary",
            "ACTIVE_PRIVACY_EXCEPTION",
            exc_rel,
            f"Active privacy exception {exc_id} ([{exc_rule}] by {exc_rec.get('granted_by', 'human')}: {_safe_redact(exc_reason)}) requires human re-confirmation before public release.",
            f"Re-confirm `{exc_rel}` is safe for public exposure or revoke exception `{exc_id}` via `cns privacy exception revoke {exc_id}`.",
            details={
                "exception_id": exc_id,
                "rule_code": exc_rule,
                "expires_at": exc_rec.get("expires_at"),
                "granted_by": exc_rec.get("granted_by"),
            },
        )

    pin_status = cns_privacy.verify_repo_privacy_pin(
        root,
        policy,
        ledger_path=Path(ledger_path).expanduser().resolve() if ledger_path is not None else None,
    )
    if not pin_status.get("valid", True):
        collector.add(
            "P1",
            "plane4_cross_boundary",
            "POLICY_PIN_TAMPERED",
            "eos/cns_repo_config.yaml",
            str(pin_status.get("message") or "Repository privacy posture pin mismatch or tampered ledger."),
            "Inspect `cns_repo_config.yaml` and re-pin explicitly as a human via `cns privacy posture --set <posture>`.",
            details={"reason": pin_status.get("reason")},
        )
    elif pin_status.get("unpinned_relaxed_remote"):
        collector.add(
            "P1",
            "plane4_cross_boundary",
            "UNPINNED_RELAXED_REMOTE",
            "eos/cns_repo_config.yaml",
            str(pin_status.get("warning") or "Relaxed posture on remote repository is not pinned out-of-band."),
            "Update posture to `public` / `private_may_publish` and pin with `cns privacy posture --set <posture>`.",
        )

    return {
        "priv06_violations": priv06_count,
        "local_home_paths": local_home_count,
        "active_exceptions_count": len(active_exceptions),
        "active_exceptions": active_exceptions,
        "exceptions_error": exceptions_error or None,
        "policy_pin_valid": bool(pin_status.get("valid", True)),
        "policy_pin_status": pin_status,
    }


def _build_plane5_hosting_checklist(collector: _FindingCollector) -> dict[str, Any]:
    items = [dict(entry) for entry in PLANE5_HOSTING_SURFACES]
    for entry in items:
        collector.add(
            "P2",
            "plane5_non_git_checklist",
            f"HOSTING_{entry['surface'].upper()}",
            f"hosting:{entry['surface']}",
            f"{entry['title']}: {entry['risk']}",
            entry["action"],
        )
    return {
        "surfaces_count": len(items),
        "surfaces": items,
    }


def _build_remediation_paths(
    root: Path,
    sensitive_paths: list[str],
    *,
    has_p0_secrets: bool,
) -> dict[str, dict[str, Any]]:
    scrub_targets = sensitive_paths[:20] if sensitive_paths else [".env", "internal/private/"]
    invert_flags = " ".join(f"--path {shlex.quote(p)}" for p in scrub_targets)
    repo_name = root.name or "repo"
    secret_warning = (
        "CRITICAL FIRST STEP: Rotate/revoke all exposed P0 credentials before rewriting or pushing."
        if has_p0_secrets
        else "If any credential was ever committed, rotate it before publishing."
    )

    path_a_cmds = [
        "# HUMAN-ONLY DRY-RUN COMMANDS — NEVER AUTO-EXECUTED BY SWARMCNS",
        "# 1. Create a fresh staging copy of sanitized HEAD with zero prior history or refs/pull/*",
        f"git clone --depth 1 file://{shlex.quote(str(root))} ../{shlex.quote(repo_name)}-public-clean",
        f"cd ../{shlex.quote(repo_name)}-public-clean",
        "git checkout --orphan public-release",
        "git add -A",
        'git commit -m "chore: initial clean public release"',
        "# 2. Point origin to a BRAND-NEW public repository and push",
        "# git remote set-url origin https://github.com/<org>/<new-public-repo>.git",
        "# git push -u origin public-release:main",
    ]
    path_b_cmds = [
        "# HUMAN-ONLY DRY-RUN COMMANDS — NEVER AUTO-EXECUTED BY SWARMCNS",
        "# Keep the existing private repo (CRM, internal history, private epics) private.",
        "# Export an allowlisted public slice into a separate public-mirror checkout:",
        f"cns --repo {shlex.quote(str(root))} site export-public --out ../{shlex.quote(repo_name)}-public-mirror",
        f"cns --repo ../{shlex.quote(repo_name)}-public-mirror audit-public --strict",
    ]
    path_c_cmds = [
        "# HUMAN-ONLY DRY-RUN COMMANDS — NEVER AUTO-EXECUTED BY SWARMCNS",
        f"# {secret_warning}",
        "# WARNING: Rewriting history invalidates every commit SHA, GPG signature, and SwarmCNS evidence hash.",
        "# WARNING: NEVER rely on force-pushing an existing shared GitHub repo — GitHub refs/pull/* and forks survive!",
        f"git clone --mirror {shlex.quote(str(root))} ../{shlex.quote(repo_name)}-rewrite.git",
        f"cd ../{shlex.quote(repo_name)}-rewrite.git",
        f"git filter-repo --dry-run --invert-paths {invert_flags}",
        f"# After inspecting the dry-run output, re-run without --dry-run and push to a BRAND-NEW remote:",
        f"# git filter-repo --invert-paths {invert_flags}",
        "# git push --mirror https://github.com/<org>/<new-public-repo>.git",
    ]

    return {
        "A": {
            "id": "A",
            "title": "Path A (Recommended Default — Clean Fresh Public Repo)",
            "human_only": True,
            "recommended": True,
            "summary": "Sanitize HEAD and create a fresh orphan commit in a brand-new public repository (100% immune to historical blobs, commit emails, and GitHub refs/pull/* caches).",
            "warnings": [secret_warning],
            "commands": path_a_cmds,
        },
        "B": {
            "id": "B",
            "title": "Path B (Keep Private Repo + Sanitized Public Mirror)",
            "human_only": True,
            "recommended": False,
            "summary": "Keep full private repo, CRM, and history private while publishing an allowlisted public mirror slice.",
            "warnings": ["Re-run `cns audit-public --strict` against the public mirror before every sync."],
            "commands": path_b_cmds,
        },
        "C": {
            "id": "C",
            "title": "Path C (git-filter-repo History Rewrite + Brand-New Remote)",
            "human_only": True,
            "recommended": False,
            "summary": "Scrub sensitive paths from full Git history on a mirror clone and push to a brand-new remote.",
            "warnings": [
                secret_warning,
                "All commit SHAs, GPG signatures, and SwarmCNS evidence hashes invalidate upon rewrite.",
                "Never rely on force-pushing an existing shared GitHub repo to erase PR/fork caches (refs/pull/* survives force-push).",
            ],
            "commands": path_c_cmds,
        },
    }


def _render_markdown_report(report: dict[str, Any]) -> str:
    counts = report["counts"]
    stats = report["history_stats"]
    lines: list[str] = [
        "# SwarmCNS 5-Plane Publication Audit Punch List",
        "",
        f"- **Generated (UTC):** `{report['generated_at_utc']}`",
        f"- **Repository:** `{report['repo_root']}`",
        f"- **Posture:** `{report['repo_posture']}` (`{report['repo_posture_source']}`)",
        f"- **Verdict:** `{report['verdict']}` (`ok={report['ok']}`)",
        f"- **Counts:** `P0={counts['P0']}` · `P1={counts['P1']}` · `P2={counts['P2']}`",
        (
            f"- **Plane 2 History Coverage:** scanned `{stats['scanned_blobs']}` / `{stats['total_unique_blobs']}` "
            f"unique blobs (`skipped_binary={stats['skipped_binary_blobs']}`, "
            f"`skipped_oversize={stats['skipped_oversize_blobs']}`, `unscanned={stats['unscanned_blobs']}`)"
        ),
        f"- **Mode:** `strict={bool(report.get('strict'))}` · `allow_truncated_history={bool(report.get('allow_truncated_history'))}`",
        "",
    ]
    if report.get("allow_truncated_history"):
        lines.append(
            "> **WARNING — `--allow-truncated-history` override in effect:** history truncation "
            "(unscanned blobs, shallow/partial clone, failed enumeration, or a capped commit log) is downgraded "
            "from a `P1` blocker to a `P2` sign-off. History coverage may be incomplete; historical secrets can be missed."
        )
        for warn in report.get("warnings") or []:
            lines.append(f"> - {warn}")
        lines.append("")
    lines.extend(
        [
            "> **Security Notice:** This report contains redacted previews only (`0o600`). SwarmCNS never executes destructive Git history rewrites automatically.",
            "",
        ]
    )

    sec_meta = (
        ("P0", "P0 — Hard Blockers (Rotate Exposed Secrets & Remove Local-Private Data Immediately)"),
        ("P1", "P1 — Must Split, Move, or Scrub Before Publishing"),
        ("P2", "P2 — Human Sign-Off Checklist (Emails, Exceptions, Binaries, Unscanned & Non-Git Surfaces)"),
    )
    for sev, title in sec_meta:
        items = report["findings"].get(sev) or []
        lines.extend([f"## {title} ({len(items)})", ""])
        if not items:
            lines.extend(["_None._", ""])
            continue
        for item in items:
            lines.append(f"- **[{item['id']}] `{item['code']}`** (`{item['plane']}`) — `{item['path']}`")
            lines.append(f"  - **Issue:** {item['summary']}")
            lines.append(f"  - **Action:** {item['remediation']}")
        lines.append("")

    lines.extend(["## Human-Executed Dry-Run Remediation Paths (HUMAN-ONLY)", ""])
    for key in ("A", "B", "C"):
        p = report["remediation_paths"][key]
        lines.extend([f"### {p['title']}", "", p["summary"], ""])
        for w in p.get("warnings") or []:
            lines.append(f"> **Warning:** {w}")
        if p.get("warnings"):
            lines.append("")
        lines.append("```sh")
        lines.extend(p["commands"])
        lines.extend(["```", ""])

    return "\n".join(lines).rstrip("\n") + "\n"


def _resolve_safe_output_path(
    root: Path,
    *,
    output_path: Path | str | None,
    is_git: bool,
    tracked_or_staged: set[str],
    allow_tracked_output: bool,
) -> Path:
    if output_path is None:
        local_dir = cns_config.resolve_repo_state_dir(root, ".cns-local", ".eos-local")
        target = local_dir / f"publish_audit_{_utc_stamp()}.md"
    else:
        raw_out = Path(output_path).expanduser()
        if raw_out.is_absolute():
            target = raw_out
        else:
            # Walk lexical relative components from root before any '..' collapse or .resolve()
            cur = root
            for part in raw_out.parts:
                if part in ("", "."):
                    continue
                cur = cur / part
                if cur.is_symlink():
                    raise cns_privacy.PrivacyPolicyError(
                        f"Refusing symlinked component in publication audit output path: {cur}",
                        decision="block_private_in_tracked_path",
                        details={"output_path": str(raw_out), "symlink": str(cur)},
                    )
            target = Path(os.path.abspath(str(root / raw_out)))

    # Check every lexical component along target BEFORE calling .resolve()
    # (allow macOS top-level OS symlinks /tmp, /var, /etc -> /private/*).
    darwin_sys_symlinks = {Path("/tmp"), Path("/var"), Path("/etc")} if sys.platform == "darwin" else set()
    if target.anchor:
        cur = Path(target.anchor)
        for part in target.parts[1:]:
            if part in ("", "."):
                continue
            cur = cur / part
            if cur in darwin_sys_symlinks:
                continue
            if cur.is_symlink():
                raise cns_privacy.PrivacyPolicyError(
                    f"Refusing symlinked component in publication audit output path: {cur}",
                    decision="block_private_in_tracked_path",
                    details={"output_path": str(target), "symlink": str(cur)},
                )
    elif target.is_symlink() or target.parent.is_symlink():
        raise cns_privacy.PrivacyPolicyError(
            f"Refusing symlinked publication audit output path: {target}",
            decision="block_private_in_tracked_path",
            details={"output_path": str(target)},
        )

    resolved_target = target.resolve()
    if resolved_target.is_relative_to(root):
        rel = resolved_target.relative_to(root).as_posix()
        cns_privacy._validate_no_symlink_components(root, Path(rel), label="publication audit output path")
        if is_git and rel in tracked_or_staged and not allow_tracked_output:
            raise cns_privacy.PrivacyPolicyError(
                f"Refusing to write 0o600 publication audit report into Git-tracked path {rel!r}. "
                "Write to `.eos-local/` or an untracked path.",
                decision="block_private_staged_or_tracked",
                details={"output_path": rel},
            )
    return resolved_target


def _write_audit_report(
    root: Path,
    markdown: str,
    *,
    output_path: Path | str | None,
    is_git: bool,
    tracked_or_staged: set[str],
    allow_tracked_output: bool,
) -> Path:
    target = _resolve_safe_output_path(
        root,
        output_path=output_path,
        is_git=is_git,
        tracked_or_staged=tracked_or_staged,
        allow_tracked_output=allow_tracked_output,
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    if os.name != "nt" and target.parent.name in (".cns-local", ".eos-local"):
        try:
            os.chmod(target.parent, 0o700)
        except OSError:
            pass
    written = atomic_write_text(target, markdown, encoding="utf-8", mode=0o600)
    if os.name != "nt":
        try:
            os.chmod(written, 0o600)
        except OSError:
            pass
    return written


def _truncation_override_warnings(
    plane2: dict[str, Any],
    plane3: dict[str, Any],
    history_stats: dict[str, Any],
) -> list[str]:
    """Loud warnings for every incomplete-coverage condition accepted via ``--allow-truncated-history``."""
    warnings: list[str] = []
    if plane2.get("truncation_overridden"):
        unscanned = int(history_stats.get("unscanned_blobs", 0) or 0)
        if unscanned > 0:
            warnings.append(
                "WARNING: --allow-truncated-history in effect; "
                f"{unscanned} historical blob(s) were not content-scanned."
            )
        if plane2.get("shallow_clone"):
            warnings.append(
                "WARNING: --allow-truncated-history in effect; shallow clone — history before the shallow "
                "boundary was not scanned."
            )
        if plane2.get("partial_clone"):
            warnings.append(
                "WARNING: --allow-truncated-history in effect; partial clone — filtered-out objects were not scanned."
            )
        if plane2.get("history_enumeration_failed"):
            warnings.append(
                "WARNING: --allow-truncated-history in effect; Git history enumeration failed for some objects."
            )
    if plane3.get("truncation_overridden"):
        if plane3.get("git_log_failed"):
            warnings.append(
                "WARNING: --allow-truncated-history in effect; `git log` failed — commit messages were not scanned."
            )
        if plane3.get("commits_truncated"):
            warnings.append(
                "WARNING: --allow-truncated-history in effect; commit-message scan stopped at max_commits."
            )
    return warnings


def run_publish_audit(
    repo_root: Path | str,
    *,
    max_blobs: int = DEFAULT_MAX_BLOBS,
    max_bytes: int = DEFAULT_MAX_BYTES,
    output_path: Path | str | None = None,
    write_report: bool = True,
    exceptions_path: Path | str | None = None,
    ledger_path: Path | str | None = None,
    allow_tracked_output: bool = False,
    strict: bool = False,
    allow_truncated_history: bool = False,
) -> dict[str, Any]:
    """Run an offline, read-only 5-plane pre-publication audit on ``repo_root``.

    With ``strict=True`` any history truncation is a ``P1`` blocker: Plane-2 blobs beyond
    ``max_blobs`` or over ``max_bytes``, failed ``git cat-file`` chunks, a failed
    ``rev-list --all --objects``, a shallow or partial clone, and Plane-3 ``COMMIT_LOG_TRUNCATED``
    or a failed ``git log``. Passing ``allow_truncated_history=True`` keeps these ``P2`` warnings,
    logs a loud warning, and banners the override in the report header instead.
    """
    root = Path(repo_root).expanduser().resolve()
    exc_path = Path(exceptions_path).expanduser().resolve() if exceptions_path is not None else None
    collector = _FindingCollector()

    is_git, tracked_files, staged_files = cns_privacy._git_tracked_and_staged_files(root)

    try:
        policy = cns_privacy.load_privacy_policy(root)
    except cns_privacy.PrivacyPolicyError as exc:
        policy = {
            "repo_posture": "private_may_publish",
            "repo_posture_source": "error",
            "allowed_public_emails": [],
            "force_private_categories": [],
            "force_private_streams": [],
            "force_private_tags": [],
            "private_departments": [],
            "private_storage_root": cns_privacy.DEFAULT_PRIVATE_STORAGE_ROOT,
        }
        collector.add(
            "P0",
            "plane1_working_tree",
            "POLICY_MALFORMED",
            str(exc.details.get("path") or "eos/cns_repo_config.yaml"),
            f"Privacy policy failed closed: {exc}",
            "Fix the malformed privacy policy before publishing.",
        )

    configured_streams = cns_privacy._load_all_configured_streams(root)

    plane1 = _scan_plane1_working_tree(
        root,
        is_git=is_git,
        tracked_files=tracked_files,
        staged_files=staged_files,
        policy=policy,
        configured_streams=configured_streams,
        max_bytes=max_bytes,
        exceptions_path=exc_path,
        collector=collector,
    )
    plane2, history_stats = _scan_plane2_git_history(
        root,
        is_git=is_git,
        tracked_files=tracked_files,
        policy=policy,
        configured_streams=configured_streams,
        max_blobs=max_blobs,
        max_bytes=max_bytes,
        collector=collector,
        strict=strict,
        allow_truncated_history=allow_truncated_history,
    )
    plane3 = _scan_plane3_git_metadata(
        root,
        is_git=is_git,
        policy=policy,
        configured_streams=configured_streams,
        collector=collector,
        strict=strict,
        allow_truncated_history=allow_truncated_history,
    )
    plane4 = _scan_plane4_cross_boundary(
        root,
        is_git=is_git,
        tracked_files=tracked_files,
        staged_files=staged_files,
        policy=policy,
        max_bytes=max_bytes,
        exceptions_path=exc_path,
        ledger_path=ledger_path,
        collector=collector,
    )
    plane5 = _build_plane5_hosting_checklist(collector)

    p0_count = len(collector.findings["P0"])
    p1_count = len(collector.findings["P1"])
    p2_count = len(collector.findings["P2"])
    ok = (p0_count == 0) and (p1_count == 0)
    if p0_count > 0:
        verdict = "FAIL_P0_HARD_BLOCKERS"
    elif p1_count > 0:
        verdict = "FAIL_P1_REMEDIATION_REQUIRED"
    elif p2_count > 0:
        verdict = "PASS_HUMAN_SIGNOFF_REQUIRED"
    else:
        verdict = "PASS"

    remediation_paths = _build_remediation_paths(
        root,
        collector.sensitive_paths,
        has_p0_secrets=p0_count > 0,
    )

    report: dict[str, Any] = {
        "ok": ok,
        "verdict": verdict,
        "generated_at_utc": _utc_now_iso(),
        "repo_root": str(root),
        "is_git_repo": is_git,
        "repo_posture": str(policy.get("repo_posture") or "private_may_publish"),
        "repo_posture_source": str(policy.get("repo_posture_source") or "inferred"),
        "counts": {
            "P0": p0_count,
            "P1": p1_count,
            "P2": p2_count,
            "total": p0_count + p1_count + p2_count,
        },
        "findings": collector.findings,
        "planes": {
            "plane1_working_tree": plane1,
            "plane2_git_history": plane2,
            "plane3_git_metadata": plane3,
            "plane4_cross_boundary": plane4,
            "plane5_non_git_checklist": plane5,
        },
        "history_stats": history_stats,
        "remediation_paths": remediation_paths,
        "report_path": None,
        "strict": bool(strict),
        "allow_truncated_history": bool(allow_truncated_history),
        "warnings": _truncation_override_warnings(plane2, plane3, history_stats),
    }

    if write_report:
        md_text = _render_markdown_report(report)
        written_path = _write_audit_report(
            root,
            md_text,
            output_path=output_path,
            is_git=is_git,
            tracked_or_staged=(tracked_files | staged_files),
            allow_tracked_output=allow_tracked_output,
        )
        report["report_path"] = str(written_path)

    return report


def format_publish_audit_report(report: dict[str, Any]) -> str:
    """Render a concise terminal summary of ``run_publish_audit()`` without raw secrets."""
    counts = report.get("counts") or {}
    stats = report.get("history_stats") or {}
    findings = report.get("findings") or {}
    lines = [
        f"SwarmCNS 5-Plane Publication Audit — {report.get('verdict', 'UNKNOWN')} (ok={report.get('ok')})",
        f"Repository: {report.get('repo_root')} | Posture: {report.get('repo_posture')} ({report.get('repo_posture_source')})",
        f"Findings:   P0={counts.get('P0', 0)} (Hard Blockers) | P1={counts.get('P1', 0)} (Must Split/Scrub) | P2={counts.get('P2', 0)} (Human Sign-Off)",
        (
            f"Git Blobs:  scanned={stats.get('scanned_blobs', 0)}/{stats.get('total_unique_blobs', 0)} "
            f"| binary_skipped={stats.get('skipped_binary_blobs', 0)} "
            f"| oversize_skipped={stats.get('skipped_oversize_blobs', 0)} "
            f"| unscanned={stats.get('unscanned_blobs', 0)}"
        ),
    ]
    if report.get("allow_truncated_history"):
        lines.append(
            "Override:   --allow-truncated-history in effect (history truncation downgraded from P1 to P2)"
        )
    for warn in report.get("warnings") or []:
        lines.append(str(warn))
    if report.get("report_path"):
        lines.append(f"Report:     {report['report_path']} (mode 0600)")

    for sev, label in (("P0", "Top P0 Blockers"), ("P1", "Top P1 Items"), ("P2", "Top P2 Sign-Offs")):
        items = findings.get(sev) or []
        if not items:
            continue
        lines.append("")
        lines.append(f"{label} ({len(items)}):")
        for item in items[:8]:
            lines.append(f"  - [{item.get('code')}] {item.get('path')}: {_safe_redact(str(item.get('summary') or ''))}")
        if len(items) > 8:
            lines.append(f"  - ... +{len(items) - 8} more (see full punch list report)")

    lines.append("")
    lines.append("Remediation Paths (HUMAN-ONLY DRY-RUN): Path A (Fresh Orphan Repo, Recommended) | Path B (Public Mirror) | Path C (git-filter-repo)")
    return "\n".join(lines)


__all__ = [
    "DEFAULT_MAX_BLOBS",
    "DEFAULT_MAX_BYTES",
    "DEFAULT_MAX_COMMITS",
    "OPAQUE_BINARY_SUFFIXES",
    "PLANE5_HOSTING_SURFACES",
    "format_publish_audit_report",
    "run_publish_audit",
]
