# 002_000_SEC — Metaswarm Security Hardening, Multi-User Trust & Device Capacity Guardrails

> **Scope & Authority:** Governing design specification for `EPIC_002_SEC` (synthesized from the 3-specialist Crucible `C01`/`C02`/`C03`). Live execution status lives exclusively in `_eos/STATE.md`, `_eos/generated/DAG.md`, and `_eos/work/S*.md`.
> **Non-Negotiable Solo-Mode Invariant:** When no `team:` block is configured in `eos/eos_repo_config.yaml` (default solo 1-user/1-device mode), all multi-user consent prompts, signature checks, and moderation queues stay **100% invisible and zero-friction**.

---

## 1. Wave 1 — Immediate P0 Security & Lock-Safety Hardening (`S1-01`, `S1-02`)

### `S1-01` — Allowlist Imports, Path Containment, CSP/Host Checks & Peer Link Safety
1. **Allowlist dynamic `importlib` execution:**
   - `framework/eos_board.py` (`load_transport`): permit only built-ins (`local`, `git_ref`) unless the exact `module:Class` is explicitly allowlisted in gitignored local policy (`.eos-local/policy.json` or `~/.eos/local_policy.json`, `0600`).
   - `framework/epic.py` (`_run_validate_plugins`, `_render_plugins`): permit only built-in/allowlisted plugins from local policy, never arbitrary modules declared solely in Git-tracked `eos_repo_config.yaml`.
2. **Strict `is_relative_to(repo_root)` path-containment checks:**
   - Enforce resolved path containment (`resolved.is_relative_to(repo_root.resolve())`, rejecting `..`, absolute escapes, and symlink escapes) in:
     - `framework/epic.py` (`resolve_doc`, `card_worktree_path`)
     - `framework/eos_control.py` (`add_watchlist_row`)
     - `framework/eos_board.py` (`seed_file`)
3. **Dashboard loopback hardening & `_atomic.py` mode safety:**
   - `framework/eos_site.py`: emit a strict zero-CDN `Content-Security-Policy` header (`default-src 'self' 'unsafe-inline' data: blob:; connect-src 'self'; frame-ancestors 'none'`) and validate the `Host` header against `LOOPBACK_HOSTS` (DNS rebinding defense).
   - `framework/site_assets/app.js`: strip `file:` scheme in `safeUrl()` for peer-authored cards and board messages, and gate `cursor://file` links on `trust_tier === "local_self"` + repo-root containment.
   - `framework/_atomic.py`: add optional `mode: int | None = None` (`os.chmod(temp_path, mode)` **before** `os.replace()`) and remove thread-unsafe runtime `os.umask(0)` toggling (capture default umask once at import).

### `S1-02` — Fix `unreserve` Pause Bug, Zero-Nested-Lock Outbox, Anti-DoS Bounds & Core Perf Hygiene
1. **Fix copy-paste pause block:** Remove `ensure_not_paused(...)` from `eos_board.unreserve()` so agents can cleanly release reservations during an emergency pause.
2. **Zero-nested-lock deadlock invariant & fail-closed corruption recovery:**
   - Refactor `epic.py` (`claim_card`, `release_card`) to release `with epic_lock(target_epic):` **before** invoking `eos_board.record_presence()` (`board_lock`). For linearizability (`PausedBlocksNewClaims`, `NoOverlappingActivePaths`), re-verify under `board_lock` inside `record_presence` and roll back the claim (under `epic_lock`) if a concurrent pause or path reservation won the race.
   - **Fail-closed on corrupt `control.json`:** On `JSONDecodeError` of a non-empty `control.json`, quarantine to `control.json.corrupt.<ts>` and return `paused: True, corrupted: True` (never fail-open to `paused: False`). Quarantine corrupt `reservations.json` / `messages.jsonl` before rewriting.
3. **Ingest-time anti-DoS bounds & lock-free network sync in `framework/eos_board.py`:**
   - Run `git fetch` / `git push` **outside `board_lock`** with `timeout=30` and `GIT_TERMINAL_PROMPT=0` (acquire `board_lock` only for the `<5ms` local merge + write, retrying on non-FF; pass fallback `GIT_AUTHOR_NAME`/`EMAIL` to `commit-tree`).
   - Reject any single synced JSON/JSONL blob `> 2 MiB`; cap messages at `2048` bytes and `100` active messages per peer handle; clamp reservation `expires_at` to `now + 7200s`, cap `20` reservations per user, and reject non-leader wildcard-all reservations (`.`, `*`, `**`).
   - Clock-skew defense: clamp remote timestamps to `<= now + 300s` and ignore `created_at` older than `now - 7d` during reservation tie-breaks.
4. **Core Python & Git Performance Hygiene (`D02` Perf-1):**
   - Add `eos_config.yaml_safe_load()` using `getattr(yaml, "CSafeLoader", yaml.SafeLoader)` (**~8.9× faster**) across `epic.py`, `streams.py`, `eos_board.py`, and `eos_config.py`.
   - Zero-subprocess fast path for primary checkouts in `resolve_primary_repo_root()` and `resolve_shared_epic_for_claim()` (check `(p / ".git").is_dir()` before spawning `git rev-parse`, plus `@lru_cache`), cache `_current_user(root)`, scope `_scan_active_card_path_owners()` to epic/specs roots with a raw-text pre-filter (`"owns_paths:"` + `in_progress`/`agent:`), fold presence update into `post_message()`'s single `board_lock`, and make `search_messages()` stream archives lazily stopping as soon as `limit` is reached.

---

## 2. Wave 2 — Prompt-Injection Fencing, Local Sovereignty & Device Capacity (`S2-01`, `S2-02`, `S2-03`)

### `S2-01` — Deterministic Sanitization & `<untrusted_*>` Fencing
- Strip ANSI/VT100 escapes, C0/C1 control chars (except `\n`/`\t`), Unicode bidi overrides (`U+202A..U+202E`, `U+2066..U+2069`), and invisible Unicode tag chars (`U+E0000..U+E007F`). Neutralize closing tag breakout (`</untrusted_` → `<\/untrusted_`).
- Compute `trust_tier` **locally** on read/ingest (never trust remote JSON): `local_self` (all solo mode content) | `verified_peer` | `unverified_peer`.
- Wrap non-`local_self` peer messages/cards/inbox entries in `<untrusted_peer_content ...>` / `<untrusted_card_content ...>` fences across `format_peer_banner`, `board read/search`, `build_brief`, and `eos_control.py` (`_SYSTEM_PROMPT` anti-injection clause + `<eos_snapshot_data>` wrapper + sanitize/fence prior chat `history` turns before LLM dispatch).
- Add configurable `security.protected_paths` (defaults: `eos/**`, `.github/**`, `AGENTS.md`, `CLAUDE.md`, `.cursor/rules/**`) emitting loud advisory warnings when peer cards or messages reference protected paths or high-risk shell patterns (`curl|sh`, `~/.ssh`, `.env`, `base64 -d`).

### `S2-02` — Local Execution Sovereignty (Canonical SHA-256 Card Consent Gate)
- **Invariant:** No remote user, board message, or Git push can trigger execution on another user's machine without explicit local consent.
- Store local consents in gitignored `.eos-local/approvals.json` (`0600` pre-replace) and record immutable `created_by` in card front matter (works cleanly even in `--depth 1` shallow clones!).
- **Canonical execution payload hash (CRITICAL — prevents Kanban priority drags from invalidating approvals):** Hash canonical execution fields (`id`, `title`, `stage`, `owns_paths`, `spec`, `decisions`, `depends_on`, `resources`, and body excluding `## History`) — **excluding** `priority`, `hold`, `hold_reason`, `updated`, and `## History`. Check `.eos-local/approvals.json` FIRST (0 `git log` calls when approved; resolve author outside `epic_lock` only on cache miss).
- In `team.mode: multi_user`: before `claim_card()` claims a peer-authored card, verify `(card_uid, canonical_sha256)` exists in `.eos-local/approvals.json`. If missing or execution content changed, hard-refuse with `ConsentRequiredError` instructing the user to inspect and run `epic.py trust approve <ID> --epic ...` (or `--accept-remote-card` once).
- In `multi_user` mode, local human directives write to gitignored `.eos-local/owner_inbox.md` (merged cleanly via a single `load_effective_owner_inbox(epic)` helper); shared Git-tracked `_eos/OWNER_INBOX.md` entries from peers render as proposals unless from `team.leader` and locally opted in.
- Remote `pause` blocks local claims only when signed/issued by `team.leader` and local policy has not set `ignore_remote_pause: true`.

### `S2-03` — Pure-Stdlib Device Capacity Profile & Pre-Claim Guard
- Create `framework/eos_device.py` (stdlib only, no `psutil`): detects `cpu_cores`, `ram_gb` (macOS `sysctl -n hw.memsize` / Linux `os.sysconf`), `disk_free_gb` (`shutil.disk_usage`), best-effort `gpu`, and optional `docker_available` (1s timeout — run ONLY on explicit `epic.py device detect` or 24h TTL cache, NEVER on HTTP request threads or inside `epic_lock`!) into `~/.eos/device_profile.json` + optional per-repo override `.eos-local/device_profile.json` (gitignored, never committed). Add CLI `epic.py device detect | show`.
- Add optional `resources:` YAML mapping to card schema (`tier: light|standard|heavy|gpu`, `min_ram_gb`, `min_disk_gb`, `min_cpu_cores`, `gpu_required`, `min_vram_gb`, `docker_required`, `estimated_minutes`).
- `epic.py ready` flags cards exceeding local capacity (and supports `--fit-local`); `epic.py claim` fast-path skips loading `device_profile.json` when a card has no `resources:` block, and hard-refuses with `CapacityExceededError` unless `--override-capacity` is passed. Solo default `max_tier: unrestricted` unless user sets caps.

---

## 3. Wave 3 — Multi-User Identity, Governance & Per-User Signed Board Refs (`S3-01`, `S3-02`)

### `S3-01` — Team Schema, Unique Handles & Messaging Policies
- Add optional `team:` block in `eos/eos_repo_config.yaml` (`mode: solo|multi_user`, `leader`, `messaging_policy: all_authorized|moderated|leader_only`, `require_signed_board`, `allowed_signers_file`, `members: [{uid, handle, aliases, role, git_emails}]`).
- Enforce handle uniqueness (`^[a-z][a-z0-9_-]{1,31}$`, blocking reserved tokens `owner`, `all`, `everyone`, `leader`, `humans`, `system`, `admin`) across `team.members` and `.eos-board/users.json` (collision-checked rename preserves `aliases`/`previous_handles`; key `cursors.json`, `approvals.json`, and `allowed_signers` principals by immutable `uid` so handle renames never break verification or reset read cursors!).
- Upgrade `_session_key` to `{user_handle}/{agent}@{host}:{sid[:12]}`.
- Enforce `messaging_policy` at **both** write-time and ingest-time: in `moderated` mode, non-leader broadcasts enter `.eos-board/moderation.json` (`pending_moderation`) until approved via `epic.py board approve <ID>` / Dashboard.

### `S3-02` — Sibling Per-User Orphan Refs, Causal Control Lattice & Git SSH Signing
- **Sibling ref namespaces (CRITICAL — avoids Git D/F ref collision when upgrading from legacy `refs/eos/board`!):** In `multi_user` mode (or `board.layout: per_user_refs`), each user writes exclusively to **`refs/eos/users/<handle>`** and the Leader writes global pause/moderation receipts to **`refs/eos/control`** (never nested under `refs/eos/board/*`, preserving legacy single-ref `refs/eos/board` cleanly for solo mode).
- Replace timestamp-only `_merge_control()` with a causal lattice `(pause_epoch, supersedes_control_id, authority_rank)` where concurrent **Pause beats Resume** (fail-safe!).
- When Git signing is configured or `require_signed_board: true`, commit board refs via `git commit-tree -S` and verify on ingest via `git -c gpg.ssh.allowedSignersFile=eos/allowed_signers verify-commit --raw <oid>`, asserting verified signer principal matches member `uid`/`<handle>` (or `team.leader` for `control`) and every record's `from_user == <handle>`. Quarantine mismatches cleanly.
- **Sync performance (`D02` M1):** Cache verified `(ref, oid, allowed_signers_sha256)` in `.eos-board/verified_refs.json` so unchanged peer refs skip both `verify-commit` and blob reads; batch changed ref reads via `git for-each-ref` + `git cat-file --batch` outside `board_lock`.

---

## 4. Acceptance Gates
- All existing 238+ tests + new security, fencing, sovereignty, capacity, governance, and signed two-clone sync tests pass (`python3 -m pytest -q`).
- Solo repos with no `team:` block experience zero behavior change or friction.
- `epic.py validate --strict` and `epic.py stale --strict` pass cleanly.
