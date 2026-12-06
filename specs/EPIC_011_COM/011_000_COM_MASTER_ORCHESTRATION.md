# 011_000_COM — Community Swarm Applications, Proof-of-Possession Onboarding & Public Progress Export API

**Epic:** `specs/EPIC_011_COM`  
**Depends On:** `specs/EPIC_008_BPL` (`S1-01` Security & Module Foundation)  
**Target Release:** EOS `v1.0.0`

---

## 1. Goal & Zero-Server Architecture

Enable public/community Metaswarms (such as open-source engineering campaigns or large Lean 4 theorem-proving efforts) to:
1. Publish a **safe, zero-PII public progress JSON feed + embeddable widget bundle** (`epic.py site export-public --out ./public-site/ [--with-embed]`) emitting `public-status.json`, a zero-CDN Shadow-DOM Web Component (`eos-widget.js`, `<eos-progress-map>`), and a standalone iframe-ready `embed.html` (supporting `?mode=subway|grid|gantt&color=status|actor&theme=auto&apply=<https-url>` and an **"Apply to Join Swarm"** CTA button) so any static website (GitHub Pages, Cloudflare Pages, Next.js, WordPress, etc.) can embed a live status map + Apply button in one `<iframe ...>` or `<script>` snippet — without ever exposing EOS's local Dashboard to the public internet.
2. Opt into a structured **Contributor Application & Lifecycle workflow** (`community.applications_enabled: true` in `eos_repo_config.yaml`): applicants submit GitHub handle, SSH public key (with proof-of-possession challenge), hardware specs, experience level, and statement of purpose via GitHub Issues/PRs or offline JSON import; the Team Leader reviews applications in CLI or Dashboard, clicks **Accept** (minting an SSH-fingerprint-bound 10-min invite + welcome response) or **Decline** (recording reason + generating a polite decline message); members can voluntarily **Leave** (`team leave`) or be revoked (`team kick`).

---

## 2. Security & Zero-Trust Invariants (From Crucible `C01`)

1. **Zero unauthenticated HTTP intake on `127.0.0.1`:** Applications enter strictly via explicit GitHub Issue/PR parser or CLI/local-Leader import (`epic.py team apply`), never an open web endpoint.
2. **Untrusted input sanitization & fencing:** Every applicant field passes `eos_security.sanitize_untrusted_text()`, `scan_suspicious_content()`, and `<untrusted_application>` fencing with `peer_cannot_authorize_execution: true`.
3. **Anti-DoS queue bounds:** `.eos-board/applications.json` capped at `<= 512 KB`, max `100` pending applications, `<= 2 KB` per statement of purpose, deduplicated by normalized `github_handle` + SSH key fingerprint.
4. **SSH Proof-of-Possession & Key Binding:** Applicant signs a leader-issued challenge nonce (`ssh-keygen -Y sign -n eos-apply`) verified against their allowlisted Ed25519/ECDSA pubkey; minted invites bind `ssh_key_fingerprint` so a stolen invite token cannot be redeemed with a different key.
5. **Strict RBAC & MCP Exclusion:** `accept-application`, `decline-application`, `team kick`, and `team leave` remain strictly human-only (`_HUMAN_ONLY_ESCAPE_NAMES` in `eos_mcp.py`, never callable over MCP). `accept`/`decline` require Leader local identity; `team leave` revokes only the caller's own local identity and cleanly releases active claims/reservations.
6. **Allowlist-Only Public Progress Export & Safe Embeddable Widget (`site export-public [--with-embed]`):** Never dumps `collect_repo_snapshot()` directly. Serializes strictly through a positive allowlist (project title, epic IDs/titles/stage counts, public card IDs/titles/statuses, `progress_map` nodes/edges, aggregate velocity, Lean `sorry` burn-down, experiment leaderboard — zero `repo_root`, zero emails/PII, zero `board` messages, zero `owner_inbox`, zero `ops`/private streams) and passes `check_public_secret_hygiene()` failing closed on any secret/PII/home-path hit. `eos-widget.js` and `embed.html` use Shadow DOM + safe DOM/SVG node construction (zero `innerHTML`, zero external CDNs, zero calls to `127.0.0.1`) and strictly validate `apply-url` / `?apply=` to `https://` URLs only (rejecting `javascript:`/`data:`).

---

## 3. Deliverables

- `S1-01`: `framework/eos_community.py` + CLI (`epic.py team apply | applications | accept-application | decline-application | leave`).
- `S1-02`: Allowlist-only `epic.py site export-public --out <path> [--with-embed]` with fail-closed secret/PII hygiene gate + zero-CDN Shadow-DOM `eos-widget.js` (`<eos-progress-map>`) + standalone iframe-ready `embed.html` with "Apply to Join Swarm" button.
- `S2-01`: End-to-end security, DoS, RBAC, SSH-binding, zero-PII export, and safe-embed XSS/`https://`-only URL validation test suite (`tests/test_community_swarms.py`).
- `S2-02`: `docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md` (with copy-ready `<iframe>`, `<eos-progress-map>` Web Component, GitHub Pages auto-refresh Actions workflow, and GitHub Issue application intake template).
