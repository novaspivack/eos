# 048_000_UXP — Master Orchestration: SwarmCNS v2.3.2 (Next-Batch Triage Audit, Reviewed-vs-Draft Working Notes, Dashboard What's New Banner & Experiments Platform Filter)

> **Epic ID:** `EPIC_048_UXP` · **Target Release:** `SwarmCNS v2.3.2`
> **Live State:** [_cns/STATE.md](_cns/STATE.md) · **Ledger:** [_cns/generated/LEDGER.md](_cns/generated/LEDGER.md)

## 1. Mission & Plain-English Summary

Ship a tight, high-impact **`v2.3.2`** operational UX & governance release closing real user requests and workflow friction:

1. **Unified Next-Batch Triage Audit (`cns next` / `cns backlog next` — `S48-01`):** One `$0` offline command (plus MCP `cns_next_batch`, Autopilot policy-tier classification, and Dashboard **Next Batch** panel) that scans the whole repo for everything needing management or ready to work next: quarantined external intake, fast-filed cards needing triage, open Follow-On Ledger items, completed epics/cards needing closeout, unreviewed draft notes / blocked / human-wait items, and ranked ready-to-work quick wins vs. larger planned epics. Fail-closed Lean 4 policy gate (`NextBatchPolicyGateMatrix.lean`, `#72`) guarantees Autopilot/Orchestrator never auto-executes quarantined intake or Tier-3 human decisions.
2. **Explicit `review_status` (`draft` vs `reviewed`) on Agent Working Notes & Cards (`S48-02`):** Stops downstream agents from mistaking unreviewed agent working notes for verified fact. Adds `review_status: draft | reviewed` (+ `reviewed_by`, `reviewed_at`), `cns new --draft`, `cns review <ID> --epic <E> --by <reviewer>` with self-review guard and automatic post-edit drift demotion (`reviewed -> draft`), `cns recall` `[DRAFT]`/`[REVIEWED]` surfacing + deterministic ranking preference + `--reviewed-only` filter, additive MCP fields (keeping `CORE_PROFILE_TOOLS = 20`), 14-locale Dashboard badges, and Lean 4 gate (`ReviewStatusGateMatrix.lean`, `#71`).
3. **Offline Dismissible Dashboard "What's New" Post-Upgrade Banner (`S48-03`):** Bundles structured `CNS_WHATS_NEW` metadata in `framework/cns_version.py` (shipped into every consuming repo on upgrade; zero network calls, never reads the consuming repo's `CHANGELOG.md`). Shows a slim, 14-locale RTL-safe top banner once per version upgrade (`localStorage` `cns_whats_new_dismissed_version`) with release highlights, clickable GitHub Release link, 1-click Dismiss, and Settings re-open trigger.
4. **Experiments Hardware Platform Column & Filter + `cns migrate` Rollback Docs (`S48-04`):** Adds hardware platform column & filter pill (hidden when unused) to Dashboard Experiments view across all 14 locales, syncs `modules/experiments/EXPERIMENTS_RULES.md`, and documents `cns migrate` dry-run/rollback (`git`) & legacy `EOS_*` key preservation in `docs/INSTALLATION.md` and `docs/FAQ.md`.
5. **Release Playbook Gates 0–5 (`S48-05`):** Synchronizes `v2.3.2` across all 13 manifests, `CHANGELOG.md`, `README.md`, `QUICKSTART.md`, 14 `docs/i18n/` files, `CNS_ASSISTANT_KNOWLEDGE.md`, `cns_control.py`, `docs/CLI_REFERENCE.md`, `docs/VERIFICATION.md`, and `specs/CNS_HOME.md`; passes Lean 4 (`72` modules, `0 sorry`), `pytest`, `check_cns_invariants.py`, Gate 5B Live Chrome Browser QA (`1440x900` + `390x844`), and Cold Cross-Model `@verifier` (`0 P0/0 P1/0 P2`).

## 2. Work Breakdown & DAG

| Card | Scope | Key Outputs | Depends On |
|---|---|---|---|
| `S48-01-01` | Unified Next-Batch Triage Audit (`cns next` / `cns backlog next`, Autopilot policy tiers, MCP, Lean 4 `#72`) | `framework/cns_backlog.py`, `formal/lean/CnsFormal/NextBatchPolicyGateMatrix.lean`, `tests/test_next_batch_audit_v232.py` | — |
| `S48-02-01` | Explicit `review_status` (`draft` vs `reviewed`) for working notes, cards & `cns recall` (Lean 4 `#71`) | `framework/cns_review.py`, `framework/cns_recall.py`, `formal/lean/CnsFormal/ReviewStatusGateMatrix.lean`, `tests/test_review_status_v232.py` | — |
| `S48-03-01` | Offline dismissible Dashboard "What's New" post-upgrade banner (`CNS_WHATS_NEW`, 14 locales + RTL) | `framework/cns_version.py`, `framework/cns_site.py`, `framework/site_assets/*` | — |
| `S48-04-01` | Dashboard Experiments hardware platform column/filter (14 locales), `EXPERIMENTS_RULES.md` & `cns migrate` rollback docs | `framework/site_assets/app.js`, `framework/site_assets/i18n/*.json`, `modules/experiments/EXPERIMENTS_RULES.md`, `docs/INSTALLATION.md`, `docs/FAQ.md`, `tests/test_dashboard_v232_ui.py` | — |
| `S48-05-01` | CLI/MCP/Lean hub integration, `v2.3.2` manifest/docs/14-lang `docs/i18n/`/Assistant sync & Gates 0–6 verification | `framework/epic.py`, `framework/cns_mcp.py`, `formal/lean/CnsFormal.lean`, manifests, docs, Gate 5B Browser QA, Cold `@verifier` | `S48-01-01`, `S48-02-01`, `S48-03-01`, `S48-04-01` |

## 3. Standing Invariants

- **Privacy (`PRIV-06`):** Zero private paths, private stream IDs, or personal workstation paths in tracked public files.
- **MCP Discipline:** Keep `CORE_PROFILE_TOOLS = 20` unchanged; additive `cns_next_batch` brings total MCP tools to `84` (all read-only / zero-network offline).
- **14-Locale UI Parity:** Every new Dashboard UI string must have native translations across all 14 locales in `framework/site_assets/i18n/*.json` and remain RTL-safe (`ar`, `he`).
- **Fail-Closed Formal Gates:** `ReviewStatusGateMatrix.lean` (`#71`) and `NextBatchPolicyGateMatrix.lean` (`#72`) compile with `0 sorry` and `0 axiom` under `lake build`.
