# Background Services & Auto-Start Handbook (`macOS` · `Linux` · `Windows`)

Run EOS inbox watchers, `$0` Autopilot reflexes, the local Dashboard, and the loopback Streamable-HTTP MCP server automatically across user logins and wake-ups—without root/admin privileges or silent background installs. This handbook covers opt-in consent during onboarding, per-OS setup (`launchd`, `systemd --user`, Windows Task Scheduler), log inspection, sleep/reboot behavior, and the path to an Always-On Companion Node.

## Table of Contents

1. [Why Background Services & Strict Opt-In Consent](#why-background-services--strict-opt-in-consent)
2. [Supported User Services](#supported-user-services)
3. [Quick Start: Preview, Install, Status & Uninstall](#quick-start-preview-install-status--uninstall)
4. [Per-OS Setup & Verification](#per-os-setup--verification)
5. [Log Inspection & Troubleshooting](#log-inspection--troubleshooting)
6. [Sleep, Shutdown & Reboot Behavior Matrix](#sleep-shutdown--reboot-behavior-matrix)
7. [Always-On Companion Node Architecture (`v1.10.0`)](#always-on-companion-node-architecture-v1100)
8. [Related Documentation](#related-documentation)

---

## Why Background Services & Strict Opt-In Consent

EOS runs locally by default with zero persistent background processes. Enabling user-level background services is optional and helpful when you want:

- **Automatic email & inbox polling:** Periodically pull incoming messages and route verified Owner Email-to-CoS requests or quarantine untrusted drops into `#1 Inbox`.
- **Zero-cost reactive reflexes:** Run `$0` Watch-and-Act checks and card cron schedules automatically when cards unblock or wake-up timers expire.
- **Always-ready local UI & MCP endpoint:** Keep the loopback Dashboard and optional loopback HTTP MCP server running across reboots without opening a terminal tab first.

To protect user consent and CI environments, EOS enforces a strict opt-in policy:

- **Interactive onboarding defaults to `No` (`[y/N]`):** During interactive TTY `eos init`, EOS explains what background services do and what pauses when your machine sleeps, then asks before installing anything.
- **Non-interactive & CI runs never install silently:** Passing `--yes` or running without a TTY never installs OS services unless you explicitly pass `--install-services`.
- **Preview before writing:** Both `eos init --dry-run --install-services` and `eos service render` let you inspect every generated plist, unit, timer, or Task Scheduler XML before touching your home directory.

[↑ Back to Top](#table-of-contents)

---

## Supported User Services

EOS manages four user-scoped services, separating periodic one-shot watchers from genuine long-running servers so OS supervisors never enter respawn hot-loops:

| Service ID | Purpose | Execution Mode | Default Interval / Port |
| :--- | :--- | :--- | :--- |
| `watcher` | Poll configured inbox/email bridge (`intake watch-email --once`, or `--loop` when explicitly requested) | Periodic timer / `StartInterval` (default) | Every `60s` |
| `reflex` | Evaluate `$0` reactive Watch-and-Act rules and card schedules (`reflex tick`) | Periodic timer / `StartInterval` | Every `60s` |
| `dashboard` | Serve the local loopback EOS Dashboard (`site serve --writable`) | Long-running loop (`KeepAlive` / `Restart=on-failure`) | `127.0.0.1:8765` |
| `mcp_http` | Optional loopback Streamable-HTTP MCP server (`mcp serve --transport http`) | Long-running loop (`KeepAlive` / `Restart=on-failure`) | `127.0.0.1:8766` (`owner_readonly`) |

All generated configurations preserve your active Python/Conda/virtual-environment `PATH`, reject ephemeral `uv`/`pipx`/temp cache directories, refuse symlinks, and bind network services strictly to loopback addresses.

[↑ Back to Top](#table-of-contents)

---

## Quick Start: Preview, Install, Status & Uninstall

Always preview generated service files first, then install only the services you want:

```sh
# 1. Preview generated OS service definitions without writing files
python3 eos/epic.py service render

# 2. Install the default trio (watcher, reflex, dashboard) for your current user
python3 eos/epic.py service install

# 3. Check installed configs, runtime state, and log file paths
python3 eos/epic.py service status

# 4. Cleanly unload and remove all EOS-managed user service files
python3 eos/epic.py service uninstall
```

### Common Options

| Flag | Applies To | Description |
| :--- | :--- | :--- |
| `--os macos\|linux\|windows` | `render`, `install`, `status`, `uninstall` | Override target OS (defaults to host platform) |
| `--services watcher reflex dashboard mcp_http` | `render`, `install`, `status`, `uninstall` | Select a specific subset of services |
| `--interval <seconds>` | `render`, `install` | Polling interval in seconds (`15`–`86400`, default `60`) |
| `--port <port>` | `render`, `install` | Local Dashboard port (`1024`–`65535`, default `8765`) |
| `--mcp-port <port>` | `render`, `install` | Loopback HTTP MCP port (default `8766`) |
| `--mcp-profile <profile>` | `render`, `install` | HTTP MCP profile (`readonly`, `owner_readonly`, `inbox_only`, `cos`, `full`) |
| `--watcher-loop` | `render`, `install` | Run `watcher` as a persistent `--loop` daemon instead of a periodic timer |
| `--dry-run` | `install`, `uninstall` | Show exact files that would be written or removed without mutating disk |
| `--no-activate` | `install` | Write service config files without running `launchctl`/`systemctl`/`schtasks` |
| `--json` | All subcommands | Emit machine-readable JSON output |

[↑ Back to Top](#table-of-contents)

---

## Per-OS Setup & Verification

### macOS (`launchd` User LaunchAgents)

EOS writes non-root LaunchAgents under `~/Library/LaunchAgents/`:

- `dev.epicos.watcher.plist` (`StartInterval: 60`, `KeepAlive: false`)
- `dev.epicos.reflex.plist` (`StartInterval: 60`, `KeepAlive: false`)
- `dev.epicos.dashboard.plist` (`RunAtLoad: true`, `KeepAlive: {SuccessfulExit: false}`)
- `dev.epicos.mcp-http.plist` (optional; `RunAtLoad: true`, `KeepAlive: {SuccessfulExit: false}`)

Install, inspect, and unload manually via modern `launchctl`:

```sh
# Render macOS plists to inspect XML before installing
python3 eos/epic.py service render --os macos

# Install and activate via launchctl bootstrap gui/<uid>
python3 eos/epic.py service install --os macos

# Inspect a specific LaunchAgent in your GUI session
launchctl print "gui/$(id -u)/dev.epicos.watcher"

# Manually trigger one run immediately
launchctl kickstart -k "gui/$(id -u)/dev.epicos.reflex"
```

### Linux (`systemd --user` Units + Persistent Timers)

EOS writes non-root user units under `~/.config/systemd/user/` (or `$XDG_CONFIG_HOME/systemd/user/`):

- Periodic services (`eos-watcher.service` + `eos-watcher.timer`, `eos-reflex.service` + `eos-reflex.timer`) use `Type=oneshot` paired with `Persistent=true` timers so missed runs during sleep or power-off catch up immediately on boot/wake.
- Long-running servers (`eos-dashboard.service`, optional `eos-mcp-http.service`) use `Type=simple`, `Restart=on-failure`, and `RestartSec=5`.

```sh
# 1. Install systemd user units & timers
python3 eos/epic.py service install --os linux

# 2. Allow user services to run on headless Linux across logouts/reboots
loginctl enable-linger "$USER"

# 3. Inspect active timers and service status
systemctl --user list-timers 'eos-*'
systemctl --user status eos-watcher.service eos-dashboard.service
```

### Windows (Non-Admin Task Scheduler XML)

EOS renders standard Windows Task Scheduler v1.2 XML definitions (`EOS-Watcher.xml`, `EOS-Reflex.xml`, `EOS-Dashboard.xml`, `EOS-MCP-HTTP.xml`) with:

- `<LogonTrigger>` so tasks start when you sign in
- `<StartWhenAvailable>true</StartWhenAvailable>` so missed runs catch up after sleep or shutdown
- `<RunLevel>LeastPrivilege</RunLevel>` so zero administrator/UAC elevation is required

```powershell
# 1. Preview Windows Task Scheduler XML definitions
python eos/epic.py service render --os windows

# 2. Register tasks in the current user's Task Scheduler (\EOS\*)
python eos/epic.py service install --os windows

# 3. Verify registered tasks and trigger an immediate run if desired
schtasks /Query /TN "\EOS\EOS-Watcher" /FO LIST /V
schtasks /Run /TN "\EOS\EOS-Reflex"
```

[↑ Back to Top](#table-of-contents)

---

## Log Inspection & Troubleshooting

Every background service redirects stdout and stderr to gitignored local log files inside your repository under `.eos-local/logs/`:

| Service | Stdout Log | Stderr Log |
| :--- | :--- | :--- |
| `watcher` | `.eos-local/logs/watcher.out.log` | `.eos-local/logs/watcher.err.log` |
| `reflex` | `.eos-local/logs/reflex.out.log` | `.eos-local/logs/reflex.err.log` |
| `dashboard` | `.eos-local/logs/dashboard.out.log` | `.eos-local/logs/dashboard.err.log` |
| `mcp_http` | `.eos-local/logs/mcp_http.out.log` | `.eos-local/logs/mcp_http.err.log` |

Inspect recent logs or run `eos service status`:

```sh
# Check status and exact log file paths
python3 eos/epic.py service status

# Tail watcher and reflex logs
tail -n 50 .eos-local/logs/watcher.out.log .eos-local/logs/watcher.err.log
tail -n 50 .eos-local/logs/reflex.out.log .eos-local/logs/reflex.err.log
```

### Common Fixes

- **Watcher shows `bridge_configured=False`:** Run `eos intake init-local` first so `.eos-local/inbox_bridge.yaml` exists with `0o600` permissions.
- **Linux services stop after SSH logout:** Run `loginctl enable-linger "$USER"` so `systemd --user` stays alive across logouts.
- **Port conflict on Dashboard (`8765`) or MCP HTTP (`8766`):** Re-install with `--port 8775 --mcp-port 8776`.
- **Clean removal:** Always use `eos service uninstall` rather than deleting files manually so OS supervisors unload cleanly.

[↑ Back to Top](#table-of-contents)

---

## Sleep, Shutdown & Reboot Behavior Matrix

Laptops and personal workstations sleep and reboot. EOS separates **upstream durable queuing** from **local execution** so sleeping never drops incoming requests:

| Workload | While Laptop Is Asleep / Offline | On Wake / Reboot |
| :--- | :--- | :--- |
| **Inbound Email (Gmail / Cloudflare Email Routing)** | Queues safely upstream in your Gmail mailbox or GitHub `repository_dispatch` intake queue | `watcher` catches up in bounded chronological batches (`max_burst=25`), deduplicating via `.eos-local/owner_cos_dedup.json` |
| **GitHub Issues, PRs & Discussions** | Persisted durably on GitHub; CI workflows (`eos-intake-email.yml`, `eos-intake-web.yml`) still execute in GitHub Actions | `eos sync` / `watcher` pulls accumulated state cleanly |
| **Local `$0` Reflexes & Card Schedules** | Paused while CPU is suspended or powered off | `systemd` `Persistent=true`, `launchd` `StartInterval`, and Windows `StartWhenAvailable` run a catch-up tick immediately on wake/login |
| **Local Dashboard & Loopback MCP HTTP** | Unavailable to remote tunnels while host is asleep or off | Auto-restarted at login (`RunAtLoad` / `default.target` / `LogonTrigger`) |
| **In-Flight Local Agent Sessions** | Paused or interrupted if connection drops | Stale claims can be reclaimed cleanly with `eos reclaim` or `eos rewind` |

[↑ Back to Top](#table-of-contents)

---

## Always-On Companion Node Architecture (`v1.10.0`)

If you need `24/7` zero-sleep responsiveness (for instant mobile Owner Email-to-CoS replies, continuous remote MCP access over Cloudflare Tunnel, or uninterrupted Autopilot waves while your laptop is closed), run EOS on an **Always-On Companion Node**:

- **Recommended topology:** Run `eos service install --os linux --services watcher reflex dashboard mcp_http` on a dedicated always-on Mac mini, home server, or private VPS with `loginctl enable-linger "$USER"` enabled.
- **Zero-open-port remote access:** Keep `mcp_http` bound strictly to `127.0.0.1:8766` behind Cloudflare Tunnel + Cloudflare Access, using a `0o600` SHA-256 bearer token (`owner_readonly` or `cos`).
- **Planned `v1.10.0` evolution:** Upcoming `v1.10.0` Companion Node capabilities build directly on this `eos_service` foundation with multi-repo daemon multiplexing, signed heartbeats, and automated mobile wake/health digests.

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- [Community & Support Control Plane Handbook](COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md) — Owner Email-to-CoS, two-tier support intake, and outbound email rate fuses
- [Inbox Triage & Dual Email Bridge Handbook](INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) — Gmail + Cloudflare Email Worker setup and quarantined `#1 Inbox` workflows
- [Autopilot Safety Kernel, Reactive Reflexes & ACP Handbook](AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md) — `$0` reactive reflexes, `reflex tick`, and monotonic safety boundaries
- [Chief of Staff MCP Handbook](CHIEF_OF_STAFF_MCP_HANDBOOK.md) — Loopback Streamable-HTTP MCP setup, bearer token rotation, and Cloudflare Tunnel integration
- [EOS Security Model](../../SECURITY.md) — Symlink safety, `0o600` secret stores, and human-only escape walls
- [EOS User Guide](../USER_GUIDE.md) — Core repository workflow, card lifecycle, and verification commands

[↑ Back to Top](#table-of-contents)
