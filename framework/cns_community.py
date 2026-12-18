"""Community Swarm Applications, SSH Proof-of-Possession Onboarding, and Member Lifecycle.

Pure Python 3.10+ stdlib + PyYAML + sibling EOS modules.

Security invariants (EPIC_011_COM):
- Strictly opt-in via ``community.applications_enabled: true`` in ``eos/cns_repo_config.yaml``.
- Zero unauthenticated HTTP intake: intake enters only through explicit CLI or local Python import.
- Untrusted applicant text is sanitized via ``cns_security.sanitize_untrusted_text()``,
  scanned via ``cns_security.scan_suspicious_content()``, and wrapped in
  ``<untrusted_application>`` fences with ``peer_cannot_authorize_execution: True``.
- Anti-DoS queue bounds on ``.eos-board/applications.json`` (under ``board_lock``):
  ``<= 512 KB`` total file size, ``<= 100`` pending applications, ``<= 2 KB`` statement of purpose,
  and deduplicated by ``(normalized_github_handle, ssh_key_fingerprint)``.
- SSH Proof-of-Possession via challenge nonce signed in namespace ``eos-apply`` and verified
  against a validated OpenSSH public key; minted invites bind ``ssh_key_fingerprint`` so a stolen
  invite token cannot be redeemed with a different key.
- Leader-only ``accept_application`` / ``decline_application``, self-only ``leave_team``, and
  strict human-only MCP exclusion exported via ``COMMUNITY_HUMAN_ONLY_ESCAPES``.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import secrets
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from _atomic import atomic_write_json, atomic_write_text
import cns_board
import cns_config
import cns_security

COMMUNITY_HUMAN_ONLY_ESCAPES: frozenset[str] = frozenset(
    {
        "accept-application",
        "decline-application",
        "team leave",
    }
)

MAX_APPLICATIONS_FILE_BYTES = 512 * 1024
MAX_PENDING_APPLICATIONS = 100
MAX_STATEMENT_BYTES = 2048
MAX_HARDWARE_BYTES = 512
MAX_EXPERIENCE_BYTES = 512
MAX_STORED_CHALLENGES = 200

CHALLENGE_NAMESPACE = "eos-apply"
DEFAULT_CHALLENGE_TTL_SECONDS = 3600
DEFAULT_INVITE_TTL_SECONDS = 600
VALID_APPLICATION_ROLES: tuple[str, ...] = ("contributor", "member", "observer")
_GITHUB_HANDLE_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")


class CommunityError(ValueError):
    """Base error for community swarm application and membership operations."""


class CommunityPolicyError(cns_board.BoardPolicyError, CommunityError):
    """Raised when community applications are disabled or RBAC policy rejects an action."""


class CommunityQueueLimitError(CommunityError):
    """Raised when an application payload or queue exceeds anti-DoS bounds."""


class DuplicateApplicationError(CommunityError):
    """Raised when a pending application already exists for the handle and SSH key."""


class CommunityAuthError(CommunityPolicyError):
    """Raised when an application challenge or SSH proof-of-possession fails."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _utc_iso(dt: datetime | None = None) -> str:
    cur = dt if dt is not None else _utc_now()
    return cur.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_iso(raw: str | None) -> datetime | None:
    s = str(raw or "").strip()
    if not s:
        return None
    try:
        if s.endswith("Z"):
            return datetime.fromisoformat(s[:-1] + "+00:00").astimezone(timezone.utc)
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def _load_repo_cfg(root: Path) -> dict[str, Any]:
    cfg = cns_config.load_repo_config(repo_root=root)
    if cfg:
        return cfg
    try:
        fallback = cns_config.load_config()
        return fallback if isinstance(fallback, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def load_community_config(repo_root: Path | str) -> dict[str, Any]:
    """Return normalized ``community:`` settings from ``cns_repo_config.yaml`` (opt-in disabled by default)."""
    root = cns_board.resolve_primary_repo_root(repo_root)
    cfg = _load_repo_cfg(root)
    raw = cfg.get("community")
    sec = raw if isinstance(raw, dict) else {}

    apps_enabled = bool(sec.get("applications_enabled", False))
    require_pop = bool(sec.get("require_ssh_pop", True))
    default_role = str(sec.get("default_role") or "contributor").strip().lower()
    if default_role not in VALID_APPLICATION_ROLES:
        default_role = "contributor"

    raw_max_pending = sec.get("max_pending_applications", MAX_PENDING_APPLICATIONS)
    try:
        max_pending = int(raw_max_pending)
    except (TypeError, ValueError):
        max_pending = MAX_PENDING_APPLICATIONS
    max_pending = min(max(1, max_pending), MAX_PENDING_APPLICATIONS)

    raw_ttl = sec.get("invite_ttl_seconds", DEFAULT_INVITE_TTL_SECONDS)
    try:
        invite_ttl = int(raw_ttl)
    except (TypeError, ValueError):
        invite_ttl = DEFAULT_INVITE_TTL_SECONDS
    invite_ttl = min(max(60, invite_ttl), 86400)

    return {
        "applications_enabled": apps_enabled,
        "require_ssh_pop": require_pop,
        "default_role": default_role,
        "max_pending_applications": max_pending,
        "invite_ttl_seconds": invite_ttl,
        "apply_url": str(sec.get("apply_url") or "").strip(),
    }


def _require_applications_enabled(repo_root: Path) -> dict[str, Any]:
    cfg = load_community_config(repo_root)
    if not cfg["applications_enabled"]:
        raise CommunityPolicyError(
            "Community applications are disabled (set `community.applications_enabled: true` "
            "in eos/cns_repo_config.yaml to enable)."
        )
    return cfg


def applications_path(repo_root: Path | str) -> Path:
    """Return path to ``.eos-board/applications.json``."""
    root = cns_board.resolve_primary_repo_root(repo_root)
    return cns_board.board_dir(root) / "applications.json"


def _empty_applications_store() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "applications": {},
        "challenges": {},
    }


def _load_applications_unlocked(bdir: Path) -> dict[str, Any]:
    path = bdir / "applications.json"
    if not path.is_file():
        return _empty_applications_store()
    raw = path.read_text(encoding="utf-8", errors="replace")
    if not raw.strip():
        return _empty_applications_store()
    try:
        loaded = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise CommunityError(f"Invalid JSON in {path}: {exc}") from exc
    if not isinstance(loaded, dict):
        raise CommunityError(f"Applications ledger {path} must be a JSON object")
    apps = loaded.get("applications")
    challenges = loaded.get("challenges")
    return {
        "schema_version": int(loaded.get("schema_version") or 1),
        "applications": dict(apps) if isinstance(apps, dict) else {},
        "challenges": dict(challenges) if isinstance(challenges, dict) else {},
    }


def _serialize_applications_bounded(data: dict[str, Any], *, now: datetime | None = None) -> str:
    """Prune stale challenges if needed and enforce ``<= MAX_APPLICATIONS_FILE_BYTES``."""
    cur = now if now is not None else _utc_now()
    encoded = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    raw_bytes = encoded.encode("utf-8")
    if len(raw_bytes) <= MAX_APPLICATIONS_FILE_BYTES:
        return encoded

    # Prune used or expired challenges first to reclaim space without touching pending apps
    challenges = data.get("challenges")
    if isinstance(challenges, dict) and challenges:
        kept: dict[str, Any] = {}
        for cid, crec in challenges.items():
            if not isinstance(crec, dict):
                continue
            if crec.get("used"):
                continue
            exp = _parse_iso(crec.get("expires_at"))
            if exp is None or cur > exp:
                continue
            kept[cid] = crec
        data["challenges"] = kept
        encoded = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
        raw_bytes = encoded.encode("utf-8")

    if len(raw_bytes) > MAX_APPLICATIONS_FILE_BYTES:
        raise CommunityQueueLimitError(
            f".eos-board/applications.json size ({len(raw_bytes)} bytes) exceeds "
            f"{MAX_APPLICATIONS_FILE_BYTES} byte anti-DoS limit"
        )
    return encoded


def _save_applications_unlocked(bdir: Path, data: dict[str, Any], *, now: datetime | None = None) -> Path:
    encoded = _serialize_applications_bounded(data, now=now)
    return atomic_write_text(bdir / "applications.json", encoded, encoding="utf-8", mode=0o600)


def normalize_github_handle(raw_handle: str | None) -> tuple[str, str]:
    """Sanitize and validate a GitHub handle; return ``(clean_handle, lowercase_handle)``."""
    sanitized = cns_security.sanitize_untrusted_text(raw_handle).strip().lstrip("@")
    if not sanitized or not _GITHUB_HANDLE_RE.fullmatch(sanitized):
        raise CommunityError(
            f"Invalid github_handle {raw_handle!r}; must match GitHub username rules (1-39 alphanumeric/hyphen chars)"
        )
    return sanitized, sanitized.lower()


def _check_utf8_byte_limit(label: str, value: str, max_bytes: int) -> str:
    encoded = value.encode("utf-8")
    if len(encoded) > max_bytes:
        raise CommunityQueueLimitError(
            f"{label} exceeds {max_bytes} byte limit ({len(encoded)} bytes)"
        )
    return value


def _strip_code_fence(block: str) -> str:
    text = block.strip()
    m = re.match(r"^```[A-Za-z0-9_-]*\s*\n(.*?)\n```\s*$", text, re.S)
    if m:
        return m.group(1).strip()
    if text.startswith("`") and text.endswith("`") and "\n" not in text:
        return text[1:-1].strip()
    return text


def parse_github_application(raw_input: str | dict[str, Any]) -> dict[str, str]:
    """Parse a GitHub Issue/PR JSON payload or Markdown body into sanitized applicant fields.

    Intake is strictly local/explicit (no HTTP listener). All fields remain untrusted.
    """
    payload_obj: dict[str, Any] | None = None
    body_text = ""

    if isinstance(raw_input, dict):
        payload_obj = raw_input
    elif isinstance(raw_input, str):
        trimmed = raw_input.strip()
        if trimmed.startswith("{"):
            try:
                parsed = json.loads(trimmed)
                if isinstance(parsed, dict):
                    payload_obj = parsed
            except json.JSONDecodeError:
                payload_obj = None
        if payload_obj is None:
            body_text = raw_input
    else:
        raise CommunityError(f"Unsupported GitHub application input type: {type(raw_input).__name__}")

    out: dict[str, str] = {
        "github_handle": "",
        "ssh_pub_key": "",
        "hardware": "",
        "experience": "",
        "statement": "",
        "challenge_id": "",
        "challenge_text": "",
        "ssh_signature": "",
        "role_requested": "",
        "source_ref": "",
    }

    if payload_obj is not None:
        user_obj = payload_obj.get("user") if isinstance(payload_obj.get("user"), dict) else {}
        login = str(user_obj.get("login") or payload_obj.get("github_handle") or payload_obj.get("github") or "").strip()
        if login:
            out["github_handle"] = login
        for direct_key in (
            "ssh_pub_key",
            "hardware",
            "experience",
            "statement",
            "challenge_id",
            "challenge_text",
            "ssh_signature",
            "role_requested",
        ):
            val = payload_obj.get(direct_key)
            if isinstance(val, str) and val.strip():
                out[direct_key] = val.strip()
        if payload_obj.get("html_url"):
            out["source_ref"] = str(payload_obj["html_url"]).strip()
        elif payload_obj.get("number"):
            out["source_ref"] = f"issue#{payload_obj['number']}"
        body_text = str(payload_obj.get("body") or "")

    clean_body = cns_security.sanitize_untrusted_text(body_text)
    if clean_body.strip():
        heading_map = {
            "github handle": "github_handle",
            "github username": "github_handle",
            "github": "github_handle",
            "handle": "github_handle",
            "ssh public key": "ssh_pub_key",
            "ssh pubkey": "ssh_pub_key",
            "ssh key": "ssh_pub_key",
            "public key": "ssh_pub_key",
            "hardware": "hardware",
            "hardware specs": "hardware",
            "compute": "hardware",
            "experience": "experience",
            "experience level": "experience",
            "statement of purpose": "statement",
            "statement": "statement",
            "motivation": "statement",
            "challenge id": "challenge_id",
            "challenge": "challenge_text",
            "challenge nonce": "challenge_text",
            "ssh signature": "ssh_signature",
            "challenge signature": "ssh_signature",
            "signature": "ssh_signature",
            "proof of possession": "ssh_signature",
            "role": "role_requested",
            "requested role": "role_requested",
        }

        sections: dict[str, list[str]] = {}
        current_key: str | None = None
        in_fence = False
        for line in clean_body.splitlines():
            stripped = line.strip()
            if stripped.startswith("```"):
                in_fence = not in_fence
            if not in_fence:
                m_h = re.match(r"^#{1,6}\s+(.+?)\s*$", stripped)
                if m_h:
                    key_norm = re.sub(r"[:*`]", "", m_h.group(1)).strip().lower()
                    current_key = heading_map.get(key_norm)
                    if current_key and current_key not in sections:
                        sections[current_key] = []
                    continue
                m_kv = re.match(r"^(?:[-*]\s*)?(?:\*\*)?([A-Za-z][A-Za-z0-9 _/-]{1,40})(?:\*\*)?\s*:\s*(.+)$", stripped)
                if m_kv and current_key is None:
                    kv_norm = m_kv.group(1).strip().lower()
                    mapped = heading_map.get(kv_norm)
                    if mapped and not out.get(mapped):
                        out[mapped] = m_kv.group(2).strip()
                    continue
            if current_key:
                sections[current_key].append(line)

        for field_key, lines in sections.items():
            val = _strip_code_fence("\n".join(lines).strip())
            if not val or val.lower() in ("_no response_", "none", "n/a"):
                continue
            if field_key == "challenge_text" and val.startswith("CHG-"):
                out["challenge_id"] = val
            elif not out.get(field_key):
                out[field_key] = val

    return {k: cns_security.sanitize_untrusted_text(v).strip() for k, v in out.items()}


def _read_ssh_wire_string(buf: bytes, offset: int) -> tuple[bytes, int]:
    if offset + 4 > len(buf):
        raise CommunityAuthError("Truncated SSH signature wire field")
    length = int.from_bytes(buf[offset : offset + 4], "big")
    offset += 4
    if length < 0 or offset + length > len(buf):
        raise CommunityAuthError("Invalid SSH signature wire field length")
    return buf[offset : offset + length], offset + length


def _inspect_sshsig_armored(signature_armored: str, ssh_pub_key: str, *, expected_namespace: str = CHALLENGE_NAMESPACE) -> bytes:
    """Parse and validate OpenSSH ``SSHSIG`` armor header, namespace, and embedded public key blob."""
    clean_sig = str(signature_armored or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    begin_marker = "-----BEGIN SSH SIGNATURE-----"
    end_marker = "-----END SSH SIGNATURE-----"
    if begin_marker not in clean_sig or end_marker not in clean_sig:
        raise CommunityAuthError("SSH signature must be armored with BEGIN/END SSH SIGNATURE markers")
    start_idx = clean_sig.index(begin_marker) + len(begin_marker)
    end_idx = clean_sig.index(end_marker)
    if end_idx <= start_idx:
        raise CommunityAuthError("Malformed SSH signature armor block")
    b64_payload = "".join(clean_sig[start_idx:end_idx].split())
    try:
        wire = base64.b64decode(b64_payload.encode("ascii"), validate=True)
    except Exception as exc:
        raise CommunityAuthError(f"Invalid SSH signature base64 encoding: {exc}") from exc

    if len(wire) < 16 or wire[:6] != b"SSHSIG":
        raise CommunityAuthError("Invalid SSH signature magic header (expected SSHSIG)")
    version = int.from_bytes(wire[6:10], "big")
    if version != 1:
        raise CommunityAuthError(f"Unsupported SSHSIG version {version}")

    sig_pubkey, off = _read_ssh_wire_string(wire, 10)
    sig_namespace, off = _read_ssh_wire_string(wire, off)
    _reserved, off = _read_ssh_wire_string(wire, off)
    _hash_alg, off = _read_ssh_wire_string(wire, off)
    _sig_blob, _ = _read_ssh_wire_string(wire, off)

    if sig_namespace.decode("utf-8", errors="replace") != expected_namespace:
        raise CommunityAuthError(
            f"SSH signature namespace mismatch: expected {expected_namespace!r}, "
            f"got {sig_namespace.decode('utf-8', errors='replace')!r}"
        )

    clean_pub = cns_board._validate_ssh_pub_key(ssh_pub_key)
    expected_pubkey_blob = base64.b64decode(clean_pub.split(None, 2)[1].encode("ascii"), validate=True)
    if sig_pubkey != expected_pubkey_blob:
        raise CommunityAuthError("SSH signature public key does not match applicant ssh_pub_key")

    return (
        f"{begin_marker}\n"
        + "\n".join(b64_payload[i : i + 70] for i in range(0, len(b64_payload), 70))
        + f"\n{end_marker}\n"
    ).encode("ascii")


def verify_ssh_proof_of_possession(
    challenge_text: str,
    ssh_pub_key: str,
    signature_armored: str,
    *,
    principal: str,
    namespace: str = CHALLENGE_NAMESPACE,
    verifier_fn: Callable[..., bool] | None = None,
) -> dict[str, Any]:
    """Verify an SSH proof-of-possession signature over ``challenge_text`` in namespace ``eos-apply``."""
    clean_pub = cns_board._validate_ssh_pub_key(ssh_pub_key)
    if not clean_pub:
        raise CommunityAuthError("ssh_pub_key is required for SSH proof-of-possession")
    fingerprint = cns_board.compute_ssh_key_fingerprint(clean_pub)

    clean_challenge = str(challenge_text or "")
    if not clean_challenge:
        raise CommunityAuthError("challenge_text is required for SSH proof-of-possession")
    clean_sig = str(signature_armored or "").strip()
    if not clean_sig:
        raise CommunityAuthError("ssh_signature is required for SSH proof-of-possession")
    clean_principal, _ = normalize_github_handle(principal)

    if verifier_fn is not None:
        ok = bool(
            verifier_fn(
                challenge_text=clean_challenge,
                ssh_pub_key=clean_pub,
                signature=clean_sig,
                principal=clean_principal,
                namespace=namespace,
                fingerprint=fingerprint,
            )
        )
        if not ok:
            raise CommunityAuthError("SSH proof-of-possession verification failed (custom verifier)")
        return {
            "verified": True,
            "method": "custom_verifier",
            "namespace": namespace,
            "principal": clean_principal,
            "ssh_key_fingerprint": fingerprint,
        }

    normalized_sig_bytes = _inspect_sshsig_armored(clean_sig, clean_pub, expected_namespace=namespace)
    # Resolve ssh-keygen only from tamper-safe system directories (never ambient PATH), sharing
    # the trust-verification resolver so contributor proof-of-possession cannot be spoofed.
    try:
        import cns_trust  # noqa: PLC0415 - lazy: trust module is only needed for real verification
    except ImportError:  # pragma: no cover - package-relative fallback
        from . import cns_trust  # type: ignore[no-redef]
    try:
        ssh_keygen = cns_trust._resolve_trusted_ssh_keygen()
    except cns_trust.UntrustedExecutableError as exc:
        raise CommunityAuthError(
            f"No trusted ssh-keygen available; cannot cryptographically verify SSH proof-of-possession: {exc}"
        ) from exc

    with tempfile.TemporaryDirectory(prefix="cns_pop_") as tmpdir:
        tdir = Path(tmpdir)
        allowed_path = tdir / "allowed_signers"
        sig_path = tdir / "challenge.sig"
        allowed_path.write_text(f"{clean_principal} {clean_pub}\n", encoding="utf-8")
        sig_path.write_bytes(normalized_sig_bytes)

        proc = subprocess.run(
            [
                ssh_keygen,
                "-Y",
                "verify",
                "-f",
                str(allowed_path),
                "-I",
                clean_principal,
                "-n",
                namespace,
                "-s",
                str(sig_path),
            ],
            input=clean_challenge.encode("utf-8"),
            capture_output=True,
            check=False,
            timeout=5,
        )
        if proc.returncode != 0:
            err_msg = (proc.stderr or proc.stdout).decode("utf-8", errors="replace").strip()
            raise CommunityAuthError(
                f"ssh-keygen -Y verify failed for principal {clean_principal!r}: {err_msg or f'exit {proc.returncode}'}"
            )

    return {
        "verified": True,
        "method": "ssh-keygen",
        "namespace": namespace,
        "principal": clean_principal,
        "ssh_key_fingerprint": fingerprint,
    }


def issue_application_challenge(
    repo_root: Path | str,
    *,
    github_handle: str,
    ttl_seconds: int = DEFAULT_CHALLENGE_TTL_SECONDS,
) -> dict[str, Any]:
    """Issue a single-use, expiring proof-of-possession challenge nonce for ``github_handle``."""
    root = cns_board.resolve_primary_repo_root(repo_root)
    _require_applications_enabled(root)
    clean_gh, norm_gh = normalize_github_handle(github_handle)
    eff_ttl = min(max(60, int(ttl_seconds)), 86400)
    cfg = _load_repo_cfg(root)
    repo_id = re.sub(r"[^A-Za-z0-9._-]", "-", str(cfg.get("repo_id") or root.name or "eos-repo"))

    now = _utc_now()
    expires = now + timedelta(seconds=eff_ttl)
    challenge_id = f"CHG-{now.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(4)}"
    nonce = secrets.token_urlsafe(24)
    challenge_text = f"{CHALLENGE_NAMESPACE}:{repo_id}:{norm_gh}:{nonce}"

    record = {
        "challenge_id": challenge_id,
        "challenge_text": challenge_text,
        "namespace": CHALLENGE_NAMESPACE,
        "github_handle": clean_gh,
        "github_handle_norm": norm_gh,
        "issued_at": _utc_iso(now),
        "expires_at": _utc_iso(expires),
        "ttl_seconds": eff_ttl,
        "used": False,
    }

    with cns_board.board_lock(root) as bdir:
        data = _load_applications_unlocked(bdir)
        challenges = data["challenges"]
        # Prune expired/used entries if approaching MAX_STORED_CHALLENGES
        if len(challenges) >= MAX_STORED_CHALLENGES:
            pruned: dict[str, Any] = {}
            for cid, crec in challenges.items():
                if not isinstance(crec, dict):
                    continue
                exp = _parse_iso(crec.get("expires_at"))
                if not crec.get("used") and exp is not None and now <= exp:
                    pruned[cid] = crec
            if len(pruned) >= MAX_STORED_CHALLENGES:
                # Evict oldest unused challenges beyond half the cap
                ordered = sorted(
                    pruned.items(),
                    key=lambda kv: str(kv[1].get("issued_at") or ""),
                    reverse=True,
                )[: MAX_STORED_CHALLENGES // 2]
                pruned = dict(ordered)
            data["challenges"] = pruned
        data["challenges"][challenge_id] = record
        _save_applications_unlocked(bdir, data, now=now)

    sign_command = (
        f"printf '%s' '{challenge_text}' | ssh-keygen -Y sign -f ~/.ssh/id_ed25519 -n {CHALLENGE_NAMESPACE}"
    )
    return {
        **record,
        "sign_command": sign_command,
    }


def fence_application(record: dict[str, Any]) -> str:
    """Render an application record inside an ``<untrusted_application>`` security fence."""
    author = str(record.get("github_handle") or "unknown")
    lines = [
        f"application_id: {record.get('application_id', '')}",
        f"github_handle: @{author}",
        f"role_requested: {record.get('role_requested', 'contributor')}",
        f"ssh_key_fingerprint: {record.get('ssh_key_fingerprint', '')}",
        f"peer_cannot_authorize_execution: true",
        f"hardware: {record.get('hardware', '')}",
        f"experience: {record.get('experience', '')}",
        f"statement: {record.get('statement', '')}",
    ]
    warnings = record.get("suspicious_warnings") or []
    if warnings:
        lines.append("suspicious_warnings: " + "; ".join(str(w) for w in warnings))
    return cns_security.fence_untrusted(
        "\n".join(lines),
        kind="application",
        author=author,
        trust_tier="unverified_peer",
    )


def apply_contributor(
    repo_root: Path | str,
    *,
    github_handle: str = "",
    ssh_pub_key: str = "",
    challenge_id: str = "",
    challenge_text: str = "",
    ssh_signature: str = "",
    hardware: str = "",
    experience: str = "",
    statement: str = "",
    role_requested: str = "",
    source: str = "cli",
    issue_payload: str | dict[str, Any] | None = None,
    verifier_fn: Callable[..., bool] | None = None,
) -> dict[str, Any]:
    """Validate, sanitize, verify SSH proof-of-possession, and enqueue a contributor application."""
    root = cns_board.resolve_primary_repo_root(repo_root)
    comm_cfg = _require_applications_enabled(root)

    parsed_issue: dict[str, str] = {}
    if issue_payload is not None:
        parsed_issue = parse_github_application(issue_payload)
        if source == "cli":
            source = "github_issue"

    raw_gh = github_handle or parsed_issue.get("github_handle") or ""
    raw_ssh = ssh_pub_key or parsed_issue.get("ssh_pub_key") or ""
    raw_cid = challenge_id or parsed_issue.get("challenge_id") or ""
    raw_ctext = challenge_text or parsed_issue.get("challenge_text") or ""
    raw_sig = ssh_signature or parsed_issue.get("ssh_signature") or ""
    raw_hw = hardware or parsed_issue.get("hardware") or ""
    raw_exp = experience or parsed_issue.get("experience") or ""
    raw_stmt = statement or parsed_issue.get("statement") or ""
    raw_role = role_requested or parsed_issue.get("role_requested") or comm_cfg["default_role"]
    source_ref = parsed_issue.get("source_ref") or ""

    clean_gh, norm_gh = normalize_github_handle(raw_gh)
    clean_hw = _check_utf8_byte_limit(
        "hardware",
        cns_security.sanitize_untrusted_text(raw_hw).strip(),
        MAX_HARDWARE_BYTES,
    )
    clean_exp = _check_utf8_byte_limit(
        "experience",
        cns_security.sanitize_untrusted_text(raw_exp).strip(),
        MAX_EXPERIENCE_BYTES,
    )
    clean_stmt = _check_utf8_byte_limit(
        "statement",
        cns_security.sanitize_untrusted_text(raw_stmt).strip(),
        MAX_STATEMENT_BYTES,
    )
    clean_role = cns_security.sanitize_untrusted_text(raw_role).strip().lower() or comm_cfg["default_role"]
    if clean_role not in VALID_APPLICATION_ROLES:
        raise CommunityError(
            f"role_requested must be one of {', '.join(VALID_APPLICATION_ROLES)} (got {raw_role!r})"
        )

    clean_ssh = cns_board._validate_ssh_pub_key(raw_ssh)
    if not clean_ssh:
        raise CommunityError("ssh_pub_key is required for contributor applications")
    ssh_fp = cns_board.compute_ssh_key_fingerprint(clean_ssh)

    now = _utc_now()
    # Look up challenge record under board_lock, then run ssh-keygen outside the lock.
    resolved_cid = str(raw_cid or "").strip()
    resolved_ctext = str(raw_ctext or "").strip()
    with cns_board.board_lock(root) as bdir:
        rev_tokens, rev_fps = cns_board._collect_revoked_identities_unlocked(bdir)
        is_revoked = cns_board._is_identity_revoked(
            rev_tokens,
            rev_fps,
            handle=clean_gh,
            github_username=norm_gh,
            uid=norm_gh,
            ssh_key_fingerprint=ssh_fp,
        )
        if is_revoked:
            pop_gate = evaluate_community_membership_gate("revoked", "none", "apply", "unsigned")
            if pop_gate == "deny_revoked":
                raise CommunityPolicyError(
                    f"Applicant @{clean_gh} (key {ssh_fp}) is revoked and cannot apply to this team"
                )
        data = _load_applications_unlocked(bdir)
        challenges = data["challenges"]
        chal_rec: dict[str, Any] | None = None
        if resolved_cid:
            cand = challenges.get(resolved_cid)
            if isinstance(cand, dict):
                chal_rec = dict(cand)
        elif resolved_ctext:
            for cid_k, cand in challenges.items():
                if isinstance(cand, dict) and str(cand.get("challenge_text") or "") == resolved_ctext:
                    chal_rec = dict(cand)
                    resolved_cid = cid_k
                    break

        if comm_cfg["require_ssh_pop"]:
            if chal_rec is None:
                raise CommunityAuthError("Unknown or missing application challenge nonce")
            if chal_rec.get("used"):
                raise CommunityAuthError(f"Challenge {resolved_cid!r} has already been used")
            exp_dt = _parse_iso(chal_rec.get("expires_at"))
            if exp_dt is None or now > exp_dt:
                raise CommunityAuthError(f"Challenge {resolved_cid!r} has expired")
            if str(chal_rec.get("github_handle_norm") or "") != norm_gh:
                raise CommunityAuthError(
                    f"Challenge {resolved_cid!r} was issued for @{chal_rec.get('github_handle')}, not @{clean_gh}"
                )
            resolved_ctext = str(chal_rec.get("challenge_text") or "")

    if comm_cfg["require_ssh_pop"]:
        pop_result = verify_ssh_proof_of_possession(
            resolved_ctext,
            clean_ssh,
            raw_sig,
            principal=clean_gh,
            namespace=CHALLENGE_NAMESPACE,
            verifier_fn=verifier_fn,
        )
        pop_gate = evaluate_community_membership_gate(
            "revoked" if is_revoked else "unknown",
            "none",
            "apply",
            "signed" if pop_result.get("verified") else "unsigned",
        )
        if pop_gate == "deny_revoked":
            raise CommunityPolicyError(
                f"Applicant @{clean_gh} (key {ssh_fp}) is revoked and cannot apply to this team"
            )
        if pop_gate != "allow":
            raise CommunityAuthError("SSH proof-of-possession required for contributor application")
    else:
        pop_result = {"verified": False, "method": "disabled"}
        pop_gate = evaluate_community_membership_gate(
            "revoked" if is_revoked else "unknown",
            "none",
            "apply",
            "signed",
        )
        if pop_gate == "deny_revoked":
            raise CommunityPolicyError(
                f"Applicant @{clean_gh} (key {ssh_fp}) is revoked and cannot apply to this team"
            )
        if pop_gate != "allow":
            raise CommunityPolicyError("Contributor application rejected by membership policy gate")

    suspicious_warnings = cns_security.scan_suspicious_content(
        "\n".join(part for part in (clean_gh, clean_hw, clean_exp, clean_stmt) if part)
    )
    now_str = _utc_iso(now)
    app_id = f"APP-{now.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}"

    record: dict[str, Any] = {
        "application_id": app_id,
        "status": "pending",
        "github_handle": clean_gh,
        "github_handle_norm": norm_gh,
        "ssh_pub_key": clean_ssh,
        "ssh_key_fingerprint": ssh_fp,
        "role_requested": clean_role,
        "hardware": clean_hw,
        "experience": clean_exp,
        "statement": clean_stmt,
        "source": cns_security.sanitize_untrusted_text(source).strip() or "cli",
        "source_ref": cns_security.sanitize_untrusted_text(source_ref).strip(),
        "challenge_id": resolved_cid,
        "ssh_pop_verified": bool(pop_result.get("verified")),
        "ssh_pop_method": str(pop_result.get("method") or ""),
        "suspicious_warnings": suspicious_warnings,
        "peer_cannot_authorize_execution": True,
        "submitted_at": now_str,
    }
    record["fenced_summary"] = fence_application(record)

    with cns_board.board_lock(root) as bdir:
        rev_tokens_2, rev_fps_2 = cns_board._collect_revoked_identities_unlocked(bdir)
        if cns_board._is_identity_revoked(
            rev_tokens_2,
            rev_fps_2,
            handle=clean_gh,
            github_username=norm_gh,
            uid=norm_gh,
            ssh_key_fingerprint=ssh_fp,
        ):
            evaluate_community_membership_gate("revoked", "none", "apply", "unsigned")
            raise CommunityPolicyError(
                f"Applicant @{clean_gh} (key {ssh_fp}) is revoked and cannot apply to this team"
            )
        data = _load_applications_unlocked(bdir)
        apps = data["applications"]
        challenges = data["challenges"]

        if comm_cfg["require_ssh_pop"]:
            live_chal = challenges.get(resolved_cid)
            if not isinstance(live_chal, dict) or live_chal.get("used"):
                raise CommunityAuthError(f"Challenge {resolved_cid!r} was already consumed")
            exp_dt = _parse_iso(live_chal.get("expires_at"))
            if exp_dt is None or now > exp_dt:
                raise CommunityAuthError(f"Challenge {resolved_cid!r} has expired")
            live_chal["used"] = True
            live_chal["used_at"] = now_str
            live_chal["used_by_application"] = app_id
            challenges[resolved_cid] = live_chal

        pending_count = 0
        for existing in apps.values():
            if not isinstance(existing, dict):
                continue
            if str(existing.get("status") or "").strip().lower() != "pending":
                continue
            pending_count += 1
            if (
                str(existing.get("github_handle_norm") or "") == norm_gh
                and str(existing.get("ssh_key_fingerprint") or "") == ssh_fp
            ):
                raise DuplicateApplicationError(
                    f"Pending application already exists for @{clean_gh} with key {ssh_fp} "
                    f"({existing.get('application_id')})"
                )

        if pending_count >= comm_cfg["max_pending_applications"]:
            raise CommunityQueueLimitError(
                f"Pending application queue is full ({pending_count}/{comm_cfg['max_pending_applications']})"
            )

        apps[app_id] = record
        _save_applications_unlocked(bdir, data, now=now)

    return dict(record)


def list_applications(
    repo_root: Path | str,
    *,
    status: str | None = "pending",
) -> list[dict[str, Any]]:
    """List contributor applications (newest first), always ensuring ``<untrusted_application>`` fencing."""
    root = cns_board.resolve_primary_repo_root(repo_root)
    _require_applications_enabled(root)
    bdir = cns_board.board_dir(root)
    data = _load_applications_unlocked(bdir)
    filter_st = str(status or "").strip().lower()
    if filter_st in ("", "all"):
        filter_st = ""

    out: list[dict[str, Any]] = []
    for app_id, rec in (data.get("applications") or {}).items():
        if not isinstance(rec, dict):
            continue
        item = dict(rec)
        item.setdefault("application_id", app_id)
        st = str(item.get("status") or "pending").strip().lower()
        if filter_st and st != filter_st:
            continue
        item["peer_cannot_authorize_execution"] = True
        item["fenced_summary"] = fence_application(item)
        out.append(item)

    out.sort(key=lambda r: (str(r.get("submitted_at") or ""), str(r.get("application_id") or "")), reverse=True)
    return out


def accept_application(
    repo_root: Path | str,
    application_id: str,
    *,
    role: str | None = None,
    handle: str | None = None,
    ttl_seconds: int | None = None,
    by_handle: str | None = None,
) -> dict[str, Any]:
    """Leader-only acceptance: mints an SSH-fingerprint-bound 10-min invite + welcome response."""
    clean_id = str(application_id or "").strip()
    if not clean_id:
        raise CommunityError("application_id is required")

    root = cns_board.resolve_primary_repo_root(repo_root)
    comm_cfg = _require_applications_enabled(root)
    actor_handle, actor_role, _, _, _ = cns_board._require_team_leader_actor(
        root,
        by_handle,
        action="accept contributor applications",
    )

    with cns_board.board_lock(root) as bdir:
        data = _load_applications_unlocked(bdir)
        apps = data["applications"]
        if clean_id not in apps or not isinstance(apps[clean_id], dict):
            raise CommunityError(f"Unknown application_id {clean_id!r}")
        app = dict(apps[clean_id])
        st = str(app.get("status") or "pending").strip().lower()
        eff_actor_role = actor_role if actor_role in VALID_COMMUNITY_ACTOR_ROLES else "unknown"
        eff_app_state = st if st in VALID_COMMUNITY_APP_STATES else "none"
        gate = evaluate_community_membership_gate(eff_actor_role, eff_app_state, "accept", "signed")
        if gate == "deny_not_leader" or gate == "deny_revoked":
            raise CommunityPolicyError(f"Actor {actor_handle!r} (role={actor_role!r}) cannot accept applications")
        if gate != "allow" or st != "pending":
            raise CommunityError(f"Application {clean_id!r} cannot be accepted (status={st!r})")

        app_gh = str(app.get("github_handle") or "").strip()
        app_fp = str(app.get("ssh_key_fingerprint") or "").strip()
        if not app_fp and app.get("ssh_pub_key"):
            app_fp = cns_board.compute_ssh_key_fingerprint(str(app["ssh_pub_key"]))
        rev_tokens, rev_fps = cns_board._collect_revoked_identities_unlocked(bdir)
        if cns_board._is_identity_revoked(
            rev_tokens,
            rev_fps,
            handle=app_gh,
            github_username=app_gh,
            uid=app_gh,
            ssh_key_fingerprint=app_fp,
        ) or (
            handle
            and cns_board._is_identity_revoked(rev_tokens, rev_fps, handle=handle, uid=handle)
        ):
            evaluate_community_membership_gate("revoked", eff_app_state, "accept", "signed")
            raise CommunityPolicyError(
                f"Applicant @{app_gh or clean_id} (key {app_fp}) is revoked and cannot be accepted"
            )

    eff_role = str(role or app.get("role_requested") or comm_cfg["default_role"]).strip().lower()
    if eff_role not in VALID_APPLICATION_ROLES:
        raise CommunityError(f"role must be one of {', '.join(VALID_APPLICATION_ROLES)} (got {eff_role!r})")
    eff_ttl = min(max(60, int(ttl_seconds if ttl_seconds is not None else comm_cfg["invite_ttl_seconds"])), 86400)
    ssh_fp = str(app.get("ssh_key_fingerprint") or "").strip()
    if not ssh_fp:
        ssh_pub = str(app.get("ssh_pub_key") or "").strip()
        if not ssh_pub:
            raise CommunityError(f"Application {clean_id!r} has no validated SSH key fingerprint")
        ssh_fp = cns_board.compute_ssh_key_fingerprint(ssh_pub)

    # Create invite OUTSIDE applications board_lock (create_invite acquires board_lock itself)
    invite = cns_board.create_invite(
        root,
        github_username=str(app.get("github_handle") or ""),
        role=eff_role,
        handle=handle,
        ttl_seconds=eff_ttl,
        by_handle=actor_handle,
        ssh_key_fingerprint=ssh_fp,
    )

    now = _utc_now()
    now_str = _utc_iso(now)
    with cns_board.board_lock(root) as bdir:
        data = _load_applications_unlocked(bdir)
        apps = data["applications"]
        latest = dict(apps.get(clean_id) or app)
        if str(latest.get("status") or "pending").strip().lower() != "pending":
            raise CommunityError(f"Application {clean_id!r} changed state concurrently")
        latest["status"] = "accepted"
        latest["decided_by"] = actor_handle
        latest["decided_at"] = now_str
        latest["invite_id"] = invite["invite_id"]
        latest["accepted_role"] = eff_role
        latest["accepted_handle"] = invite["handle"]
        latest["ssh_key_fingerprint"] = ssh_fp
        apps[clean_id] = latest
        _save_applications_unlocked(bdir, data, now=now)

    ttl_min = max(1, round(eff_ttl / 60))
    welcome_message = (
        f"Welcome @{latest['github_handle']}! Your application ({clean_id}) has been accepted by @{actor_handle}.\n"
        f"Your single-use invite ({invite['invite_id']}) expires in {ttl_min} minute(s) and is cryptographically "
        f"bound to SSH key fingerprint {ssh_fp}.\n"
        f"Redeem with your matching SSH public key:\n"
        f"  {invite['cli_command']} --ssh-pub ~/.ssh/id_ed25519.pub\n"
        f"Official EOS source: {invite.get('official_eos_url', 'https://github.com/swarmcns/swarmcns')}"
    )

    return {
        "accepted": True,
        "application_id": clean_id,
        "github_handle": latest["github_handle"],
        "handle": invite["handle"],
        "role": eff_role,
        "ssh_key_fingerprint": ssh_fp,
        "decided_by": actor_handle,
        "decided_at": now_str,
        "invite": invite,
        "welcome_message": welcome_message,
        "application": latest,
    }


def decline_application(
    repo_root: Path | str,
    application_id: str,
    *,
    reason: str = "Application not accepted at this time",
    by_handle: str | None = None,
) -> dict[str, Any]:
    """Leader-only decline: records reason and generates a polite decline message."""
    clean_id = str(application_id or "").strip()
    if not clean_id:
        raise CommunityError("application_id is required")

    root = cns_board.resolve_primary_repo_root(repo_root)
    _require_applications_enabled(root)
    actor_handle, actor_role, _, _, _ = cns_board._require_team_leader_actor(
        root,
        by_handle,
        action="decline contributor applications",
    )

    clean_reason = cns_security.sanitize_untrusted_text(reason).strip() or "Application not accepted at this time"
    now = _utc_now()
    now_str = _utc_iso(now)

    with cns_board.board_lock(root) as bdir:
        data = _load_applications_unlocked(bdir)
        apps = data["applications"]
        if clean_id not in apps or not isinstance(apps[clean_id], dict):
            raise CommunityError(f"Unknown application_id {clean_id!r}")
        app = dict(apps[clean_id])
        st = str(app.get("status") or "pending").strip().lower()
        eff_actor_role = actor_role if actor_role in VALID_COMMUNITY_ACTOR_ROLES else "unknown"
        eff_app_state = st if st in VALID_COMMUNITY_APP_STATES else "none"
        gate = evaluate_community_membership_gate(eff_actor_role, eff_app_state, "decline", "signed")
        if gate in ("deny_not_leader", "deny_revoked"):
            raise CommunityPolicyError(f"Actor {actor_handle!r} (role={actor_role!r}) cannot decline applications")
        if gate != "allow" or st != "pending":
            raise CommunityError(f"Application {clean_id!r} cannot be declined (status={st!r})")
        app["status"] = "declined"
        app["decline_reason"] = clean_reason
        app["decided_by"] = actor_handle
        app["decided_at"] = now_str
        apps[clean_id] = app
        _save_applications_unlocked(bdir, data, now=now)

    decline_message = (
        f"Thank you for applying to contribute, @{app.get('github_handle', 'contributor')} ({clean_id}). "
        f"We are unable to onboard your application right now: {clean_reason}. "
        f"You are welcome to follow public progress and re-apply in the future."
    )
    return {
        "declined": True,
        "application_id": clean_id,
        "github_handle": app.get("github_handle", ""),
        "reason": clean_reason,
        "decided_by": actor_handle,
        "decided_at": now_str,
        "decline_message": decline_message,
        "application": app,
    }


def leave_team(
    repo_root: Path | str,
    *,
    reason: str = "Voluntary team departure",
    by_handle: str | None = None,
    epic_mod: Any | None = None,
) -> dict[str, Any]:
    """Member self-service departure: revokes ONLY caller's own local identity and releases claims/reservations."""
    root = cns_board.resolve_primary_repo_root(repo_root)
    cfg = _load_repo_cfg(root)
    team_cfg = cns_config.load_team_config(cfg)
    ident = cns_config.resolve_local_identity(root, cfg)

    local_handle = str(ident.get("handle") or "").strip()
    local_uid = str(ident.get("uid") or local_handle).strip()
    local_role = str(ident.get("role") or "unknown").strip().lower()
    if team_cfg["mode"] == "multi_user" and (not local_handle or local_role == "unknown" and not local_uid):
        raise CommunityPolicyError("No active local team identity found to leave")
    if not local_handle:
        raise CommunityPolicyError("No active local identity handle found")

    if team_cfg["mode"] == "multi_user":
        leader_tok = str(team_cfg.get("leader") or "").strip().lower()
        if local_role == "leader" or (leader_tok and leader_tok in {local_handle.lower(), local_uid.lower()}):
            raise CommunityPolicyError(
                f"Team leader {local_handle!r} cannot leave in multi_user mode without transferring leadership first"
            )
        eff_leave_role = local_role if local_role in VALID_COMMUNITY_ACTOR_ROLES else "unknown"
        leave_gate = evaluate_community_membership_gate(eff_leave_role, "none", "leave", "signed")
        if leave_gate != "allow":
            raise CommunityPolicyError(
                f"Caller {local_handle!r} (role={local_role!r}) cannot leave team ({leave_gate})"
            )

    if by_handle is not None and str(by_handle).strip():
        requested = str(by_handle).strip().lstrip("@").lower()
        if requested != local_handle.lower() and (not local_uid or requested != local_uid.lower()):
            raise CommunityPolicyError(
                f"team leave is strictly self-service: caller {local_handle!r} cannot leave on behalf of {by_handle!r}"
            )

    if epic_mod is None:
        import epic as epic_mod

    clean_reason = cns_security.sanitize_untrusted_text(reason).strip() or "Voluntary team departure"
    leave_tokens: set[str] = {local_handle.lower()}
    if local_uid:
        leave_tokens.add(local_uid.lower())
    team_mem = cns_config.find_team_member(team_cfg, handle=local_handle) or (
        cns_config.find_team_member(team_cfg, uid=local_uid) if local_uid else None
    )
    if isinstance(team_mem, dict):
        for k in ("handle", "uid"):
            v = str(team_mem.get(k) or "").strip().lower()
            if v:
                leave_tokens.add(v)
        for alias in (*(team_mem.get("aliases") or []), *(team_mem.get("previous_handles") or [])):
            s = str(alias or "").strip().lower()
            if s:
                leave_tokens.add(s)
    leave_tokens.discard("")

    def _matches_caller(raw_val: str | None) -> bool:
        val = str(raw_val or "").strip().lower()
        if not val:
            return False
        if val in leave_tokens:
            return True
        return any(
            val.startswith(f"{tok}/") or val.startswith(f"{tok}-") or val.startswith(f"{tok}@")
            for tok in leave_tokens
        )

    # 1. Release active cards claimed by caller FIRST (epic_lock -> board_lock; never nested under outer board_lock)
    released_cards: list[dict[str, Any]] = []
    for ep_obj in epic_mod._iter_repo_epics_for_board(root):
        ep_cards, _ = epic_mod.load_cards(ep_obj)
        for cid, card in sorted(ep_cards.items()):
            if card.error or not epic_mod.is_card_claimed(card):
                continue
            holder = (epic_mod.claimed_by(card) or "").strip()
            if not _matches_caller(holder):
                continue
            epic_mod.release_card(
                ep_obj,
                cid,
                status="todo",
                agent=holder,
                note=f"Released on voluntary team leave by {local_handle}: {clean_reason}",
            )
            released_cards.append(
                {
                    "epic": ep_obj.name,
                    "card_id": cid,
                    "previous_holder": holder,
                    "new_status": "todo",
                }
            )

    now = _utc_now()
    now_str = _utc_iso(now)
    removed_reservations = 0
    offline_sessions = 0
    allowed_signers_updated = False

    # 2. Clean board reservations, presence, and allowed_signers under board_lock
    with cns_board.board_lock(root) as bdir:
        reservations = cns_board._load_reservations_unlocked(bdir)
        for rk in list(reservations):
            rec = reservations[rk]
            if any(
                _matches_caller(rec.get(field))
                for field in ("user", "uid", "agent")
            ):
                reservations.pop(rk)
                removed_reservations += 1
        if removed_reservations:
            cns_board._save_reservations_unlocked(bdir, reservations)

        sessions = cns_board._load_presence_unlocked(bdir)
        pres_dirty = False
        for _sk, srec in sessions.items():
            if any(_matches_caller(srec.get(field)) for field in ("user", "uid", "agent")):
                if srec.get("status") in ("active", "paused"):
                    srec["status"] = "offline"
                    srec["card"] = None
                    srec["owns_paths"] = []
                    srec["released_at"] = now_str
                    pres_dirty = True
                    offline_sessions += 1
        if pres_dirty:
            cns_board._save_presence_unlocked(bdir, sessions)

        signers_path = cns_board._resolve_allowed_signers_path(root, team_cfg)
        if signers_path is not None and signers_path.is_file():
            kept_lines: list[str] = []
            removed_signer = False
            for line in signers_path.read_text(encoding="utf-8", errors="replace").splitlines():
                stripped = line.strip()
                if stripped and not stripped.startswith("#"):
                    parts_line = stripped.split(None, 1)
                    principals_col = parts_line[0]
                    rest_col = parts_line[1] if len(parts_line) > 1 else ""
                    principals = [p.strip() for p in principals_col.split(",") if p.strip()]
                    remaining = [p for p in principals if p.lower() not in leave_tokens]
                    if len(remaining) != len(principals):
                        removed_signer = True
                        if remaining:
                            kept_lines.append(f"{','.join(remaining)} {rest_col}".rstrip())
                        continue
                kept_lines.append(line)
            if removed_signer:
                text_out = ("\n".join(kept_lines) + "\n") if kept_lines else ""
                atomic_write_text(signers_path, text_out, encoding="utf-8")
                allowed_signers_updated = True

        # Mark departing user inactive/revoked in users.json & control.json revoked_members
        reg = cns_board._load_user_registry_unlocked(bdir)
        users_map = reg.get("users") if isinstance(reg.get("users"), dict) else {}
        reg_dirty = False
        leave_gh = str(ident.get("github_username") or "").strip()
        leave_fp = str(ident.get("ssh_key_fingerprint") or "").strip()
        for _uk, urec in users_map.items():
            if not isinstance(urec, dict):
                continue
            if any(
                str(urec.get(f) or "").strip().lower() in leave_tokens
                for f in ("uid", "handle")
            ):
                urec["status"] = "left"
                urec["revoked"] = True
                urec["left_at"] = now_str
                if not leave_gh and urec.get("github_username"):
                    leave_gh = str(urec["github_username"]).strip()
                if not leave_fp and urec.get("ssh_key_fingerprint"):
                    leave_fp = str(urec["ssh_key_fingerprint"]).strip()
                reg_dirty = True
        if reg_dirty:
            cns_board._save_user_registry_unlocked(bdir, reg)

        # Record voluntary departure in control.json without elevating authority
        ctrl = cns_board._load_control_unlocked(bdir)
        left_list = [
            entry
            for entry in (ctrl.get("left_members") or [])
            if isinstance(entry, dict) and str(entry.get("handle") or "").strip().lower() != local_handle.lower()
        ]
        left_list.append(
            {
                "uid": local_uid,
                "handle": local_handle,
                "left_at": now_str,
                "reason": clean_reason,
            }
        )
        ctrl["left_members"] = left_list
        revoked_list = [
            entry
            for entry in (ctrl.get("revoked_members") or [])
            if isinstance(entry, dict) and str(entry.get("handle") or "").strip().lower() != local_handle.lower()
        ]
        leave_rev_entry: dict[str, Any] = {
            "uid": local_uid,
            "handle": local_handle,
            "revoked_at": now_str,
            "reason": f"voluntary_leave: {clean_reason}",
        }
        if leave_gh:
            leave_rev_entry["github_username"] = leave_gh
        if leave_fp:
            leave_rev_entry["ssh_key_fingerprint"] = leave_fp
        revoked_list.append(leave_rev_entry)
        ctrl["revoked_members"] = revoked_list
        ctrl["updated_at"] = now_str
        cns_board._save_control_unlocked(bdir, ctrl)

        # Sweep any open invites for the departing member
        inv_data = cns_board._load_invites_unlocked(bdir)
        sweep_fps = {leave_fp} if leave_fp else set()
        if cns_board._sweep_revoked_invites_map(
            inv_data["invites"],
            leave_tokens | ({leave_gh.lstrip("@").lower()} if leave_gh else set()),
            sweep_fps,
            now_str=now_str,
        ):
            cns_board._save_invites_unlocked(bdir, inv_data)

    # 3. Post departure notice on board BEFORE revoking local identity (best-effort)
    try:
        cns_board.post_message(
            root,
            from_agent=local_handle,
            user=local_handle if team_cfg["mode"] == "multi_user" else None,
            to="@all",
            kind="note",
            message=(
                f"Member @{local_handle} voluntarily left the team ({clean_reason}): "
                f"released {len(released_cards)} card(s) and {removed_reservations} reservation(s)."
            ),
            tool="cli",
            priority="normal",
            update_presence=False,
        )
    except Exception:  # noqa: BLE001
        pass

    # 4. Revoke caller's own .cns-local/identity.json (or legacy .eos-local/identity.json) atomically (never deleting files)
    try:
        import cns_config as _mg_cfg  # noqa: PLC0415
    except ImportError:
        from . import cns_config as _mg_cfg  # type: ignore[no-redef]
    identity_path = _mg_cfg.resolve_repo_state_dir(root, ".cns-local", ".eos-local") / "identity.json"
    revoked_identity = {
        "uid": "",
        "handle": "",
        "status": "left",
        "previous_uid": local_uid,
        "previous_handle": local_handle,
        "left_at": now_str,
        "reason": clean_reason,
    }
    atomic_write_json(identity_path, revoked_identity, indent=2, ensure_ascii=False, mode=0o600)

    return {
        "left": True,
        "handle": local_handle,
        "uid": local_uid,
        "reason": clean_reason,
        "left_at": now_str,
        "identity_path": str(identity_path),
        "released_cards": released_cards,
        "removed_reservations": removed_reservations,
        "offline_sessions": offline_sessions,
        "allowed_signers_updated": allowed_signers_updated,
    }


VALID_COMMUNITY_ACTOR_ROLES: tuple[str, ...] = (
    "leader",
    "member",
    "contributor",
    "observer",
    "revoked",
    "unknown",
)
VALID_COMMUNITY_APP_STATES: tuple[str, ...] = (
    "none",
    "pending",
    "accepted",
    "declined",
)
VALID_COMMUNITY_ACTIONS: tuple[str, ...] = (
    "apply",
    "accept",
    "decline",
    "kick",
    "leave",
    "escalate_role",
)
VALID_COMMUNITY_SIGNED_IDENTITIES: tuple[str, ...] = ("unsigned", "signed")
VALID_COMMUNITY_DECISIONS: tuple[str, ...] = (
    "allow",
    "deny_not_leader",
    "deny_revoked",
    "deny_unsigned",
    "deny_invalid_state",
)


def evaluate_community_membership_gate(
    actor_role: str,
    app_state: str,
    action: str,
    signed_identity: str,
) -> str:
    """Pure finite decision function for Community Swarm membership & application RBAC.

    Exported directly by ``scripts/export_cns_tables_to_lean.py`` into
    ``formal/lean/CnsFormal/CommunityMembershipMatrix.lean`` so Lean 4 proves all
    RBAC, revocation, and signed-identity invariants over this exact table.
    """
    if actor_role not in VALID_COMMUNITY_ACTOR_ROLES:
        raise ValueError(f"Invalid actor_role: {actor_role!r}")
    if app_state not in VALID_COMMUNITY_APP_STATES:
        raise ValueError(f"Invalid app_state: {app_state!r}")
    if action not in VALID_COMMUNITY_ACTIONS:
        raise ValueError(f"Invalid action: {action!r}")
    if signed_identity not in VALID_COMMUNITY_SIGNED_IDENTITIES:
        raise ValueError(f"Invalid signed_identity: {signed_identity!r}")

    if actor_role == "revoked":
        return "deny_revoked"
    if signed_identity == "unsigned":
        return "deny_unsigned"

    if action == "apply":
        if actor_role == "leader" or app_state != "none":
            return "deny_invalid_state"
        return "allow"

    if action in ("accept", "decline"):
        if actor_role != "leader":
            return "deny_not_leader"
        if app_state != "pending":
            return "deny_invalid_state"
        return "allow"

    if action in ("kick", "escalate_role"):
        if actor_role != "leader":
            return "deny_not_leader"
        return "allow"

    if action == "leave":
        if actor_role in ("leader", "unknown"):
            return "deny_invalid_state"
        return "allow"

    return "deny_invalid_state"


__all__ = [
    "CHALLENGE_NAMESPACE",
    "COMMUNITY_HUMAN_ONLY_ESCAPES",
    "CommunityAuthError",
    "CommunityError",
    "CommunityPolicyError",
    "CommunityQueueLimitError",
    "DEFAULT_CHALLENGE_TTL_SECONDS",
    "DEFAULT_INVITE_TTL_SECONDS",
    "DuplicateApplicationError",
    "MAX_APPLICATIONS_FILE_BYTES",
    "MAX_EXPERIENCE_BYTES",
    "MAX_HARDWARE_BYTES",
    "MAX_PENDING_APPLICATIONS",
    "MAX_STATEMENT_BYTES",
    "VALID_APPLICATION_ROLES",
    "VALID_COMMUNITY_ACTIONS",
    "VALID_COMMUNITY_ACTOR_ROLES",
    "VALID_COMMUNITY_APP_STATES",
    "VALID_COMMUNITY_DECISIONS",
    "VALID_COMMUNITY_SIGNED_IDENTITIES",
    "accept_application",
    "applications_path",
    "apply_contributor",
    "decline_application",
    "evaluate_community_membership_gate",
    "fence_application",
    "issue_application_challenge",
    "leave_team",
    "list_applications",
    "load_community_config",
    "normalize_github_handle",
    "parse_github_application",
    "verify_ssh_proof_of_possession",
]
