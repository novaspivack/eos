# Background Services & Auto-Start Handbook (`macOS` · `Linux` · `Windows`)

Run SwarmCNS™ inbox watchers, `$0` Autopilot reflexes, `$0` background swarm chain pollers (`chain`), the local Dashboard, and the loopback Streamable-HTTP MCP server automatically across user logins and wake-ups—without root/admin privileges or silent background installs. This handbook serves both agent builders wanting hands-free local automation and operators configuring native OS service supervisors across macOS, Linux, and Windows.

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

### What It Is

SwarmCNS runs locally by default with **zero persistent background processes**. When you opt in, SwarmCNS's cross-platform user-service manager (`cns service`) generates and registers non-root background services native to your operating system: `launchd` LaunchAgents on macOS, `systemd --user` units and timers on Linux, and Task Scheduler XML tasks on Windows.

### What Problem It Solves

Opening terminal tabs manually after every reboot or laptop wake-up to keep your Dashboard alive, poll incoming support or Owner Chief of Staff emails, and evaluate local wake-up rules quickly becomes tedious. At the same time, silently dropping background daemons into a developer's home directory breaks trust and pollutes CI runners.

SwarmCNS solves both problems with **strict opt-in consent** and **clean separation of periodic vs. persistent workloads**:

- **Zero silent installs:** Interactive onboarding defaults to `No` (`[y/N]`), non-interactive or CI runs never install OS services unless `--install-services` is explicitly passed, and `cns service render` lets you preview every file before touching disk.
- **No supervisor respawn loops:** Periodic jobs (email intake polling and `$0` reactive reflexes) run as interval timers rather than fake loops, while genuine servers (the Dashboard and optional loopback HTTP MCP endpoint) run as supervised loopback services.
- **Strict host and symlink safety:** Generated service definitions preserve your active Python, Conda, or virtual-environment `PATH`, reject ephemeral `uv`/`pipx`/temp cache binaries, refuse symlinked directories or unit files, and bind network listeners strictly to loopback addresses.

### Who It Is For

- **Solo builders and maintainers** who want the local SwarmCNS Dashboard, email intake bridge, and `$0` reflexes ready immediately after logging in.
- **Away-from-desk founders** pairing background email watchers and loopback HTTP MCP behind a zero-open-port tunnel for mobile Owner Email-to-CoS access.
- **Always-on workstation operators** running SwarmCNS continuously on a Mac mini, Linux box, or private VPS.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Role / Scenario | Trigger | How SwarmCNS Background Services Help | Practical Outcome |
| :--- | :--- | :--- | :--- |
| **Maintainer Running Local Triage** | Reboots workstation or wakes laptop after travel | Runs `watcher` on a 60-second timer (`intake watch-email --once`) | Queued emails catch up in bounded chronological batches (`max_burst=25`) into `#1 Inbox` |
| **Builder Using `$0` Reactive Reflexes** | Cards unblock or scheduled timers expire overnight | Runs `reflex` every 60 seconds (`reflex tick`) | Evaluates Watch-and-Act rules locally at zero LLM token cost and wakes downstream work on wake |
| **Orchestrator Running Swarm Chains** | Multi-wave `cns chain` waits for upstream stream completion | Runs `chain` on a 30-second timer (`chain tick --all --json` via `cns chain setup`) | Launches ready downstream stream trampolines automatically while detached PGIDs survive tick exit |
| **Developer Preferring Browser Dashboard** | Starts workday and opens bookmarked `127.0.0.1:8765` | Keeps `dashboard` running via `RunAtLoad` / `default.target` / `LogonTrigger` | Dashboard is live immediately after login without keeping a dedicated terminal tab open |
| **Remote Founder Checking In From Mobile** | Sends an Owner Email-to-CoS query or connects via Cloudflare Tunnel | Runs `watcher` + optional `mcp_http` bound strictly to `127.0.0.1:8766` | Remote Chief of Staff queries and verified Owner emails flow safely with zero open firewall ports |
| **Headless Linux Server Operator** | Logs out of SSH after deploying SwarmCNS on a lab box | Installs `systemd --user` units and enables `loginctl enable-linger` | User services remain active across SSH disconnects and system reboots without root privileges |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

### Story: Opt-In Setup, Laptop Sleep Catch-Up, and Live Dashboard Verification

1. **Preview before touching disk:** You initialize a repository or inspect service definitions first using `cns service render` so you can verify exact Python interpreter paths, loopback binds, and unit file destinations.
2. **Opt-in install (`watcher`, `reflex`, `dashboard`):** You install the default three user services via `cns service install`. On macOS, SwarmCNS writes `ai.swarmcns.watcher.plist`, `ai.swarmcns.reflex.plist`, and `ai.swarmcns.dashboard.plist` into `~/Library/LaunchAgents/` and activates them with `launchctl`.
3. **Overnight sleep and clean wake catch-up:** Your laptop sleeps from midnight until 8:00 AM while two Owner Email-to-CoS questions and one support report arrive in Gmail and card `S2-04` unblocks after a dependency finishes. When you open the lid at 8:00 AM:
   - `watcher` fires immediately, fetches the queued messages in chronological order, deduplicates via `.cns-local/owner_cos_dedup.json`, routes the support item into quarantined `#1 Inbox` (`INB-*`), and processes the Owner directive.
   - `reflex` runs a catch-up tick and emits a board notification for the unblocked card.
   - `dashboard` is already serving on `http://127.0.0.1:8765`, showing the new `#1 Inbox` card, updated Board & Swarms feed, and verification status.
4. **Verify health and logs:** Running `cns service status` confirms all three services are active and prints exact paths under `.cns-local/logs/` for inspection.

```text
[eos service] watcher  : active (interval=60s) -> .cns-local/logs/watcher.out.log
[eos service] reflex   : active (interval=60s) -> .cns-local/logs/reflex.out.log
[eos service] dashboard: active (127.0.0.1:8765) -> .cns-local/logs/dashboard.out.log
```

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Preview Generated Service Configurations

Always render and inspect generated plists, systemd units, or Task Scheduler XML files before writing them to your home directory:

```sh
# Preview generated OS service definitions without writing files
python3 cns/epic.py service render
```

During initial repository setup, you can also preview what `cns init` would install:

```sh
# Preview onboarding including background service definitions without mutating disk
python3 cns/epic.py init --dry-run --install-services
```

### Step 2: Install Selected User Services

Install the default trio (`watcher`, `reflex`, `dashboard`) for your current user—or add `mcp_http` if you also want the loopback Streamable-HTTP MCP server:

```sh
# Install the default trio (watcher, reflex, dashboard) for your current user
python3 cns/epic.py service install

# Or add the $0 background chain watcher (`chain`) or loopback HTTP MCP (`mcp_http`)
python3 cns/epic.py chain setup --apply
python3 cns/epic.py service install --services watcher reflex chain dashboard mcp_http
```

If you are using interactive `cns init`, SwarmCNS explains what runs in the background and pauses when your machine sleeps, defaulting to `[y/N]` (`No`). Non-interactive `--yes` runs never install OS services unless `--install-services` is explicitly passed.

### Step 3: Verify Runtime State and Inspect Logs

Confirm that your OS supervisor loaded each service cleanly and inspect its stdout/stderr logs inside `.cns-local/logs/`:

```sh
# Check installed configs, runtime state, and log file paths
python3 cns/epic.py service status

# Tail watcher and reflex logs
tail -n 50 .cns-local/logs/watcher.out.log .cns-local/logs/watcher.err.log
tail -n 50 .cns-local/logs/reflex.out.log .cns-local/logs/reflex.err.log
```

### Step 4: Uninstall Cleanly When No Longer Needed

Always use `cns service uninstall` rather than deleting service files manually so your OS supervisor unloads running agents cleanly:

```sh
# Preview removal without touching disk
python3 cns/epic.py service uninstall --dry-run

# Cleanly unload and remove all EOS-managed user service files
python3 cns/epic.py service uninstall
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Strict Opt-In Consent & Safety Invariants

Enabling user-level background services is optional and helpful when you want automatic email and inbox polling, `$0` reactive Watch-and-Act checks, or an always-ready local UI and MCP endpoint. To protect user consent and CI environments, SwarmCNS enforces:

- **Interactive onboarding defaults to `No` (`[y/N]`):** During interactive TTY `cns init`, SwarmCNS explains what background services do and what pauses when your machine sleeps, then asks before installing anything.
- **Non-interactive & CI runs never install silently:** Passing `--yes` or running without a TTY never installs OS services unless you explicitly pass `--install-services`.
- **Preview before writing:** Both `cns init --dry-run --install-services` and `cns service render` let you inspect every generated plist, unit, timer, or Task Scheduler XML before touching your home directory.
- **Path, symlink, and loopback hardening:** All generated configurations preserve your active Python/Conda/virtual-environment `PATH`, reject ephemeral `uv`/`pipx`/temp cache directories, refuse symlinks on target directories and service files, and bind network services strictly to loopback addresses.

### Supported User Services & CLI Options

SwarmCNS manages five user-scoped services, separating periodic one-shot watchers from genuine long-running servers so OS supervisors never enter respawn hot-loops:

| Service ID | Purpose | Execution Mode | Default Interval / Port |
| :--- | :--- | :--- | :--- |
| `watcher` | Poll configured inbox/email bridge (`intake watch-email --once`, or `--loop` when explicitly requested) | Periodic timer / `StartInterval` (default) | Every `60s` |
| `reflex` | Evaluate `$0` reactive Watch-and-Act rules and card schedules (`reflex tick`) | Periodic timer / `StartInterval` | Every `60s` |
| `chain` | Poll approved Single-Orchestrator Swarm Chains (`chain tick --all --json`) with `AbandonProcessGroup: True` (macOS) / `KillMode=process` (Linux) so detached trampolines survive tick exit | Periodic timer / `StartInterval` | Every `30s` (`cns chain setup`) |
| `dashboard` | Serve the local loopback SwarmCNS Dashboard (`site serve --writable`) | Long-running loop (`KeepAlive` / `Restart=on-failure`) | `127.0.0.1:8765` |
| `mcp_http` | Optional loopback Streamable-HTTP MCP server (`mcp serve --transport http`) | Long-running loop (`KeepAlive` / `Restart=on-failure`) | `127.0.0.1:8766` (`owner_readonly`) |

#### Common Options (`cns service`)

| Flag | Applies To | Description |
| :--- | :--- | :--- |
| `--os macos\|linux\|windows` | `render`, `install`, `status`, `uninstall` | Override target OS (defaults to host platform) |
| `--services watcher reflex chain dashboard mcp_http` | `render`, `install`, `status`, `uninstall` | Select a specific subset of services |
| `--interval <seconds>` | `render`, `install` | Polling interval in seconds (`15`–`86400`, default `60`) |
| `--port <port>` | `render`, `install` | Local Dashboard port (`1024`–`65535`, default `8765`) |
| `--mcp-port <port>` | `render`, `install` | Loopback HTTP MCP port (default `8766`) |
| `--mcp-profile <profile>` | `render`, `install` | HTTP MCP profile (`readonly`, `owner_readonly`, `inbox_only`, `cos`, `full`) |
| `--watcher-loop` | `render`, `install` | Run `watcher` as a persistent `--loop` daemon instead of a periodic timer |
| `--dry-run` | `install`, `uninstall` | Show exact files that would be written or removed without mutating disk |
| `--no-activate` | `install` | Write service config files without running `launchctl`/`systemctl`/`schtasks` |
| `--json` | All subcommands | Emit machine-readable JSON output |

### Per-OS Setup & Verification

#### macOS (`launchd` User LaunchAgents)

SwarmCNS writes non-root LaunchAgents under `~/Library/LaunchAgents/`:

- `ai.swarmcns.watcher.plist` (`StartInterval: 60`, `KeepAlive: false`)
- `ai.swarmcns.reflex.plist` (`StartInterval: 60`, `KeepAlive: false`)
- `ai.swarmcns.chain.plist` (`StartInterval: 30`, `KeepAlive: false`, `AbandonProcessGroup: True` so detached stream trampolines survive short tick exits)
- `ai.swarmcns.dashboard.plist` (`RunAtLoad: true`, `KeepAlive: {SuccessfulExit: false}`)
- `ai.swarmcns.mcp-http.plist` (optional; `RunAtLoad: true`, `KeepAlive: {SuccessfulExit: false}`)

Install, inspect, and unload manually via modern `launchctl`:

```sh
# Render macOS plists to inspect XML before installing
python3 cns/epic.py service render --os macos

# Install and activate via launchctl bootstrap gui/<uid>
python3 cns/epic.py service install --os macos

# Inspect a specific LaunchAgent in your GUI session
launchctl print "gui/$(id -u)/ai.swarmcns.watcher"

# Manually trigger one run immediately
launchctl kickstart -k "gui/$(id -u)/ai.swarmcns.reflex"
```

#### Linux (`systemd --user` Units + Persistent Timers)

SwarmCNS writes non-root user units under `~/.config/systemd/user/` (or `$XDG_CONFIG_HOME/systemd/user/`):

- Periodic services (`cns-watcher.service` + `cns-watcher.timer`, `cns-reflex.service` + `cns-reflex.timer`, and `cns-chain.service` + `cns-chain.timer`) use `Type=oneshot` paired with `Persistent=true` timers so missed runs during sleep or power-off catch up immediately on boot/wake (`cns-chain.service` adds `KillMode=process` so detached stream trampolines outlive the `oneshot` tick).
- Long-running servers (`cns-dashboard.service`, optional `cns-mcp-http.service`) use `Type=simple`, `Restart=on-failure`, and `RestartSec=5`.

```sh
# 1. Install systemd user units & timers
python3 cns/epic.py service install --os linux

# 2. Allow user services to run on headless Linux across logouts/reboots
loginctl enable-linger "$USER"

# 3. Inspect active timers and service status
systemctl --user list-timers 'eos-*'
systemctl --user status eos-watcher.service eos-dashboard.service
```

#### Windows (Non-Admin Task Scheduler XML)

SwarmCNS renders standard Windows Task Scheduler v1.2 XML definitions (`SwarmCNS-Watcher.xml`, `SwarmCNS-Reflex.xml`, `SwarmCNS-Chain.xml`, `SwarmCNS-Dashboard.xml`, `SwarmCNS-MCP-HTTP.xml`) with:

- `<LogonTrigger>` so tasks start when you sign in
- `<StartWhenAvailable>true</StartWhenAvailable>` so missed runs catch up after sleep or shutdown
- `<RunLevel>LeastPrivilege</RunLevel>` so zero administrator/UAC elevation is required

```powershell
# 1. Preview Windows Task Scheduler XML definitions
python cns/epic.py service render --os windows

# 2. Register tasks in the current user's Task Scheduler (\SwarmCNS\*)
python cns/epic.py service install --os windows

# 3. Verify registered tasks and trigger an immediate run if desired
schtasks /Query /TN "\SwarmCNS\EOS-Watcher" /FO LIST /V
schtasks /Run /TN "\SwarmCNS\EOS-Reflex"
```

### Log Inspection & Troubleshooting

Every background service redirects stdout and stderr to gitignored local log files inside your repository under `.cns-local/logs/`:

| Service | Stdout Log | Stderr Log |
| :--- | :--- | :--- |
| `watcher` | `.cns-local/logs/watcher.out.log` | `.cns-local/logs/watcher.err.log` |
| `reflex` | `.cns-local/logs/reflex.out.log` | `.cns-local/logs/reflex.err.log` |
| `chain` | `.cns-local/logs/chain.out.log` | `.cns-local/logs/chain.err.log` |
| `dashboard` | `.cns-local/logs/dashboard.out.log` | `.cns-local/logs/dashboard.err.log` |
| `mcp_http` | `.cns-local/logs/mcp_http.out.log` | `.cns-local/logs/mcp_http.err.log` |

#### Common Fixes

- **Watcher shows `bridge_configured=False`:** Run `cns intake init-local` first so `.cns-local/inbox_bridge.yaml` exists with `0o600` permissions.
- **Linux services stop after SSH logout:** Run `loginctl enable-linger "$USER"` so `systemd --user` stays alive across logouts.
- **Port conflict on Dashboard (`8765`) or MCP HTTP (`8766`):** Re-install with `--port 8775 --mcp-port 8776`.
- **Clean removal:** Always use `cns service uninstall` rather than deleting files manually so OS supervisors unload cleanly.
- **Supervising `$0` wake-on-release watchers (`cns board watch --wake-on-release`, `cns wait-card`):** Run long-lived wake watchers inside a supervised `cns service` unit (`launchd` / `systemd --user`) so they survive terminal closure. Both `cns board watch --wake-on-release` and `cns wait-card` inspect the caller's worktree Git dir (`rebase-merge`, `rebase-apply`, `MERGE_HEAD`, `CHERRY_PICK_HEAD`, `BISECT_LOG`) before emitting exit `14` / `0`, holding wakeups automatically until an in-progress rebase, merge, or cherry-pick finishes (`--ignore-git-op` to override).

### Sleep, Shutdown & Reboot Behavior Matrix

Laptops and personal workstations sleep and reboot. SwarmCNS separates **upstream durable queuing** from **local execution** so sleeping never drops incoming requests:

| Workload | While Laptop Is Asleep / Offline | On Wake / Reboot |
| :--- | :--- | :--- |
| **Inbound Email (Gmail / Cloudflare Email Routing)** | Queues safely upstream in your Gmail mailbox or GitHub `repository_dispatch` intake queue | `watcher` catches up in bounded chronological batches (`max_burst=25`), deduplicating via `.cns-local/owner_cos_dedup.json` |
| **GitHub Issues, PRs & Discussions** | Persisted durably on GitHub; CI workflows (`cns-intake-email.yml`, `cns-intake-web.yml`) still execute in GitHub Actions | `cns sync` / `watcher` pulls accumulated state cleanly |
| **Local `$0` Reflexes & Card Schedules** | Paused while CPU is suspended or powered off | `systemd` `Persistent=true`, `launchd` `StartInterval`, and Windows `StartWhenAvailable` run a catch-up tick immediately on wake/login |
| **Local Dashboard & Loopback MCP HTTP** | Unavailable to remote tunnels while host is asleep or off | Auto-restarted at login (`RunAtLoad` / `default.target` / `LogonTrigger`) |
| **In-Flight Local Agent Sessions** | Paused or interrupted if connection drops | Stale claims can be reclaimed cleanly with `cns reclaim` or `cns rewind` |

### Always-On Companion Node Architecture (`v1.10.0`)

If you need `24/7` zero-sleep responsiveness (for instant mobile Owner Email-to-CoS replies, continuous remote MCP access over Cloudflare Tunnel, or uninterrupted Autopilot waves while your laptop is closed), run SwarmCNS on an **Always-On Companion Node**:

- **Recommended topology:** Run `cns service install --os linux --services watcher reflex dashboard mcp_http` on a dedicated always-on Mac mini, home server, or private VPS with `loginctl enable-linger "$USER"` enabled.
- **Zero-open-port remote access:** Keep `mcp_http` bound strictly to `127.0.0.1:8766` behind Cloudflare Tunnel + Cloudflare Access, using a `0o600` SHA-256 bearer token (`owner_readonly` or `cos`).
- **Planned `v1.10.0` evolution:** Upcoming `v1.10.0` Companion Node capabilities build directly on this `cns_service` foundation with multi-repo daemon multiplexing, signed heartbeats, and automated mobile wake/health digests.

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- [Community & Support Control Plane Handbook](COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md) — Owner Email-to-CoS, two-tier support intake, and outbound email rate fuses
- [Inbox Triage & Dual Email Bridge Handbook](INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) — Gmail + Cloudflare Email Worker setup and quarantined `#1 Inbox` workflows
- [Autopilot Safety Kernel, Reactive Reflexes & ACP Handbook](AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md) — `$0` reactive reflexes, `reflex tick`, and monotonic safety boundaries
- [Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md) — Loopback Streamable-HTTP MCP setup, bearer token rotation, and Cloudflare Tunnel integration
- [SwarmCNS Security Model](../../SECURITY.md) — Symlink safety, `0o600` secret stores, and human-only escape walls
- [SwarmCNS User Guide](../USER_GUIDE.md) — Core repository workflow, card lifecycle, and verification commands

[↑ Back to Top](#table-of-contents)
