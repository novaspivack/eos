# Cross-Seam Security, Privacy, Control, Concurrency & Recovery Roto-Rooter Audit (Final Pass-1 Build)

- **Epic / Card:** `EPIC_031_HRD` / `S3-01`
- **Audited Baseline:** `HEAD` `dd6946a` (Final Pass-1 codebase including `S2-01`..`S2-07`)
- **Mode:** Cold, read-only, strictly defensive cross-seam audit (zero code edits, zero git/state mutations)
- **Methodology:** `/Users/nova/.gemini/config/skills/cross-seam-bug-hunting/SKILL.md` (all 11 seam archetypes across Security/Privacy/Trust, Control/Concurrency/Failure-Recovery, and `S2-02`/`S2-03`/`S2-06`/`S2-07` residual surface parity)

---

## 1. Executive Severity & Routing Summary

| Severity | Total | `S3-02` (Security, Privacy & Trust) | `S3-03` (Control, Concurrency & Recovery) |
| :--- | ---: | ---: | ---: |
| **P0** (Blocking crash / auth-gate failure / privacy leak / concurrency corruption) | **3** | 2 | 1 |
| **P1** (Fail-open boundary / privilege escalation / secret leak / lock-order / saga gap) | **16** | 10 | 6 |
| **P2** (Audit gap / defensive boundary / ordering / diagnostic fail-soft) | **5** | 3 | 2 |
| **Total** | **24** | **15** | **9** |

### Required `owns_paths` Expansions Before Dispatching `S3-02` / `S3-03`

Several defects lie in modules added or modified during Pass 1 (`S2-01`..`S2-07`) that are not currently listed in `specs/EPIC_031_HRD/_eos/work/S3-02.md` or `S3-03.md`:

- **Add to `S3-02` (or split dedicated cards):**
  - `examples/ci/eos-intake-email.yml` (`SEC-01`)
  - `examples/integrations/cloudflare-turnstile-contact-form/worker.js` (`SEC-13`)
  - `framework/eos_mcp.py` (`SEC-02`, `RES-01`)
  - `framework/eos_mcp_http.py` (`SEC-12`)
  - `framework/eos_acp.py` (`SEC-03`)
  - `framework/eos_control.py` (`SEC-04`)
  - `framework/eos_guard.py` (`SEC-05`)
  - `framework/eos_service.py` (`SEC-06`)
  - `framework/eos_webhooks.py` (`SEC-07`)
- **Add to `S3-03` (or split dedicated cards):**
  - `framework/eos_email_cos.py` (`CTL-02`, `CTL-03`)
  - `framework/eos_control_loops.py` (`CTL-04`)
  - `framework/eos_methodologies.py` (`CTL-05`)
  - `framework/eos_human_wait.py` (`CTL-07`)

---

## 2. Seam Coverage Matrix

| Audited Seam | Status | Findings / Notes |
| :--- | :--- | :--- |
| `exclude_private` / `visibility: private` across CLI, Dashboard (`eos_site.py`), MCP (`eos_mcp.py`), ACP (`eos_acp.py`), `streams.py` | **Issues Found** | `SEC-02`, `SEC-03`, `SEC-08`, `SEC-09`, `SEC-14` |
| Static/Public Exporters (`export_public_progress`, `eos_replay.py`, `eos_bakeoff.py` MD/SVG, `eos_proof.py`, `eos_rewind.py` Negative Memory) | **Mostly Clean (1 Gap)** | `SEC-11` (`eos_proof.py` `cross_model["summary"]`); SVG/MD/Replay/Negative-Memory hygiene gates verified active |
| All 8 Optional Modules (`autopilot`, `experiments`, `github_bridge`, `lean`, `ops`, `releases`, `theory`, `trackers`) | **Clean** | `exclude_private` / `visibility: private` filters verified present across module snapshots and graph/bridge loaders |
| Symlink / TOCTOU / Path-Traversal (`O_NOFOLLOW`) across `eos_guard`, `eos_service`, `eos_methodologies`, `eos_card_lifecycle`, `eos_email_cos`, `eos_intake`, `eos_webhooks` | **Issues Found** | `SEC-01`, `SEC-05`, `SEC-06`, `SEC-07`, `SEC-13`, `CTL-05` |
| Secret/PII Redaction (`eos_control.py` `HTTPError`, `eos_mcp_http.py`, `eos_proof.py`, `eos_rewind.py`) | **Issues Found** | `SEC-04`, `SEC-11`, `SEC-12` |
| Frontend XSS / CSRF / Host / Origin (`eos_site.py`, `framework/site_assets/app.js`) | **Minor Gaps** | `SEC-08` (`_check_csrf` bare `return`); `app.js` `esc()`, `safeUrl()`, `renderMarkdown()`, and `stripDangerousHtmlFromString()` verified clean |
| Constitution `Layer 0.5` / `eos_trust.py` / `holdout.paths` / `HUMAN_ONLY_CAPABILITIES` | **1 Gap** | `SEC-10` (missing Pass-1 modules in `CORE_REQUIRED_EOS_FILES`) |
| Lock Ordering & Nested Locks (`epic_lock`, `board_lock`, `eos_mandates`, `eos_autopilot_kernel`, `eos_worktree`, `eos_triggers`, `eos_reflex`, `eos_email_cos`, `eos_sentinel`) | **Issues Found** | `CTL-01`, `CTL-03`, `CTL-05` |
| Crash-Mid-Write, Rollback Saga, Rewind, Human Wait, `DOC-01..19`, `review_contract:` | **Issues Found** | `CTL-02`, `CTL-04`, `CTL-06`, `CTL-07`, `CTL-08`, `CTL-09` (`_check_review_contract_for_release` verified clean) |
| `S2-02` / `S2-03` / `S2-06` / `S2-07` Cross-Seam Residual Alignment | **1 Gap** | `RES-01` (missing `eos_card_lifecycle`/`eos_email_cos` MCP tools; `PROVIDER_CATALOG` & `en.json` i18n keys verified aligned) |

---

## 3. Security, Privacy & Trust Findings (`S3-02`)

### `SEC-01` [P0] — `eos-intake-email.yml` Passes Invalid `nonce_header=` Kwarg to `verify_cloudflare_hmac_envelope()`
- **Location:** `examples/ci/eos-intake-email.yml:91-97` vs `framework/eos_intake.py:1427-1436`
- **Defect Class:** Contract Drift / Auth Gate Crash
- **Sibling Surfaces:** `examples/ci/eos-intake-web.yml:100`, `framework/eos_intake.py:1427-1436`
- **Detail:** `examples/ci/eos-intake-email.yml:96` calls `eos_intake.verify_cloudflare_hmac_envelope(..., nonce_header=str(envelope.get("nonce") or ""))`. The function signature in `framework/eos_intake.py:1432` is `nonce: str`, not `nonce_header`.
- **Benign Repro:** Running the inline Python check from `eos-intake-email.yml` against any valid JSON payload fails immediately with:
  `TypeError: verify_cloudflare_hmac_envelope() got an unexpected keyword argument 'nonce_header'`.
- **Target:** `S3-02` (`examples/ci/eos-intake-email.yml`)

### `SEC-02` [P0] — Missing Privacy & Multi-User Isolation Gates in MCP Tools & Resources
- **Location:** `framework/eos_mcp.py:2685-2726`, `framework/eos_mcp.py:2781`, `framework/eos_mcp.py:7874-7875`
- **Defect Class:** Authorization / Privacy Seam Asymmetry
- **Sibling Surfaces:** `eos_mcp.py` (`eos://decisions`, `eos://proof-packets`, `eos://finops`, `eos_ready` all invoke `evaluate_mcp_resource_gate`); `eos_acp.py`
- **Detail:** `_tool_usage_show` (`eos_mcp.py:2685`), `_tool_validate` (`2713`), `_tool_sentinel_check` (`2781`), and `_tool_trust_status` (backing `eos://trust` at `7874` and `eos://usage` at `7875`) do not enforce `evaluate_mcp_resource_gate` / `is_epic_in_private_stream` / `exclude_private`. In `_tool_usage_show(card_id=...)` (`2700-2709`), an unprivileged/scoped MCP caller can query per-card budget/usage metadata for a private card; `_tool_validate` (`2713-2726`) validates and surfaces structure/findings for private epics even when `exclude_private` / restricted scope applies.
- **Benign Repro:** Invoke `_tool_validate(server, {"epic": "<private_epic>"})` or `_tool_usage_show(server, {"epic": "<private_epic>", "card_id": "<private_card>"})` via `EosMcpServer` under `readonly` / `exclude_private` context; private card/epic metadata is evaluated and returned without `evaluate_mcp_resource_gate` rejection.
- **Target:** `S3-02` (`framework/eos_mcp.py`)

### `SEC-03` [P1] — `eos_acp._clamp_session_mode` Escalates `"inbox_only"` to Read Profiles, Plus Fail-Open Fallback in `_is_private_target_for_tool`
- **Location:** `framework/eos_acp.py:147-155`, `framework/eos_acp.py:296-304`, `framework/eos_mcp.py` (`_tool_ready`)
- **Defect Class:** Privilege Escalation / Fail-Open Privacy Classification
- **Sibling Surfaces:** `framework/eos_mcp.py` (`evaluate_mcp_tool_gate`), `framework/eos_acp.py:317-325`
- **Detail:**
  1. `_clamp_session_mode(server_mode, requested_mode)` (`eos_acp.py:147-155`) explicitly replaces a client's narrower `requested_mode == "inbox_only"` request with `server_mode` (`"readonly"` or `"owner_readonly"`, 25 tools instead of 1 blind write tool).
  2. `_is_private_target_for_tool` (`eos_acp.py:296-304`) catches `Exception` on `_resolve_epic_and_card` and returns `False` ("not private"), whereas line `323-324` in the same function fails closed (`return True`).
  3. `_tool_ready` in `framework/eos_mcp.py` hardcodes `exclude_private_requested=False`, leaving ACP sessions reliant solely on post-hoc record filtering (`_filter_private_payload`) rather than upstream private-stream exclusion.
- **Benign Repro:** Verified directly: `eos_acp._clamp_session_mode('readonly', 'inbox_only')` returns `'readonly'`; `eos_acp._clamp_session_mode('owner_readonly', 'inbox_only')` returns `'owner_readonly'`.
- **Target:** `S3-02` (`framework/eos_acp.py`, `framework/eos_mcp.py`)

### `SEC-04` [P1] — `eos_control._extract_http_error_detail` Surfaces Unredacted Upstream `HTTPError` Bodies (API Keys / Tokens)
- **Location:** `framework/eos_control.py:5354-5385` (called at `5509`, `5564`, `5632`)
- **Defect Class:** Secret Redaction Bypass on Error Surfacing
- **Sibling Surfaces:** `framework/eos_mcp_http.py` (`_scrub_secret_text`), `framework/eos_diff.py` (`redact_diff_text`), `framework/eos_site.py` (`_PUBLIC_HYGIENE_PATTERNS`)
- **Detail:** `_extract_http_error_detail` calls `eos_security.sanitize_untrusted_text(detail)[:360]`, which only strips BiDi/HTML characters and leaves API keys, Bearer tokens, and credentials intact before returning error strings to Dashboard chat / transcripts.
- **Benign Repro:** Verified directly with a synthetic `urllib.error.HTTPError` body `{"error": "Invalid key sk-1234567890abcdefghijklmnop"}`: `eos_control._extract_http_error_detail(err)` returned verbatim `'HTTP 401: Invalid key sk-1234567890abcdefghijklmnop'`.
- **Target:** `S3-02` (`framework/eos_control.py`)

### `SEC-05` [P1] — `eos_guard.check_command_safety` Bypassed by `find -delete`/`-exec`, `bash -lc`/`-ec`, and `/tmp/../` Traversal
- **Location:** `framework/eos_guard.py:154`, `framework/eos_guard.py:698-706`, `framework/eos_guard.py:1085`, `framework/eos_guard.py:1223`
- **Defect Class:** Destructive-Command Sandbox & Path-Normalization Bypass
- **Sibling Surfaces:** `framework/epic.py:17849-17853` (`eos guard check-cmd`)
- **Detail:**
  1. `"find"` is listed in `_READONLY_VERBS` (`154`), causing `_analyze_command_internal` (`1223`) to short-circuit and mark `find` safe regardless of `-delete`, `-exec`, `-execdir`, or `-ok` flags.
  2. Shell wrapper recursion checks `"-c" in args` (`1085`), missing combined POSIX flags such as `bash -lc "..."` or `sh -ec "..."`.
  3. `_is_safe_temp_path` (`698-706`) checks normalized string prefix `/tmp/` without rejecting `..` segments.
- **Benign Repro:** Verified directly:
  - `eos_guard.check_command_safety('.', 'find . -delete')['decision']` -> `'allow'`
  - `eos_guard.check_command_safety('.', 'find /tmp -exec rm -rf {} ;')['decision']` -> `'allow'`
  - `eos_guard.check_command_safety('.', 'bash -lc "rm -rf /etc"')['decision']` -> `'allow'`
  - `eos_guard._is_safe_temp_path('/tmp/../Users/nova')` -> `True`
- **Target:** `S3-02` (`framework/eos_guard.py`)

### `SEC-06` [P1] — `eos_service.render_service_configs` Crashes with `PermissionError` on Host `~/.config` `lstat()` During Cross-OS Dry-Run Preview
- **Location:** `framework/eos_service.py:226-233`, `framework/eos_service.py:619-620`
- **Defect Class:** Sandbox Boundary Failure / Unhandled Host Filesystem Probe in Dry-Run Renderer
- **Sibling Surfaces:** `framework/epic.py` (`service render` / `init --install-services`)
- **Detail:** `render_service_configs(..., os_name="linux")` calls `_assert_safe_dir_and_dest(base_dir)` (`620`), which unconditionally calls `anc.is_symlink()` across `target_dir.parents` (`229-230`). On sandboxed macOS or cross-OS previews where `base_dir` is `~/.config/systemd/user`, `lstat()` on `/Users/<user>/.config` throws `PermissionError` even though zero files are written.
- **Benign Repro:** Verified directly inside workspace sandbox: `eos_service.render_service_configs('.', os_name='linux')` raises `PermissionError: [Errno 1] Operation not permitted: '/Users/nova/.config'`.
- **Target:** `S3-02` (`framework/eos_service.py`)

### `SEC-07` [P1] — `eos_webhooks._SSRFGuardedRedirectHandler` Forwards `Authorization` & `X-EOS-Signature-256` Across Redirects
- **Location:** `framework/eos_webhooks.py:792`
- **Defect Class:** Cross-Origin Credential & HMAC Signature Leak on HTTP Redirect
- **Sibling Surfaces:** `framework/eos_remote_transport.py:890` (strips `Authorization` on cross-origin redirect)
- **Detail:** `inspect.getsource(eos_webhooks._SSRFGuardedRedirectHandler)` confirms it does not strip `Authorization`, `X-EOS-Signature-256`, or `Cookie` headers (and preserves POST body on 307/308) when following a redirect to a different origin, unlike `eos_remote_transport._SSRFGuardedRedirectHandler`.
- **Benign Repro:** Compare `eos_webhooks._SSRFGuardedRedirectHandler.redirect_request` against `eos_remote_transport._SSRFGuardedRedirectHandler.redirect_request` with a 307 redirect from `https://a.example/hook` to `https://b.example/other`; `Authorization` and `X-EOS-Signature-256` remain attached to the redirected request.
- **Target:** `S3-02` (`framework/eos_webhooks.py`)

### `SEC-08` [P1] — `eos_site.py` Omits `exclude_private` Checks on `/api/sentinels`, `/api/orchestrator`, Lifecycle Mutations & `/api/cards/resume-human`, Plus Bare `return` in `_check_csrf`
- **Location:** `framework/eos_site.py:5715` (`5731, 5744`), `framework/eos_site.py:6294-6301`, `framework/eos_site.py:9259-9435`
- **Defect Class:** Privacy Filter Asymmetry Across HTTP Endpoints + Subtle Return-Value Defect
- **Sibling Surfaces:** `/api/card/move-to-private` (`7901`, checks `if ctx.exclude_private:`), `/api/cards/lifecycle` GET (`5106`)
- **Detail:**
  1. `GET /api/sentinels` (`6294`) and `GET /api/orchestrator` (`6298`) do not filter records by `ctx.exclude_private`, potentially surfacing private epic slugs/orchestrator items when serving `--exclude-private`.
  2. `POST /api/cards/resume-human` (`9259-9325`), `POST /api/cards/{archive,unarchive,trash,restore}` (`9327-9393`), and `POST /api/cards/purge` (`9394-9435`) never check `if ctx.exclude_private:` (verified programmatically), unlike `/api/card/move-to-private` (`7901`), allowing an operator/client on `--writable --exclude-private` to target private epics by `epic_id`.
  3. `_check_csrf` (`5715`, typed `-> bool`) has bare `return` branches returning `None` instead of `False` (works under truthiness check `if not self._check_csrf(ctx):`, breaks strict `is False` checks).
- **Benign Repro:** Run Dashboard with `--writable --exclude-private`; `GET /api/sentinels` returns sentinel slugs for private epics, and `POST /api/cards/archive` accepts a private `epic_id` without a `403 forbidden_path` rejection.
- **Target:** `S3-02` (`framework/eos_site.py`)

### `SEC-09` [P1] — `eos_privacy.is_epic_meta_private()` Fails Open (`return False`) on Malformed `EPIC.md` Frontmatter
- **Location:** `framework/eos_privacy.py:548-568`
- **Defect Class:** Fail-Open Privacy Classification
- **Sibling Surfaces:** `eos_privacy.is_epic_in_private_stream`, `eos_site.export_public_progress`, `eos_replay.compile_replay_bundle`
- **Detail:** `is_epic_meta_private` catches `Exception` (`567-568`) and returns `False` ("not private") if `yaml.safe_load` or file decoding fails on `<epic>/_eos/EPIC.md`. A syntax error in a private epic's `EPIC.md` frontmatter silently causes privacy filters to treat the epic as public unless covered by a `private: true` stream config.
- **Benign Repro:** Place invalid YAML (`visibility: [unterminated`) in `<epic>/_eos/EPIC.md`; `eos_privacy.is_epic_meta_private(ep_dir)` returns `False` instead of failing closed or raising `PrivacyError`.
- **Target:** `S3-02` (`framework/eos_privacy.py`)

### `SEC-10` [P1] — `eos_trust.CORE_REQUIRED_EOS_FILES` Omits Pass-1 Security/Runtime Modules
- **Location:** `framework/eos_trust.py` (`CORE_REQUIRED_EOS_FILES`)
- **Defect Class:** Incomplete Integrity Verification Manifest
- **Sibling Surfaces:** `framework/eos_doctor.py` (`DOC-04`), `framework/eos_skills.py`
- **Detail:** Verified directly against `eos_trust.CORE_REQUIRED_EOS_FILES`: `framework/eos_service.py`, `framework/eos_guard.py`, `framework/eos_sentinel.py`, `framework/eos_card_lifecycle.py`, and `framework/eos_email_cos.py` are omitted. `verify_repo_security` will not flag missing or tampered copies of these modules in `eos/`.
- **Benign Repro:** Check `f not in eos_trust.CORE_REQUIRED_EOS_FILES` for those 5 paths -> all 5 are missing.
- **Target:** `S3-02` (`framework/eos_trust.py`)

### `SEC-11` [P1] — `eos_proof.render_proof_packet_markdown` Emits Unsanitized `cross_model["summary"]` into Public PR Comments
- **Location:** `framework/eos_proof.py:2301`, `framework/eos_proof.py:2434-2437`
- **Defect Class:** Incomplete Public-Text Sanitization on Sibling Fields
- **Sibling Surfaces:** `eos_proof.py:2281, 2340, 2357, 2453, 3050` (all sanitize via `sanitize_public_text`), `eos_replay.py:150`
- **Detail:** In `render_proof_packet_markdown`, `pairs[0].get("summary")` (`2301`) and `(c.get("cross_model") or {}).get("summary")` (`2434`) are interpolated directly into the PR Markdown summary and table row without passing through `sanitize_public_text()` or escaping `|` / newlines (whereas `title`, `summary_line`, `diff_error`, and `remediation` all pass through `sanitize_public_text()`).
- **Benign Repro:** Render a PR proof packet where a non-private card's `cross_model.summary` contains a local `/Users/...` path, email, or `|\n` table-breaking characters -> `render_proof_packet_markdown` emits it verbatim into the PR comment.
- **Target:** `S3-02` (`framework/eos_proof.py`)

### `SEC-12` [P2] — `eos_mcp_http.py` Skips Audit Logging on `GET`/`DELETE`, Skips Rate Limiting on `DELETE`, and Reads 4 MiB Body Before Auth in `do_POST`
- **Location:** `framework/eos_mcp_http.py:1759-1940` (`do_GET` `1759`, `do_POST` `1847` / `rfile.read` `1879`, `do_DELETE` `1915`)
- **Defect Class:** Transport Ordering & Audit/Rate-Limit Coverage Gap
- **Sibling Surfaces:** `handle_mcp_http_post` (`1144-1608`), `eos_site.py`
- **Detail:** `_safe_audit_log` is invoked throughout `handle_mcp_http_post`, but `do_GET` (SSE endpoint) and `do_DELETE` (session termination) omit `_safe_audit_log`; `do_DELETE` also bypasses `rate_limiter`; and `do_POST` reads up to `4 MiB` via `self.rfile.read(content_length)` at line `1879` prior to `Host` / Bearer token validation inside `handle_mcp_http_post`.
- **Benign Repro:** Send unauthenticated `POST /mcp` with a valid `Content-Length <= 4 MiB` and invalid `Host` or missing `Authorization` header -> server reads the full body into memory before rejecting; send `DELETE /mcp` -> neither `rate_limiter` nor `_safe_audit_log` records the call.
- **Target:** `S3-02` (`framework/eos_mcp_http.py`)

### `SEC-13` [P2] — Cloudflare Turnstile Worker Reflects Arbitrary `Origin` When `ALLOWED_ORIGINS` Is Unset
- **Location:** `examples/integrations/cloudflare-turnstile-contact-form/worker.js:408-412`
- **Defect Class:** Fail-Open CORS Fallback
- **Sibling Surfaces:** `eos_site.py` (`_check_host` / `_check_origin`)
- **Detail:** `buildCorsHeaders` checks `if (allowedOrigins.length > 0)` (`401`); when `env.ALLOWED_ORIGINS` is unset/empty, `else if (reqOrigin)` (`408-412`) mirrors any `Origin` header into `Access-Control-Allow-Origin: reqOrigin`. Reference templates should fail closed (omit ACAO or reject cross-origin `POST`/`OPTIONS`) unless `ALLOWED_ORIGINS` is configured.
- **Benign Repro:** Deploy `worker.js` without `ALLOWED_ORIGINS` and send `OPTIONS` with `Origin: https://evil.example` -> response returns `Access-Control-Allow-Origin: https://evil.example`.
- **Target:** `S3-02` (`examples/integrations/cloudflare-turnstile-contact-form/worker.js`)

### `SEC-14` [P2] — `streams._cached_load_priv_json` Returns Mutable Cached `dict` Reference Without Copy
- **Location:** `framework/streams.py:416-425` (line `421`)
- **Defect Class:** Shared Mutable Thread-Local Cache Aliasing
- **Sibling Surfaces:** `streams.py` (`_SNAPSHOT_TLS`, `_EPIC_INGEST_CACHE`)
- **Detail:** Line `421` does `return hit[1] if sig is not None else dict(hit[1])`. Returning `hit[1]` uncopied when `sig is not None` allows any caller that mutates the returned dict to silently poison subsequent lookups within the same snapshot scope / thread.
- **Benign Repro:** Call `_cached_load_priv_json` twice for the same `(repo_root, rel_path)` where `sig is not None`, mutate a key on the first result -> the second call observes the mutation.
- **Target:** `S3-02` (`framework/streams.py`)

---

## 4. Control, Concurrency & Failure-Recovery Findings (`S3-03`)

### `CTL-01` [P0] — Cross-Epic `owns_paths` Claim TOCTOU Race & Orphaned Card State on `record_presence` Failure
- **Location:** `framework/epic.py:6553`, `framework/epic.py:7102-7161`, `framework/epic.py:7201`, `framework/epic.py:7348-7392`
- **Defect Class:** Lock-Scope Boundary Gap (Check-Then-Act Race + Missing Rollback)
- **Sibling Surfaces:** `epic.py:7289-7291` (`_rollback_claimed_card` on `WorktreeError`), `eos_board.find_conflicting_path_reservations`, `eos_board.record_presence`
- **Detail:**
  1. `claim_card` holds only the single-epic lock `epic_lock(target_epic)` (`6553`), scans sibling epics (`_scan_active_card_path_owners` at `7102`) and `.eos-board/reservations.json` (`7128`) **without holding `board_lock`**, writes `status: in_progress` to `<card>.md` (`7201`), releases `epic_lock`, and only *afterward* calls `record_presence(..., verify_path_reservations=True)` (`7348`), which acquires `board_lock`.
  2. Two concurrent claims on different epics (`EPIC_A/A1`, `EPIC_B/B1`) targeting overlapping `owns_paths` can both pass `7102`/`7128`, both mutate their card files to `in_progress`, and if the second caller's `record_presence` raises a path reservation conflict at `7362`, its card file remains stranded in `status: in_progress` (unlike `WorktreeError` at `7290`, lines `7348-7392` do not call `_rollback_claimed_card`).
- **Benign Repro:** Concurrently invoke `claim_card` for `EPIC_A/A1` and `EPIC_B/B1` with `owns_paths=["framework/shared.py"]` -> both pass the unlocked pre-check inside separate `epic_lock`s and write `in_progress` before `board_lock` serializes reservation writes.
- **Target:** `S3-03` (`framework/epic.py`, `framework/eos_board.py`)

### `CTL-02` [P1] — `eos_email_cos` `email-watcher` `launchd` Plist Emits `KeepAlive: true` Without `--loop`, Causing Respawn Hot-Loop
- **Location:** `framework/eos_email_cos.py` (`render_launchd_plist`) vs `framework/epic.py:19011-19066`
- **Defect Class:** Daemon / CLI Contract Mismatch (Infinite Hot-Loop)
- **Sibling Surfaces:** `framework/eos_service.py` (`render_service_configs`), `framework/epic.py` (`intake watch-email`)
- **Detail:** Verified directly: `eos_email_cos.render_launchd_plist(repo_root, "email-watcher")` outputs `<key>KeepAlive</key><true/>` with `ProgramArguments: [..., "intake", "watch-email"]` (no `--loop`). In `epic.py:19049-19066`, `intake watch-email` without `--loop` or `--once` prints status and immediately exits `0`, causing `launchd` (`KeepAlive: true`) to continuously respawn the process.
- **Benign Repro:** Call `eos_email_cos.render_launchd_plist('/tmp/repo', 'email-watcher')` and inspect `ProgramArguments` + `KeepAlive`; `eos intake watch-email` exits `0` immediately without blocking.
- **Target:** `S3-03` (`framework/eos_email_cos.py`, `framework/epic.py`)

### `CTL-03` [P1] — Nested File-Lock Chain in `eos_email_cos.py` (`watcher.lock -> dedup.lock -> epic_lock`)
- **Location:** `framework/eos_email_cos.py:239`, `framework/eos_email_cos.py:1717`, `framework/eos_email_cos.py:1746`, `framework/eos_email_cos.py:2112`
- **Defect Class:** Nested Lock-Ordering Violation / Deadlock Risk
- **Sibling Surfaces:** `framework/eos_mandates.py:575` (`_non_nested_file_lock`), `framework/eos_autopilot_kernel.py:3477` (`_non_nested_eos_local_lock`)
- **Detail:** `run_email_watcher_once` holds `_local_file_lock(.email_watcher.lock)` (`2112`) while calling `process_owner_email_cos`, which acquires `_local_file_lock(.owner_cos_dedup.lock)` (`1717`) and inside that lock invokes `eos_intake.create_intake_drop` (`1746`), acquiring `epic_lock` (and intake local locks). `_local_file_lock` (`239`) has no thread-local nested-lock detector, breaking EOS's zero-nested-lock invariant across `eos_email_cos -> eos_intake -> epic_lock`.
- **Benign Repro:** Call `run_email_watcher_once` with a pending CoS email matching intake triage -> thread holds `.email_watcher.lock` -> `.owner_cos_dedup.lock` -> `epic_lock` simultaneously.
- **Target:** `S3-03` (`framework/eos_email_cos.py`)

### `CTL-04` [P1] — `eos_control_loops._check_card_quarantined_on_disk` Fails Open (`return False`) on Parse/Read Errors
- **Location:** `framework/eos_control_loops.py:561-583` (caller at `1052`)
- **Defect Class:** Fail-Open Quarantine Gate on Exception
- **Sibling Surfaces:** `framework/epic.py:6570` (`_evaluate_card_quarantine_for_worker`), `framework/eos_intake.py:1808`
- **Detail:** If `epic_mod.parse_card(card_path)` or `_read_epic_frontmatter(ep, root)` raises inside `_check_card_quarantined_on_disk` (`571-582`), `except Exception: return False` (`581-582`) treats the card as **non-quarantined** in `route_control_event` (`1052`), allowing auto-dispatch routing instead of failing closed (`return True`).
- **Benign Repro:** Corrupt or restrict read permissions on a `triage_inbox` epic's `EPIC.md` or card file while calling `route_control_event(..., card_id=...)` -> `_check_card_quarantined_on_disk` returns `False`.
- **Target:** `S3-03` (`framework/eos_control_loops.py`)

### `CTL-05` [P1] — Unlocked Read-Modify-Write & Silent Reset-to-Empty on `.eos-local/skill_waivers.json`
- **Location:** `framework/eos_methodologies.py:1244-1265`, `framework/eos_methodologies.py:1314-1391`, `framework/eos_methodologies.py:1427-1445`
- **Defect Class:** Concurrent Lost-Update Race + Fail-Empty State Destruction
- **Sibling Surfaces:** `eos_mandates.py` (`mandate_lock`), `eos_human_wait.py` (`_human_wait_lock`), `eos_triggers.py` (`_schedule_state_lock`)
- **Detail:** `_read_json_0600_nofollow` (`1244-1265`) catches any `Exception` (`JSONDecodeError`, `OSError`) and returns an empty ledger `{"schema_version": 1, "waivers": {}}`. Neither `request_skill_waiver` (`1314-1390`) nor `decide_skill_waiver` (`1427-1445`) acquires a file lock around read -> modify -> `_save_skill_waivers`. Concurrent calls overwrite each other's updates, and a transient read/parse failure causes `_save_skill_waivers` to wipe all recorded waivers.
- **Benign Repro:** Concurrently invoke `request_skill_waiver` for two distinct skill SHA-256 hashes (or call `request_skill_waiver` when `skill_waivers.json` has a temporary parse error) -> prior waivers are dropped/overwritten.
- **Target:** `S3-03` (`framework/eos_methodologies.py`)

### `CTL-06` [P1] — Causal Rollback Saga Ignores `git branch -f` Failure & Reads `mandates.yaml` Without Symlink/Boundary Guard
- **Location:** `framework/epic.py:13182-13185`, `framework/epic.py:13234-13238`
- **Defect Class:** Mid-Saga Silent Step Failure + Symlink Read Boundary Gap
- **Sibling Surfaces:** `framework/eos_mandates.py` (`_assert_safe_local_path`, `activate_policy`), `framework/eos_rewind.py`
- **Detail:**
  1. In Step 3 of `execute_decision_rollback` (`13182-13185`), `subprocess.run(["git", "-C", str(root), "branch", "-f", revert_branch, base_ref], ...)` never checks `returncode != 0`. If `git branch -f` fails (e.g., ref conflict or Git lock contention), the saga still records `revert_branch` in `saga["compensating_revert_branches"]`, writes a compensating revert card pointing to a nonexistent branch, parks merged cards, and marks Step 3 completed.
  2. In Step 4 (`13234-13238`), when `narrow_rule=True`, `mandates_file = root / "eos" / "mandates.yaml"` is read via `mandates_file.read_text()` and raw `yaml.safe_load` without checking `mandates_file.is_symlink()` or `resolve().is_relative_to(root)`.
- **Benign Repro:** Pre-create a conflicting branch `eos/rollback` (making `eos/rollback/<dec_id>` invalid in Git) and execute `execute_decision_rollback` with a merged card -> `git branch -f` fails silently while Step 3 reports success and creates a dangling compensating card.
- **Target:** `S3-03` (`framework/epic.py`)

### `CTL-07` [P1] — Non-Atomic Split Mutation in `resume_human_card` Causes Duplicate Wait Episodes on Crash Recovery
- **Location:** `framework/epic.py:10155-10183`, `framework/eos_human_wait.py:880-938`
- **Defect Class:** Crash-Mid-Update State Desynchronization & Recovery Duplication
- **Sibling Surfaces:** `epic.py:10069-10095` (`wait_human_card`)
- **Detail:** `resume_human_card` (`epic.py:10155-10183`) first marks the wait inactive (`active: False, status: "resumed"`) in `.eos-local/human_waits.json` via `eos_human_wait.resume_human_wait`, and only afterwards updates card markdown via `_mutate_unclaimed_card_front_matter` (`10177`). If the card write fails or the process crashes in between, the next `resume-human` retry finds `is_waiting == False` while `_card_meta_indicates_human_wait(meta_dict) == True` (`eos_human_wait.py:882`), synthesizes an extra episode (`episode_count = len(prev_eps) + 1`), and re-accumulates `paused_wall_seconds` into `episodes[-1]` (plus if `human_wait_started_at` fails coercion at `889`, `episode_paused` collapses to `0.0`).
- **Benign Repro:** Call `resume_human_wait` (marking `human_waits.json` resumed) while leaving `human_wait_paused: true` on `card.meta`, then re-run `resume_human_wait(..., card_meta=card.meta)` -> `episode_count` increments by an extra synthetic recovery episode.
- **Target:** `S3-03` (`framework/epic.py`, `framework/eos_human_wait.py`)

### `CTL-08` [P2] — `DOC-08`, `DOC-09`, `DOC-17`, and `DOC-19` Silently Swallow Unexpected Exceptions
- **Location:** `framework/eos_doctor.py:1996-1997` (`DOC-17`), `3345-3346` (`DOC-19`), `4079-4080` (`DOC-09`), `4094-4095` (`DOC-08`)
- **Defect Class:** Silent Error Swallowing on Diagnostic / Security Gates
- **Sibling Surfaces:** `eos_doctor.py` (`DOC-13` emits explicit YAML-error findings; `DOC-18` reports lock probe errors)
- **Detail:** Four doctor checks catch broad `Exception` and execute bare `pass` instead of emitting a warning/error finding: `DOC-17` orphan-PID presence scan (`1996`), `DOC-19` `PRIV-05` tracked-file privacy check (`3345`), `DOC-09` `webhooks.yaml` tracked/permissions check (`4079`), and `DOC-08` linked-worktree hygiene scan (`4094`). Under an unexpected subprocess/JSON/import error, `doctor --strict` passes silently with zero diagnostic signal.
- **Benign Repro:** Inject a `subprocess.TimeoutExpired` or error inside `_scan_worktree_hygiene_doc08` or `eos_privacy.check_privacy` and run `doctor(strict=True)` -> affected DOC code reports zero findings instead of an evaluation-error warning.
- **Target:** `S3-03` (`framework/eos_doctor.py`)

### `CTL-09` [P2] — `eos_reflex` Persists Wake/Hop/Cooldown Counters Before `_apply_cyclic_deadlock_guard` Runs
- **Location:** `framework/eos_reflex.py:3514-3559`
- **Defect Class:** Lock-Boundary / State-Mutation Ordering Mismatch
- **Sibling Surfaces:** `framework/eos_control_loops.py` (`detect_cyclic_dispatch_deadlock`)
- **Detail:** `eos_reflex` acquires `_reflex_state_lock` (`3514`), mutates and persists `state` (`_save_reflex_state` at `3538`) before calling `_apply_cyclic_deadlock_guard` (`3554`) outside the lock. When `_apply_cyclic_deadlock_guard` suppresses a wake (`halt_cyclic_deadlock`), the wake was already persisted in `wakes_recent` / `hop_counts` / `last_fired_at` (fail-safe for throttling, but inflates hop/rate counters for wakes that never dispatched and evaluates `state["dedup_history"]` unlocked).
- **Benign Repro:** Trigger a wake whose target card already has a cyclic `reject -> rework -> verify` loop in disk history -> wake is suppressed in `wake_recs`, yet `reflex_state.json` records the fired cooldown and hop increment.
- **Target:** `S3-03` (`framework/eos_reflex.py`)

---

## 5. Residual `S2-02` / `S2-03` / `S2-06` / `S2-07` Cross-Check (`RES-*`)

### `RES-01` [P1] — `S2-07` Card Lifecycle & Email-CoS Have Zero MCP Tool Exposure (+ Minor Protocol Default Skew)
- **Location:** `framework/eos_mcp.py:381-382`, `framework/eos_mcp_http.py:95-96`, `server.json:33, 52-74`
- **Defect Class:** Cross-Surface Feature & Contract Drift
- **Detail:**
  1. `S2-07` added `framework/eos_card_lifecycle.py` (Archive/Unarchive/Trash/Restore/Purge) and `framework/eos_email_cos.py` (Owner Email CoS + launchd/systemd units) and exposed them in `epic.py` CLI and `eos_site.py` HTTP routes, **but `framework/eos_mcp.py` exposes zero MCP tools for either module** (`rg` confirmed 0 occurrences of `archive_card`, `trash_card`, `email_cos`, or `process_owner_email` in `eos_mcp.py`). Note `server.json` (`25/25/1/51/53`) accurately reflects the current `eos_mcp.py` `TOOL_REGISTRY`, so any future MCP tool wiring must update `server.json` and `EOS_ASSISTANT_KNOWLEDGE.md` in lockstep.
  2. Minor protocol default mismatch: `eos_mcp_http.py:96` sets `DEFAULT_MCP_HTTP_PROTOCOL_VERSION = "2025-06-18"`, whereas `eos_mcp.py:382` sets `DEFAULT_PROTOCOL_VERSION = "2025-03-26"` (both include `"2025-06-18"` in supported versions).
- **Target:** `S3-02` (or follow-on `S2-07` MCP wiring card per coordinator scope decision).

### Verified Clean (`0` Residual Drift)
- **`S2-02` / `S2-03` Local Chat Providers & Dashboard i18n:** All 12 provider IDs in `PROVIDER_CATALOG` are present in `framework/site_assets/app.js`, and 0 `t("...")` keys referenced by `app.js` are missing from `framework/site_assets/i18n/en.json`.
- **`S2-03` Markdown / ForeignObject Sanitization:** `app.js:1475-1670` escapes HTML via `esc()`, enforces trust-tier URL filtering via `safeUrl()`, and sanitizes SVG exports via `stripDangerousHtmlFromString()` (`17825-17867`).
- **`S2-06` Public Exporters & Optional Modules:** `eos_bakeoff.render_bakeoff_scorecard_svg` (`1767`), `eos_replay.compile_replay_bundle` (`747`) + `render_replay_summary_svg` (`1368`), `eos_rewind.format_negative_memory_entry` (`929`), `eos_site.export_public_progress` (`1985`), and all 8 `modules/*` packages enforce `exclude_private` / secret-hygiene gates.
- **`review_contract:` Gate (`epic.py:7478-7556, 7695`):** Enforced mechanically on `release --status done` without silent bypasses.
