# Security Policy

## Reporting a Vulnerability

**Please do not report security vulnerabilities through public GitHub Issues, Discussions, or Pull Requests.**

If you discover a security issue in EOS (for example, a path-traversal bypass, prompt-injection fence escape, Dashboard CSRF/DNS-rebinding bypass, local consent-gate bypass, or signature verification flaw), please report it privately:

1. **GitHub Security Advisories (Preferred):** Open a private vulnerability report at [github.com/novaspivack/eos/security/advisories/new](https://github.com/novaspivack/eos/security/advisories/new).
2. **What to include:**
   - Affected EOS version (`python framework/epic.py --version`) or commit SHA.
   - Exact reproduction steps, minimal proof-of-concept inputs, and affected module(s).
   - Impact assessment and any suggested mitigation.

We aim to acknowledge private reports within **72 hours**, provide an initial triage assessment within **7 days**, and coordinate a fix and advisory disclosure timeline with you once a patch is verified.

---

## Supported Versions

| Version | Supported | Notes |
| :--- | :--- | :--- |
| `0.7.x` | Yes | Current active release line |
| `0.6.x` | Yes | Security fixes backported while `0.6.x` is active |
| `< 0.6.0` | No | Please upgrade to the latest release |

---

## EOS Security Model Summary

EOS is a **local-first, Git-native coordination and evidence framework** — not a hosted multi-tenant service. Its core security controls enforce defense-in-depth across local human control planes, multi-IDE **Metaswarm** collaboration, and untrusted repository inputs:

1. **Loopback-Only Dashboard (`framework/eos_site.py`):**
   - `epic.py site serve` binds strictly to loopback addresses (`127.0.0.1`, `localhost`, `::1`) and refuses non-loopback bind hosts.
   - The server is **read-only by default** (`405` on mutating HTTP verbs). Passing `--writable` opts into the local Human Control Plane, which requires a per-boot `X-EOS-CSRF` header and loopback `Origin` verification on every mutation, and refuses direct edits to agent-claimed cards (`HTTP 409 card_claimed_by_agent`).
2. **Zero-CDN Content Security Policy & DNS Rebinding Defense:**
   - The Dashboard ships zero external CDN assets and serves a strict `Content-Security-Policy` (`default-src 'self' 'unsafe-inline' data: blob:; connect-src 'self'; frame-ancestors 'none'`).
   - Every HTTP request validates the `Host` header against `LOOPBACK_HOSTS` (`is_allowed_loopback_host`) to block DNS rebinding attacks.
   - Browser-rendered URLs sanitize peer-authored `file:` schemes (`safeUrl()`) and gate local editor jump links on `trust_tier === "local_self"` with repository-root containment.
3. **Allowlisted Transports & Plugins (`framework/eos_board.py`, `framework/epic.py`):**
   - Dynamic `importlib` loading is restricted to built-in transports (`local`, `git_ref`) and built-in plugins unless an external `module:Class` is explicitly allowlisted in gitignored local security policy (`.eos-local/policy.json` or `~/.eos/local_policy.json`, mode `0600`).
   - Git-tracked `eos/eos_repo_config.yaml` alone can never trigger arbitrary Python module imports.
4. **Local Execution Sovereignty — Canonical SHA-256 Consent Gate (`framework/eos_security.py`):**
   - No remote peer, board message, or Git push can authorize card execution on another contributor's machine without explicit local consent.
   - In `team.mode: multi_user`, `claim_card()` verifies that `(card_uid, canonical_sha256)` — hashed over execution-relevant fields (`id`, `title`, `stage`, `owns_paths`, `spec`, `decisions`, `depends_on`, `resources`, and body excluding `## History`) — is approved in gitignored `.eos-local/approvals.json` (mode `0600`, via `epic.py trust approve <ID> --epic ...` or one-time `--accept-remote-card`), refusing unapproved or modified peer cards with `ConsentRequiredError`.
5. **Signed Sibling Board Refs & Causal Control Lattice (`framework/eos_board.py`):**
   - In multi-user mode (`refs/eos/users/<handle>` and `refs/eos/control`), each contributor writes exclusively to their own sibling orphan ref (preventing Git directory/file ref collisions) and the Leader publishes global pause/moderation control state to `refs/eos/control`.
   - When Git SSH signing is active or `require_signed_board: true`, commits are signed via `git commit-tree -S` and verified on ingest via `git -c gpg.ssh.allowedSignersFile=... verify-commit --raw` against `eos/allowed_signers`, asserting signer principal matches the claimed handle/leader and quarantining mismatches.
   - Concurrent control merges follow a fail-safe causal lattice where **Pause beats Resume**, and corrupt `control.json` files fail closed (`paused: True`) with quarantine.
6. **Prompt-Injection Sanitization & Trust-Tier Fencing (`framework/eos_security.py`):**
   - Untrusted peer content is stripped of ANSI/VT100/C1 escapes, non-whitespace control characters, Unicode bidirectional overrides, and invisible Unicode tag characters (`U+E0000..U+E007F`), with closing fence tags (`</untrusted_`, `</eos_snapshot_data`) neutralized.
   - Trust tiers (`local_self`, `verified_peer`, `unverified_peer`) are computed locally on read (never trusted from remote payloads), and non-`local_self` peer messages/cards/inbox entries are wrapped in `<untrusted_*>` XML fences and scanned against `security.protected_paths` and high-risk shell patterns.
7. **Path Containment & Crash-Safe Atomic Persistence (`framework/_atomic.py`, `framework/epic.py`):**
   - Resolved doc, watchlist, worktree, and seed paths enforce `resolved.is_relative_to(repo_root.resolve())` containment.
   - Authoritative writes use same-directory tempfiles + `fsync` + `os.replace` with pre-replace `chmod` and advisory POSIX `flock` locking.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for additional operational boundaries and threat-model assumptions.
