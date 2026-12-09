---
id: EPIC_022_ONB
title: "10-Second Onboarding (uvx/eos init Repo X-Ray) & Shareable eos replay Animated Build Movies"
status: complete
scope: "Deliver 10-second zero-friction repo onboarding (`uvx epic-operating-system init` / `eos init` with IDE auto-detection, reversible marker-wrapped rules, secret-safe X-Ray starter epic, and loopback Dashboard launch) and shareable zero-CDN, XSS-safe, zero-PII animated build movies & SVG summary cards (`eos replay` CLI + Dashboard UI + 14-locale RTL i18n + Lean 4 safety matrices)."
supersedes: []
superseded_by: []
corrects: []
tracked_by: ["_eos/STATE.md"]
open_items: ["execution state: see _eos/STATE.md and the cards in _eos/work/ (open work is not restated here)"]
created: "2026-12-08"
---

# EPIC_022_ONB — 10-Second Onboarding (`uvx/eos init` Repo X-Ray) & Shareable `eos replay` Animated Build Movies — Charter

## Goal and north star

Deliver EOS's highest-leverage developer adoption and visual-proof loop targeting a post-`EPIC_020_GRD` release:
1. **10-Second Zero-Friction Onboarding (`uvx epic-operating-system init` / `eos init`):** Auto-detect local AI coding tools/IDEs, install repo-local `eos/` without writing ephemeral `uvx` cache paths, wire reversible `<!-- eos:start --> ... <!-- eos:end -->` rules safely, scan roadmaps/TODOs into a secret-redacted starter Subway Map epic (with `--dry-run` and non-TTY safety), and open the live Dashboard in seconds — while preserving 100% backward compatibility with `epic.py init --id ... --title ...`.
2. **Shareable Time-Lapse Build Movies & SVG Summary Cards (`eos replay`):** Compile Git commit timelines, card `## History` transitions, `verify-*.log` SHA-256 receipts, and anonymized coordination counters (never raw `.eos-board/` text or handles) into a single-file, zero-CDN, XSS-safe interactive HTML movie and a standalone SVG summary card verified by Lean 4 (`0 sorry`), AST/XSS ratchets, and 14-locale Dashboard i18n.

## Scope and non-goals

- **In scope:** `framework/eos_init.py`, `framework/eos_replay.py`, `framework/site_assets/replay.html`, CLI disambiguation in `framework/epic.py`, `eos_pkg/` packaging hygiene, `DOC-13` in `framework/eos_doctor.py`, Dashboard Replay modal & export endpoints (`framework/eos_site.py`, `framework/eos_control.py`, `framework/site_assets/{app.js,index.html,styles.css,i18n/*}`), 2 zero-`sorry` Lean 4 proof modules (`InitSafetyGateMatrix.lean`, `ReplayExportFilterMatrix.lean`), AST/XSS/secret ratchets, unit + chaos fuzz tests, and canonical + 8-language docs/playbooks sync.
- **Not in scope:** Commercial hosted replay galleries or org-wide portfolio onboarding (`IDE-08` remains deferred and open-core boundary remains undecided pending Project Owner ruling), adding external runtime dependencies beyond Python 3.10+ stdlib + `PyYAML`, headless browser/ffmpeg video rendering, or exporting raw `.eos-board/` messages, `OWNER_INBOX.md`, private streams, or dirty diffs.
- **Backlog provenance:** Derived from `specs/DEFERRED/EPIC_002_IDE/_eos/work/IDE-16.md` (`IDE-16` remains `status: deferred` until Project Owner promotes it).

## Standing rules

Follow `AGENTS.md` (Checklists A & B, All-Language Dashboard Localization Rule, `docs/DOCS_STYLE_GUIDE.md`, zero-dependency stdlib + PyYAML core), `framework/EOS_AGENT_RULES.md`, `022_000_ONB_MASTER_ORCHESTRATION.md`, and `022_001_ONB_CRUCIBLE_AND_SPEC.md`. Never leak private streams, `ops` PII, git author emails, raw `.eos-board/` messages, or local paths into `eos replay`; never clobber user rules outside `<!-- eos:start --> ... <!-- eos:end -->`; claim cards with `epic.py claim` before editing and verify with `epic.py verify`.

## Specs

- `022_000_ONB_MASTER_ORCHESTRATION.md` — Master orchestration, 5-pillar synthesis, cross-epic seams, wave plan, and open Project Owner decisions.
- `022_001_ONB_CRUCIBLE_AND_SPEC.md` — Full 4-lens Crucible and deep technical specification.

## Where things live

Each kind of information has one home: decisions in `DECISIONS.md`, work in `work/<ID>.md` cards, stages, gates and fixed times in `PLAN.md`, live state in `STATE.md`, history in `LOG/`, owner directives in `OWNER_INBOX.md`, and the generated index and dependency graph in `generated/`.
