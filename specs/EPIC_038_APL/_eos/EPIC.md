---
id: EPIC_038_APL
title: "Autopilot, Panels, Teams & Workflows Live Test Lab, Circuit-Breaker Audit & UX Discovery"
status: complete
scope: "Build a single-repo shippable Autopilot/Panels/Teams/Workflows Test Lab (examples/advanced-test-lab/), run constrained deterministic and live trials across autonomy levels and research/engineering/panel/workflow/team suites, audit circuit breakers, periodic status reporting, multi-user/multi-chat/Swarm coordination, and discoverability (/eos-autopilot), and card prioritized patch vs follow-on improvements."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["execution state: see _eos/STATE.md and the cards in _eos/work/ (open work is not restated here)"]
created: "2026-12-12"
team: research_lab
---

# Autopilot, Panels, Teams & Workflows Live Test Lab, Circuit-Breaker Audit & UX Discovery — Charter

<!-- Front matter above is the EOS front-matter contract: `epic.py validate` checks it. status: active | complete | superseded | investigation-record. Keep `tracked_by` pointing at `_eos/STATE.md` (or card ids) while the epic has open work, so the work-tracking map never reports it as a dropped ball. Execution progress lives in the cards, not in `open_items`. -->

## Goal and north star

Prove EOS's autonomous execution and multi-role orchestration stack end-to-end by building a reproducible, shippable, single-repo Test Lab (`examples/advanced-test-lab/`, modeled after `examples/collision-lab/` with modular `--bench autopilot` and `--bench orchestration` profiles), executing constrained `$0` deterministic and budget-capped live LLM trials across all 7 suites (engineering/self-heal, theoretical research/breakthrough derivation, autonomy dials, circuit breakers/chaos/kill-switch, multi-user/multi-chat/Swarm coordination, Hybrid Dialectical Panels + 13 Personas + Methodologies, and 4 Composable Workflows + 5 Named Teams), and delivering an evidence-backed Audit & Remediation Backlog split cleanly into immediate patch fixes (`v1.10.x`) vs. next feature epic (`v1.11.0+`).

**Slated / Hold Until Owner Go:** Prepared and ready to operate on the board; do NOT claim or execute cards until the in-flight `v1.10.4` patch release (`EPIC_037_DDS`) finishes and the Project Owner explicitly authorizes starting `EPIC_038_APL`.

## Scope and non-goals

- In scope:
  - Shippable single-repo Test Lab under `examples/advanced-test-lab/` (`create_lab.py`, `run_lab.py`, `README.md`, `suites/autopilot/`, `suites/orchestration/`, `tests/test_advanced_test_lab.py`).
  - Empirical trials (`$0` deterministic across all 7 suites + constrained live trials with hard `--budget-cap-usd`, `--max-waves`, `--max-cards`, `--timeout` stopping conditions).
  - Forensic audits & concrete designs for: (a) Periodic Status Reports & durable *"What's the status?"* Status Record; (b) Missing circuit breakers, stuck-loop guards, and non-annoying Stop-and-Ask UX; (c) Multi-user (`eos_leases`), multi-chat concurrent Autopilot, and Antigravity `/swarm` vs. cross-IDE execution; (d) Discoverability, `/eos-autopilot` slash command, `README.md`/`QUICKSTART.md`/handbooks/Dashboard.
  - Prioritized patch-vs-epic triage and durable EOS carding of every discovered defect and enhancement (`S3-01`), plus shippable lab docs sync & Cold `@verifier` gate (`S4-01`).
- Not in scope:
  - Modifying production `framework/` or `modules/autopilot/` runtime logic during `EPIC_038_APL` itself (all code fixes/features discovered are triaged and carded for either a scoped `v1.10.x` patch or a dedicated follow-on epic once the Project Owner reviews `S3-01`).
  - Unbounded or uncapped live LLM runs.
- Interface with other epics:
  - Disjoint from in-flight `EPIC_037_DDS` (`v1.10.4`); exercises `product_designer`, `design_studio`, and `design-to-delivery` added by `EPIC_037_DDS` inside Bench B (`EPIC_006_PNL`, `EPIC_007_WFT`).

## Standing rules

- Follow `AGENTS.md`, `docs/DOCS_STYLE_GUIDE.md`, `docs/RELEASE_PLAYBOOK.md` (Gates 1–4 before closing), and `framework/footers/portable.md`.
- **DO NOT START UNTIL AUTHORIZED:** Keep all cards `todo` until the Project Owner gives the go-ahead after `v1.10.4` ships.
- **Hard Stopping Conditions Mandatory:** Every live LLM trial MUST declare explicit `--budget-cap-usd`, `--max-waves`, `--max-cards`, and `--timeout` bounds before launch.
- **Public-Safe Universal Fixtures (`repo_posture: public`):** Zero secrets, real user identities, or external-project data anywhere in `examples/advanced-test-lab/` or `specs/EPIC_038_APL/`; verify via `epic.py audit-public`.
- **No Unpushed-Work Silences & No Auto-Push (`push_policy: no_push`):** Create scoped local commits; never `git push` unless explicitly authorized.

## Specs

- `038_000_APL` — [Master Orchestration](../038_000_APL_MASTER_ORCHESTRATION.md)
- `038_001_APL` — [Autopilot & Orchestration Test Lab Architecture and Constrained Trial Methodology](../038_001_APL_AUTOPILOT_AND_ORCHESTRATION_TEST_LAB.md)
- `038_002_APL` — [Circuit Breakers, Periodic Status Reporting, Multi-User/Swarm Coordination & Discoverability Audit](../038_002_APL_BREAKERS_REPORTING_COORDINATION_AND_UX_AUDIT.md)

## Where things live

Each kind of information has one home: decisions in `DECISIONS.md`, work in `work/<ID>.md` cards, stages, gates and fixed times in `PLAN.md`, live state in `STATE.md`, history in `LOG/`, the index and dependency graph in `generated/`. Experimental and in-progress work stays in this epic's cards and `evidence/`; papers, public repos and anything else public receive only finished results, never epic ids, card ids or process notes (follow the project disclosure policy). See `README.md` in this folder.
