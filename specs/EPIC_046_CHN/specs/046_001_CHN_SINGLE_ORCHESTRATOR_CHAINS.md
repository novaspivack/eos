# 046_001_CHN — Single-Orchestrator Background Swarm Chains (`cns chain`)

## 1. Problem & User Experience Goal

Running multi-epic or multi-wave agent work today creates two friction points:
1. **Manual prompt copy-pasting** between waves or idle LLM polling loops that burn tokens while waiting on upstream work or CI.
2. **Sidebar chat sprawl** when each downstream stream opens yet another GUI chat window.

`cns chain` solves both cleanly with a **Single-Orchestrator default**:
- You work in **one Orchestrator chat** (or the Web Dashboard / CLI).
- You define a declarative chain manifest (`.cns-board/chains/<CHAIN_ID>.json`) describing ordered streams or a wave DAG (`Stream 1 -> Stream 2 -> Stream 3`).
- By default (`mode: background`), a `$0` local sidecar watcher polls upstream sentinels (`framework/cns_sentinel.py`) and launches each ready stream as a **headless background CLI worker** (`claude` / `claude-code`, `codex`, `gemini`, `cursor-agent`, `opencode`, or `print_only`) via a pure-stdlib Python trampoline inside its own isolated Git worktree (`framework/cns_worktree.py`).
- Every stream writes structured completion receipts and durable follow-ons (`framework/cns_followon.py`) back to the shared `.cns-board/` / `.cns-local/` plane so the single Orchestrator chat and Web Dashboard show everything in one place.
- Separate Antigravity GUI chat auto-opening is **opt-in** (`mode: chats` in manifest), never the default. Closed GUI-only IDEs use honest `notify_only` (zero fragile AppleScript/UI automation).

### Honest Single-Orchestrator Wakeup Paths
Because idle IDE chat sessions do not self-wake on raw file writes, `cns chain` supports four honest wakeup/notification mechanisms:
1. **Active reactive wait (zero idle LLM tokens):** Run `cns chain watch <chain_id>` or `cns board watch --agent coordinator --wake-on-message` as a background task; Antigravity wakes the Orchestrator chat reactively the second a stream completes, blocks, or requests a decision.
2. **Passive Turn-1 awareness:** `cns status` and MCP `cns_overview` surface compact `active_chains_count`, `open_followons_count`, and `open_decisions_count` on Turn 1.
3. **Web Dashboard live cockpit:** Live Auto-Refresh + topbar Attention badge (`getEffectiveHumanAttentionState()`) + desktop browser alerts (`🔔 Alerts`).
4. **Optional outbound webhooks (`cns_webhooks.py`):** Emit `chain_stream_completed`, `chain_halted_blocked`, and `chain_decision_needed` events when configured.

---

## 2. Storage & Privacy Layout

| Artifact | Location | Tracked in Git? | Permissions / Notes |
| :--- | :--- | :--- | :--- |
| Draft Chain Manifest | `<primary_root>/.cns-board/chains/<chain_id>.json` | **No** (gitignored) | Shared across worktrees/chats; hashed on approve |
| Approved Manifest Snapshot | `<primary_root>/.cns-local/chains/<chain_id>.approved.json` | **No** (gitignored) | `0o600`, written with `O_NOFOLLOW` on `approve`; execution reads strictly from this snapshot + verifies draft hash matches (eliminates TOCTOU) |
| Chain Runtime State & PID/PGID Table | `<primary_root>/.cns-local/chains/<chain_id>.state.json` | **No** (gitignored) | `0o600` atomic JSON; holds `manifest_sha256`, chain `visibility`, per-stream status, PID/PGID, `host` (`platform.node()`), `run_id`, worktree path, branch, log paths |
| Kernel PID-Reuse Locks | `<primary_root>/.cns-local/chains/locks/<chain_id>_<stream_id>_<run_id>.pidlock` | **No** (gitignored) | `0o600` exclusive `fcntl.flock` held by trampoline for exact process lifetime (immune to OS PID reuse) |
| Stream Exit Receipts & Runner Follow-On Drops | `<primary_root>/.cns-local/chains/receipts/<chain_id>/<stream_id>.exit.json` & `.followons.json` | **No** (gitignored) | `0o600`; trampoline writes `.exit.json` atomically; runner may drop raw `.followons.json` (treated strictly as untrusted!) |
| Stream Execution Logs | `<primary_root>/.cns-local/chains/logs/<chain_id>/<stream_id>.{out,err}.log` | **No** (gitignored) | `0o600`; status/board excerpts pass through `cns_secret_patterns.redact_secrets` |
| Chain Lock | `<primary_root>/.cns-local/chains/.chain.lock` | **No** (gitignored) | Dedicated `fcntl` + in-proc lock; NEVER nested with `epic_lock`, `board_lock`, `followon_lock`, or `worktree_lineage_lock` |
| Example Manifests | `examples/chains/*.json` | **Yes** | Sanitized, universal synthetic examples (`print_only` default) |

---

## 3. Declarative Chain Manifest Schema (`schema_version: 1`)

```json
{
  "schema_version": 1,
  "chain_id": "v230-release-wave",
  "title": "CNS - v2.3.0 Delivery Chain",
  "mode": "background",
  "adapter": "claude",
  "max_streams": 8,
  "max_concurrent": 2,
  "poll_interval_seconds": 30,
  "require_ci_green": false,
  "verify_head": false,
  "halt_on_blocked": true,
  "worktree_mode": "isolated",
  "visibility": "public",
  "streams": [
    {
      "id": "s1-core",
      "title": "CNS - Core Chain Engine",
      "epic": "specs/EPIC_046_CHN",
      "depends_on": [],
      "sentinel_slug": null,
      "emit_sentinel_slug": "chain-s1-core",
      "adapter": "claude",
      "owns_paths": ["framework/cns_chain.py"],
      "timeout_seconds": 1800,
      "prompt": "Implement and verify core chain engine cards per spec."
    },
    {
      "id": "s2-verify",
      "title": "CNS - Integration & Formal Verification",
      "epic": "specs/EPIC_046_CHN",
      "depends_on": ["s1-core"],
      "base_from_upstream": true,
      "sentinel_slug": "chain-s1-core",
      "emit_sentinel_slug": "chain-s2-verify",
      "adapter": "codex",
      "owns_paths": ["formal/lean/", "tests/"],
      "timeout_seconds": 1800,
      "prompt": "Run integration tests and formal verification checks."
    }
  ]
}
```

### Manifest Validation Rules (Fail-Closed)
- `chain_id` and every `stream.id`: `^[a-z0-9][a-z0-9._-]{0,63}$` (no `/`, `\`, `..`, control chars, NUL).
- `mode`: `"background"` (default) | `"chats"` (opt-in Antigravity loopback; bound at `plan` time so `start` cannot alter mode post-approval) | `"notify_only"` (Tier-3 GUI IDEs / manual handoff).
- `max_streams`: `1..32` (default `8`, hard ceiling `32`); `len(streams) <= max_streams`.
- `max_concurrent`: `1..8` (default `2`, hard ceiling `8`; clamped to `1` when `worktree_mode == "none"`). Must be verified with `3+` concurrent isolated worktree streams running simultaneously without lock contention, cross-worktree interference, or exit-receipt races.
- **Visibility inheritance (`PRIV-06`):** Effective `visibility` is computed fail-closed as the strictest of declared `visibility` and every referenced stream's `epic` / `owns_paths` (`cns_privacy.is_epic_in_private_stream()` or private path prefixes → forced to `"local_private"`).
- **DAG acyclicity & disjoint `owns_paths`:** Every `depends_on` references an existing `stream.id` with zero cycles (Kahn topological check). Concurrent streams (no dependency path between them) with overlapping `owns_paths` fail validation unless sequenced via `depends_on` or `max_concurrent == 1`.
- **Worktree & upstream branch propagation:** `worktree_mode: "isolated"` (default) spawns a worktree via `cns_worktree.spawn_chain_worktree()` using `branch_prefix="cns-chain"` (`cns-chain/<chain_id>/<stream_id>`) so `cns worktree gc` recognizes and cleans up chain worktrees seamlessly. When `base_from_upstream: true` and a stream has a single completed upstream dependency with a clean committed worktree branch, `base_ref` propagates from that upstream branch (defaulting to primary `HEAD` otherwise).
- **Approval TOCTOU protection:** Canonical `manifest_sha256` is computed over canonical sorted JSON bytes. `approve` writes the exact verified bytes to `0o600` `.cns-local/chains/<chain_id>.approved.json` (`O_NOFOLLOW`). Every `tick` reads the draft + approved snapshot bytes once, verifies both digests via `hmac.compare_digest`, and parses strictly from the approved snapshot. Any drift invalidates approval (`deny_unapproved_or_drifted`).

---

## 4. Pure Formalizable Gate Matrix (`evaluate_chain_launch_gate`)

Implemented as a pure, finite, deterministic Python function returning a **single canonical decision string**, exported to Lean 4 (`ChainLaunchGateMatrix.lean`, `#68`, `512` states, `0 sorry`, `0 axiom`):

### Inputs (`2^7 × 4 = 512` states)
- `approved_digest_valid: bool` — explicit human approval matches both `.approved.json` and current draft manifest SHA-256
- `kill_switch_or_frozen: bool` — global kill-switch (`cns_board.get_kill_switch_state`), `cns guard /freeze` (`cns_mandates.is_autopilot_frozen`), OR chain cancelled
- `board_paused: bool` — `.cns-board/` pause mode active
- `upstream_state: str` — `"ready"` | `"pending"` | `"blocked"` | `"awaiting_decision"`
- `within_stream_limit: bool` — total launched/planned streams `<= max_streams`
- `within_concurrency_cap: bool` — currently running streams `< max_concurrent`
- `worktree_ready: bool` — isolated worktree created/verified (or `worktree_mode == "none"` permitted)
- `adapter_allowed: bool` — adapter exists in allowlist, passes argv/env validation, and satisfies mode rules

### Deterministic Priority Order (Fail-Closed)
1. `kill_switch_or_frozen` → `"deny_kill_switch"`
2. `not approved_digest_valid` → `"deny_unapproved_or_drifted"`
3. `board_paused` → `"deny_board_paused"`
4. `upstream_state == "blocked"` → `"halt_upstream_blocked"`
5. `upstream_state == "awaiting_decision"` → `"wait_human_decision"`
6. `upstream_state == "pending"` → `"wait_upstream_pending"`
7. `not within_stream_limit` → `"deny_max_streams"`
8. `not within_concurrency_cap` → `"wait_concurrency_cap"`
9. `not worktree_ready` → `"deny_worktree_not_ready"`
10. `not adapter_allowed` → `"deny_adapter_disallowed"`
11. Otherwise → `"allow_launch"`

### Safety Theorems Proved in Lean 4 (`decide`)
- **Kill-switch / freeze supremacy:** `kill_switch_or_frozen = true -> decision = deny_kill_switch`.
- **Approval immutability:** `approved_digest_valid = false -> decision != allow_launch`.
- **Blocked cascade prevention:** `upstream_state = blocked -> decision != allow_launch` (and when not killed/unapproved/paused, `decision = halt_upstream_blocked`).
- **Decision hold:** `upstream_state = awaiting_decision -> decision != allow_launch`.
- **Concurrency & stream-cap enforcement:** `within_stream_limit = false` or `within_concurrency_cap = false` implies `decision != allow_launch`.
- **Worktree & adapter containment:** `worktree_ready = false` or `adapter_allowed = false` implies `decision != allow_launch`.

---

## 5. Honest 3-Tier Pluggable Host & Runner Adapter SPI

`framework/cns_chain.py` defines a declarative, zero-shell-eval `ChainAdapter` SPI aligned with `modules/autopilot/runners.py:429-483`:

| Tier | Mode | Adapters | Execution Mechanism |
| :--- | :--- | :--- | :--- |
| **Default (Recommended)** | `background` | `claude` (alias `claude-code`), `codex`, `gemini`, `cursor-agent`, `opencode`, `print_only` | Pure-stdlib Python trampoline (`sys.executable -m ...` / `epic.py chain _run-stream`, zero shell) spawned in its own process group (`start_new_session=True` on POSIX; `CREATE_NEW_PROCESS_GROUP` on Windows) inside isolated worktree. Prompts pass strictly via **`stdin`** (never `argv`, preventing `ps aux` leaks and `ARG_MAX` errors). |
| **Opt-In GUI Chat** | `chats` | `antigravity` | Delegates strictly to `cns_control_loops.invoke_antigravity_conversation_service()` over loopback (zero network imports in `cns_chain.py`). Falls back cleanly to `notify_only` when loopback env vars are absent (e.g., inside `launchd`/`systemd` OS sidecars — `plan` and `setup` emit a clear warning). |
| **Closed GUI-Only IDEs** | `notify_only` | `notify_only` (Cursor GUI, Windsurf GUI, VS Code/Copilot, Cline, Roo, Zed) | Zero AppleScript/UI hacks. Posts a secret-scrubbed board handoff (opaque-redacted if private) + copy-ready single-block prompt and marks stream `ready_for_handoff`. |

### Background Runner Argv Contracts (Validated Before `Popen`, Prompt on `stdin`)
- `claude` / `claude-code`: `["claude", "-p", "--permission-mode", "acceptEdits", "--output-format", "json"]`
- `codex`: `["codex", "exec", "-s", "workspace-write", "-"]`
- `gemini`: `["gemini", "-p", "", "--approval-mode", "auto_edit"]` (verified against installed CLI flags; non-interactive edit mode enabled)
- `cursor-agent`: `["cursor-agent", "-p", "--output-format", "json"]` (explicit binary name; never bare `agent`)
- `opencode`: `["opencode", "run"]`
- `print_only`: deterministic `$0` dry-run/smoke adapter writing a structured execution receipt without spawning external AI CLIs.

### Strict Environment, PATH & Argv Security
- **Unconditional credential scrubbing:** Always strip `FORBIDDEN_CREDENTIAL_ENVS` + any env var ending in `_TOKEN`, `_SECRET`, `_API_KEY`, `_PASSWORD`, `_PRIVATE_KEY`, `_CREDENTIALS` (matching `modules/autopilot/runners.py:242-245`; local config can NEVER override credential scrubbing).
- **Safe PATH lookup:** Strip relative (`.`, `""`) and repo-inside directories from `PATH` before `shutil.which`.
- **Hard argv denylist:** Rejects `sudo`, `su`, `doas`, shell wrappers (`sh`, `bash`, `zsh`, `dash`, `cmd`, `powershell`, `pwsh`), `git push`, `--force`, `--no-verify`, `rm -rf`, `reset --hard`, and human-only escape flags.
- **Worker Reporting Protocol Footer:** Every background stream prompt automatically appends a compact footer injecting `CNS_CHAIN_ID`, `CNS_STREAM_ID`, `CNS_CHAIN_RECEIPT_PATH`, and the exact fenced ```` ```cns-followons ```` JSON schema (plus `cns followon add` CLI fallback) so workers reliably emit structured follow-ons.

---

## 6. Trampoline Lifecycle, OS Sidecar & `<= 5s` Global Kill-Switch

### Per-Stream States
`pending` → `launching` → `running` → (`completed` | `failed` | `blocked` | `awaiting_decision` | `cancelled` | `ready_for_handoff`)

### Chain States
`draft` → `approved` → `running` → (`completed` | `halted_blocked` | `awaiting_decision` | `cancelled` | `failed`)

### Pure-Stdlib Python Trampoline (Uniform Across `tick` and `watch`)
1. `cns chain tick` (holding `chain_lock`) checks the gate matrix, transitions stream `pending -> launching`, records `run_id`, and **releases `chain_lock`** BEFORE spawning worktree or trampoline (zero nested locks!).
2. `tick` spawns `[sys.executable, <epic.py>, "chain", "_run-stream", "--chain", <id>, "--stream", <sid>, "--run-id", <run_id>]` with `start_new_session=True` (POSIX) / `CREATE_NEW_PROCESS_GROUP` (Windows) and exits immediately.
3. The trampoline:
   - Acquires an exclusive non-blocking `fcntl.flock` on `.cns-local/chains/locks/<chain>_<stream>_<run>.pidlock` (held for its entire lifetime — kernel auto-releases on exit/crash/SIGKILL, making liveness checks 100% immune to OS PID reuse).
   - Writes `{pid, pgid, host, run_id, started_at}` to the stream state under a brief `chain_lock`.
   - Installs a `SIGTERM` handler that forwards `SIGTERM` → `SIGKILL` to the child runner process group.
   - Runs the CLI adapter with `stdin` prompt and `timeout_seconds`, streaming stdout/stderr to `0o600` log files.
   - On exit/timeout: atomically writes `0o600` `.cns-local/chains/receipts/<chain>/<stream>.exit.json` with `{exit_code, timed_out, duration_seconds, completed_at}` and harvests any runner follow-ons via `cns_followon.ingest_untrusted_runner_followons()`.
4. On subsequent `tick`/`watch` polls:
   - Probe `.pidlock` with a non-blocking `LOCK_EX | LOCK_NB` test (unlocked = process dead; still locked = genuinely alive).
   - If dead + `.exit.json` present with `exit_code == 0`: mark stream `completed`, emit `emit_sentinel_slug` (`status: READY`, `ci_verified_green: false`), and post a redacted summary (opaque if private) to `.cns-board/`.
   - If dead + non-zero exit / timeout / missing `.exit.json`: fail closed as `blocked` (or `failed`), emit `BLOCKED` sentinel, record a `bug` follow-on, and halt dependent streams if `halt_on_blocked: true`.

### `$0` Local OS Sidecar (`framework/cns_service.py`)
- Add `"chain"` as an **opt-in** periodic service (NOT in `DEFAULT_ONBOARD_SERVICES`):
  - **macOS (`launchd`):** `ai.swarmcns.chain.plist` with `StartInterval`, `KeepAlive: False`, and **`AbandonProcessGroup: True`** (critical so `launchd` does NOT kill detached trampolines when `tick` exits!).
  - **Linux (`systemd --user`):** `cns-chain.service` + `cns-chain.timer` (`Persistent=true`) with **`KillMode=process`** (critical so `systemd` does NOT kill the cgroup when `Type=oneshot` `tick` exits!).
  - **Windows (Task Scheduler):** `SwarmCNS-Chain` XML (`LeastPrivilege`).
- Command per tick: `cns chain tick --all --json` (`< 50ms` at `$0` when idle).
- `cns chain setup` warns clearly if an existing `chain` service targets a different `CNS_REPO_ROOT` or if a manifest uses `mode: chats`.

### `<= 5s` Cancel & Global Kill-Switch Propagation
- `cns chain cancel <chain_id>` snapshots active stream `{pid, pgid, host, pidlock_path}` under `chain_lock`, marks chain `cancelled`, **releases `chain_lock`**, verifies each target's `.pidlock` is held + `host == local_host` + non-self/parent PGID, sends `SIGTERM` to the PGID, waits up to `3.0s`, and sends `SIGKILL` (`<= 4.5s` worst-case; Windows `TerminateProcess` fallback).
- `framework/cns_board.trigger_kill_switch()` ALSO scans `.cns-local/chains/*.state.json` lock-free outside `board_lock` (mirroring `_collect_autopilot_journal_active_targets`) and terminates active chain trampoline PGIDs within `<= 5s` even if no sidecar tick is running!

---

## 7. CLI Surface (`cns chain`)

```sh
# 1. Plan & preview a chain (dry-run by default; prints canonical SHA-256)
cns chain plan --file examples/chains/two-wave-demo.json [--mode background|chats|notify_only] [--save]

# 2. Explicitly approve exact manifest SHA-256 (writes 0o600 .approved.json snapshot)
cns chain approve <chain_id> --confirm-sha <sha256_prefix>

# 3. Run one $0 tick, or 1-command digest-bound approve + start/watch
cns chain tick [--chain <chain_id> | --all] [--json]
cns chain start <chain_id> [--approve-sha <sha256_prefix>] [--watch]
cns chain watch <chain_id> [--interval 15] [--max-ticks 240]

# 4. Inspect status (single-orchestrator summary) or cancel immediately (<= 5s)
cns chain status [<chain_id>] [--json]
cns chain cancel <chain_id> [--reason "..."]

# 5. Opt-in 1-command OS sidecar setup ($0 while waiting)
cns chain setup [--dry-run | --apply] [--interval 30]
```
