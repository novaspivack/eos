# Opt-In 3-Layer Upstream Ecosystem Drift Radar (CLIs, Protocols, APIs & Zero-Dep Connectors) — Decisions

Append-only. One entry per ruling, newest last: `## D-YYYYMMDD-NN — title`, then the seven fields below. Record a decision here before or with the chat reply that announces it. Never edit or remove an entry; to change one, append a new entry with `Supersedes: D-...` (`epic.py validate` checks this against git). The title names the decision (a date alone is not a title), and `decision` states it.

```markdown
## D-YYYYMMDD-NN — Short title that names the decision

- **date/time (ET):** YYYY-MM-DD HH:MM
- **by:** Project Owner | Orchestrator | <agent id>
- **decision:** What was decided, in full.
- **verbatim:** Project Owner's exact words, or `none recorded`.
- **rationale:** Why.
- **supersedes:** [] or D-YYYYMMDD-NN
- **amends:** [] or D-YYYYMMDD-NN (a partial correction; the earlier entry stays)
- **standing:** true when this is a freeze, an approved architecture, or a spending line that belongs under STANDING RULINGS OF PROJECT OWNER in STATE.md
- **reviewed_by_owner:** yes when Project Owner has explicitly accepted a delegated ruling that amends or supersedes a standing one
- **source:** Where it came from (chat time, spec section, evidence file).
```

Optional fields, written the same way: `amends`, `standing: true` (a freeze, an approved architecture, or a spending line) and `reviewed_by_owner: yes` (Project Owner has accepted a delegated change to a standing ruling). Before appending by hand, read the real last lines of the file and add after the final line; searching for the last `## D-` heading and inserting after its last matched field splits the previous entry and reads as an edit of a committed decision.

Open questions for a person are not entries here: put them on the card they block (`awaiting: owner` and a `question` line), where `STATE.md` shows them.


## D-20261216-01 — Lock EPIC_050_UWD Crucible Architecture, Security Boundaries, Lean 4 #78 & v2.5.0 Scope

- **date/time (ET):** 2026-12-16 15:35
- **by:** Orchestrator
- **decision:** Lock the 3-specialist Adversarial Crucible architecture for EPIC_050_UWD (SwarmCNS v2.5.0): (1) opt-in `cns/upstream_watch.yaml` (`enabled: false`, `remediation_mode: report_only` default) + gitignored `0o600` `.cns-local/upstream_state.json` + silent `checked_clean` zero-noise filter; (2) fail-closed `is_swarmcns_source_repo()` + hard `owned_adapters` consuming-repo guard blocking `cns/`/`eos/`/`framework/`/L0/protected/symlink targets, plus `upstream_watch.yaml` added to `PRESERVED_UNHASHED_EOS_FILES` and L0 immutable paths; (3) pinned-IP SSRF (`cns_webhooks._PinnedSSRFHTTPSHandler`), `OpenerDirector()` without proxy, `2 MiB` cap, Expat DOCTYPE/ENTITY-disabled Atom parsing, and forced `trust_tier="unverified_peer"` `<untrusted_upstream>` fencing; (4) Lean 4 `#78` `UpstreamDriftGateMatrix.lean` (8 bools / 256 states / 9 decisions / 9 `decide` theorems, `0 sorry`); (5) CLI `cns upstream init|check|ack|status|sweep`, read-only MCP `cns_upstream_status` keeping `core=20` (`43/43/2/20/84/86`), deduplicated `#1 Inbox` carding, and non-breaking `upstream_drift` summary in `cns next` (preserving 8-variant `NextBatchPolicyGateMatrix.lean`); (6) graduated `report_only | approve_pr | autopilot_patch` remediation bounded by `wait-human`, `mandates.yaml`, Layer 0.5, Autopilot v2, isolated worktree, `owns_paths`, and Draft PR only; (7) weekly isolated SHA-pinned Canary CI (`examples/ci/upstream-canary.yml` + `.github/workflows/upstream-canary.yml`) + dogfood `cns/upstream_watch.yaml` (`remediation_mode: approve_pr`); (8) 14-locale Dashboard Upstream Radar panel + new 47th Handbook (`UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md`) + full Gate 4/5/5B/6 `v2.5.0` release; (9) `BUG-01` Ubuntu CI flake fixes preserving `cns_doctor.py` fail-closed `/proc` security.
- **verbatim:** Expand and execute EPIC_050_UWD end-to-end (Adversarial Crucible -> implementation -> Lean 4 #78 + chaos fuzzers -> 14-locale Dashboard UI & docs/handbooks -> Cold Read-Only @verifier PASS 0 P0/P1/P2 -> Gate 5 + Gate 5B live QA -> Release Playbook Gate 6 shipping SwarmCNS v2.5.0)
- **rationale:** Resolves all security, spoofing, SSRF/XXE, solo-mode fencing, Inbox quarantine vs autopilot routing, Lean 4 compatibility, packaging isolation, and CI flake root causes upfront before implementation.
- **supersedes:** []
- **standing:** true
- **source:** Adversarial Crucible reports (board #4 crucible-sec, #5 crucible-eco, #6 crucible-core)
