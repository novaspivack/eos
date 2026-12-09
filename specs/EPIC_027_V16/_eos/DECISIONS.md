# EOS `v1.6.0` (`EPIC_027_V16`) — Decisions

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

## D-20261209-01 — EOS v1.6.0 Scope, Epic Boundary, Dual Bake-Off/OTLP, Wave-2 Presets & Dev-Only pytest-xdist

- **date/time (ET):** 2026-12-09 08:39
- **by:** Project Owner
- **decision:** Authorize minor release **EOS `v1.6.0`** executed as a single cohesive 3-wave epic **`EPIC_027_V16`** (`13` cards, `S1-01`..`S3-03`) under 100% Free / AGPL-3.0 OSS with zero new runtime dependencies: (1) re-target `EPIC_026_AUT` Part B (`modules/autopilot/`) cleanly to **`v1.7.0`** in `specs/EOS_HOME.md`; (2) ship **both** `eos bakeoff compare` and lean single-card `eos bakeoff run`, AND **both** opt-in Antigravity OTLP JSONL file ingestion and opt-in `127.0.0.1` `eos usage otlp-listen` (both OFF by default, per-boot `0o600` bearer token, strict metric-only projection); (3) ship native `--client`/`--target` presets and `eos_trust.py` supply-chain trap rules for **`zed`**, **`goose`**, and **`amp`**, plus lean integration recipes for Factory, Jules, Repomix, DeepWiki, and LangGraph; (4) add dev-only `pytest-xdist>=3.6.0,<4` to `requirements-dev.txt` and run `python -m pytest -q -n auto --dist loadfile` in `.github/workflows/ci.yml` inside Wave 1 card `S1-05` alongside deferred `v1.5.2` 40-char SHA pinning and `sha256sum` verification; and (5) ship wheel-packaged `framework/eos_sim.py` (`epic.py sim-lab`), Skeptic consumer-E2E anti-spoofing, 5 new Lean 4 `decide` modules (`26 -> 31`), 14-language RTL Dashboard UI, and full `docs/RELEASE_PLAYBOOK.md` Gates 0–6 release verification.
- **verbatim:** `All 5 Project Owner decisions are APPROVED and locked (minor release v1.6.0, single 3-wave epic EPIC_027_V16 with EPIC_026_AUT Part B -> v1.7.0, dual eos bakeoff compare+run & dual opt-in OTLP JSONL+loopback receiver, native zed/goose/amp presets + eos_trust trap rules, and dev-only pytest-xdist in requirements-dev.txt + ci.yml inside S1-05).`
- **rationale:** Delivers maximum engineering and community impact for `v1.6.0` with strictly zero runtime dependency creep, clean separation before `v1.7.0` multi-card autopilot, and ~4x faster macOS CI wall-clock time.
- **supersedes:** []
- **amends:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Project Owner `/swarm` launch approval (`2026-12-09 08:39 ET`).

## D-20261209-02 — Roll High-Leverage AI Software Factory Capabilities Into v1.6.0 Wave 2

- **date/time (ET):** 2026-12-09 09:00
- **by:** Project Owner
- **decision:** Fold three zero-dependency AI Software Factory upgrades cleanly into `EPIC_027_V16` Wave 2 (`v1.6.0`): (1) **Holdout Verification Scenarios** (`S2-01` — read-only `holdout.paths` protected from coding workers + `epic.py verify --holdout` + Skeptic enforcement preventing reward-hacking on milestone/holdout-gated cards); (2) **Typed Factory Agent Personas** (`S2-01` — optional `personas:` config in `eos_repo_config.yaml` with `role: spec|coder|verifier` and mechanically enforced `can_edit_code: false` guard on `claim` and PR proof checks); and (3) **Discord-Style Live `#epic` Factory Room UX over `.eos-board/`** (`S2-05` — `#all` + per-epic channel switcher, `@agent` mention chips, inline clickable card pills, and live writable composer with `<untrusted_peer_meta>` fencing across all 14 UI locales + RTL) plus **`examples/integrations/alook-and-discord-factory.md`** (`S2-03`) and AI Software Factory Control Plane positioning in `v1.6.0` docs (`S3-02`). Full multi-card autonomous daemon/watchdog (`modules/autopilot/`) remains in `v1.7.0`.
- **verbatim:** `A lot of people are talking about software factories, and I think we are actually a software factory tool. We should look at what software factories do and see if there's anything else that we should do so that we can be the best software factory automation system there is. If you find anything that we can roll into the current release, roll it in.`
- **rationale:** Combines StrongDM-grade anti-reward-hacking holdout scenarios, Alook-style zero-relay `#epic` room collaboration, and mechanically enforced role personas with zero third-party deps and zero delay to `v1.6.0` Wave 2.
- **supersedes:** []
- **amends:** ["D-20261209-01"]
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Project Owner mid-run strategic review (`2026-12-09 08:58 ET`).
