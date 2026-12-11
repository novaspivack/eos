# EOS v1.9.4 — Stream Settings, Custom Prefixes, Skeptic Governance, Fast-Delete, Budget Reclaim & No Auto-Push — Decisions

Append-only. One entry per ruling, newest last: `## D-YYYYMMDD-NN — title`, then the seven fields below. Record a decision here before or with the chat reply that announces it. Never edit or remove an entry; to change one, append a new entry with `Supersedes: D-...` (`epic.py validate` checks this against git).

```markdown
## D-YYYYMMDD-NN — Short title that names the decision

- **date/time (ET):** YYYY-MM-DD HH:MM
- **by:** Project Owner | Orchestrator | <agent id>
- **decision:** What was decided, in full.
- **verbatim:** Project Owner's exact words, or `none recorded`.
- **rationale:** Why.
- **supersedes:** [] or D-YYYYMMDD-NN
- **source:** Where it came from (chat time, spec section, evidence file).
```

## D-20261210-01 — Approve Option A Full Governance & Ergonomics Patch Scope for EOS v1.9.4 (EPIC_033_GOV)

- **date/time (ET):** 2026-12-10 21:58
- **by:** Project Owner
- **decision:** Scope EOS v1.9.4 (EPIC_033_GOV) as Option A — Full Governance & Ergonomics Patch: IDE-35 (PRIV-06-safe custom stream card-ID prefixes + 12-surface bare-regex sweep, extensible Per-Stream Settings & 14-language Settings -> Streams UI, stream-scoped Skeptic governance, 3-tier --override-skeptic with honest non-forged provenance, human 1-click reversible Trash + 10s Undo, P0 agent-trash / L0 eos_local_streams.yaml / eos_proof.py security hardening), IDE-33 (Per-Card Budget Breach -> Raise -> Reclaim lifecycle & FinOps handbook), IDE-34 (No Auto-Push Policy Standard: push_on_release, RL-10, AutoPrGateMatrix.lean, eos guard), plus swapped private-stream i18n copy fix and Discussion #5 marker-bounded top-body auto-refresh. Hold implementation/launch until Project Owner finishes adding any additional patch cards.
- **verbatim:** Option A: full governance and ergonomics patch. I'm not ready to start the patch release. I may add more to it, so hold on drafting the stream, but you definitely can persist the approved Crucible decisions and get them ready. You can build out the Epic, but we're going to add more to it.
- **rationale:** Bundles all three cohesive governance/ergonomics items into one clean Lean-verified patch cycle while leaving v1.10.0 cleanly focused on the heavy architectural wave (IDE-22/23/28/29-B/30-B/31/32).
- **supersedes:** []
- **standing:** true
- **source:** 3-lens Adversarial Crucible & Project Owner approval (2026-12-10 21:58 ET).

## D-20261210-02 — Default Master Policy Skeptic Scope to `delivery_epics` with Non-Overridable Code-Touching Guard

- **date/time (ET):** 2026-12-10 21:58
- **by:** Project Owner
- **decision:** Set `skeptic.scope` default in `~/.eos/master_policy.yaml` inheritance to `delivery_epics` (keeping strict organizations able to opt into `scope: all`). Standing non-code streams (`inbox`, `crm`, `notes`, `ideas`, `watchlist`, and user-configured non-code custom/private streams) default to `skeptic_policy: skip_non_code`, while `epics` / `delivery_epic` streams default to `inherit`. Enforce a non-overridable mechanical `code_touching` guard so any card with non-empty code `owns_paths`, git diff outside the stream's `_eos/` directory, or belonging to a `delivery_epic` stream NEVER qualifies for stream-skip. Reject agent-writable card front-matter relaxation attributes (`tags`, `card_kind`); card tags may only escalate rigor.
- **verbatim:** Default recommended option is approved.
- **rationale:** Eliminates Skeptic QA friction on inbox/CRM/notes/non-code streams under a global `skeptic.auto_on_done: true` Master Policy while keeping ironclad, un-gameable verification on every engineering/code card.
- **supersedes:** []
- **standing:** true
- **source:** 3-lens Adversarial Crucible & Project Owner approval (2026-12-10 21:58 ET).

## D-20261210-03 — Allow Explicit Human `--override-skeptic` by Default with Mandatory Reason & Non-Forged Provenance

- **date/time (ET):** 2026-12-10 21:58
- **by:** Project Owner
- **decision:** Enforce a 3-tier authorization gate for `--override-skeptic` (and route legacy `--skip-skeptic` through the same gate) executed BEFORE mutating card status to `done`: (1) Explicit Human (interactive CLI or CSRF/Host-checked writable Dashboard) is allowed by default with a mandatory non-empty `--override-reason` unless `master_policy.yaml` sets `lock_even_for_human: true`; (2) Mandated Orchestrator Agent is DENIED by default and permitted only when all 4 mechanical proofs hold (`allow_mandated_orchestrator_override: true`, human-activated `mandates.yaml` `allow` rule for `action: skeptic_override` matching `leader_id`, orchestrator != card writer/holder, non-empty reason); (3) Normal Worker Agents and MCP clients are unconditionally DENIED (`deny_override_unauthorized`, never exposed on `eos_release`, added to `HUMAN_ONLY_ESCAPE_TOOLS`). Overrides NEVER forge `skeptic_by` or fake SHA certificates; they stamp honest flat provenance (`skeptic_override_by`, `skeptic_override_actor_kind`, `skeptic_override_reason`, `skeptic_override_at`), append to `.eos-local/flight_recorder.jsonl`, and render transparently in `eos_proof.py`.
- **verbatim:** Human option: human recommended is approved. Allow explicit human override.
- **rationale:** Preserves human sovereignty and quick recovery without weakening agent containment or fabricating cryptographic/verification certificates.
- **supersedes:** []
- **standing:** true
- **source:** 3-lens Adversarial Crucible & Project Owner approval (2026-12-10 21:58 ET).
