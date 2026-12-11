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

## D-20261210-04 — Fold Unified Per-Task Model Router (IDE-29-B/IDE-31), Approved External Skill Catalog (IDE-23), Ecosystem Interop & Stale Cleanup into EOS v1.9.4 (EPIC_033_GOV)

- **date/time (ET):** 2026-12-10 22:33
- **by:** Project Owner
- **decision:** Expand EOS v1.9.4 (EPIC_033_GOV) and ship together as a single v1.9.4 release consolidating all 4 Crucible blueprints: (1) Stream Settings, Custom Prefixes, Skeptic Governance, Fast-Delete, IDE-33, IDE-34 (D-20261210-01..03); (2) Unified Optional Per-Task Model Router (framework/eos_llm_router.py, decoupled from IDE-28 Companion Node) with OpenRouter + 11 providers, ordered fallback chains with anti-escalation and MAX_TOKENS fail-loud, hard FinOps caps, SSRF/secret hardening, IDE-31 Autopilot Token-Burn Advisory touchpoints, 14-language Settings -> Models & AI UI, and Lean 4 #59 ModelRoutingBudgetGateMatrix.lean; (3) Approved External Skill Catalog Discovery & Human-Gated SHA-256 Admission (IDE-23) with Agent Skills spec frontmatter interop, companion-file trap scan, mandatory per-skill OSI license gate, and Lean 4 #60 ExternalSkillAdmissionGateMatrix.lean; (4) High-leverage ecosystem interop (Wave-2 transcript retry-loop parser parity for opencode/openhands/cline/roo/goose + EPIC_026_AUT closeout, evaluator-optimizer blueprint, $0 contextual recall chunk headers, pure-stdlib rubric grader, zero-trust .claude/agents persona importer, MCP 2025-06-18 complete ToolAnnotations/structuredContent & multi-MCP filesystem/git guardrail). Keep v1.10.0 cleanly focused on IDE-28, IDE-22, IDE-30-B, IDE-32, and commercial IDE-08.
- **verbatim:** Yeah, fold in the Crucible blueprints for sure. Ship together as 1.9.4.
- **rationale:** Shares one unified 4-tab Settings modal, one Lean 4 v4.14.0 formal verification pass (58 -> 60 modules), one 14-locale UI & 14-file docs/i18n sync, and one CI/Release cycle while clearing all small/medium OSS backlog items cleanly before v1.10.0.
- **supersedes:** []
- **standing:** true
- **source:** Round-2 Crucible synthesis & Project Owner approval (2026-12-10 22:33 ET).

## D-20261210-05 — Default External Skill Catalog Admission to Strict Human Approval (`allow_mandated_agent_constrained: false`)

- **date/time (ET):** 2026-12-10 22:33
- **by:** Project Owner
- **decision:** Default `allow_mandated_agent_constrained: false` on every catalog in `skills.trusted_catalogs` so the Human Owner strictly approves every external skill admission unless the Human Owner explicitly opts a specific catalog into mandated-agent constrained approval (and even when opted in, Mandated Agents may approve only `allow_constrained` under all 7 mechanical conditions — never `allow_direct`, never bypassing OSI license, 40-char SHA pin, trap-scan, or Constitution checks). Proved in Lean 4 #60 `ExternalSkillAdmissionGateMatrix.lean`.
- **verbatim:** On the skills, the human owner approves external skill admission unless you explicitly opt to catalog into mandated agent-constrained approval. Yes, I think that's a good policy.
- **rationale:** Guarantees fail-closed supply-chain security by default while preserving an explicit, auditable opt-in path for high-velocity orgs.
- **supersedes:** []
- **standing:** true
- **source:** IDE-23 Crucible & Project Owner approval (2026-12-10 22:33 ET).

## D-20261210-06 — Add `$0` Wake-on-Release (`card_freed` / `card_unblocked` + `wait-card` / `board watch --wake-on-release`) to EOS v1.9.4 (`EPIC_033_GOV/S1-03`)

- **date/time (ET):** 2026-12-10 22:40
- **by:** Project Owner
- **decision:** Add lightweight `$0`-token wake-on-release support to `EPIC_033_GOV/S1-03`: `epic.py release`, `epic.py reclaim`, and `done` transitions unblocking downstream `depends_on` cards append compact metadata-only `card_freed` / `card_unblocked` events to `.eos-board/events.jsonl` (strictly separated from human/coordinator unread directives so `board read --unread` and pre-push checks are never polluted, and respecting `PRIV-06` privacy boundaries), paired with `$0` `epic.py wait-card <ID>` and `epic.py board watch --wake-on-release` so waiting agents wake immediately when a card frees up without manual handoff messages or LLM polling.
- **verbatim:** Add wake on release.
- **rationale:** Closes the waiting-agent wake gap surfaced by community discussion on refused claims without adding LLM polling burn or directive noise.
- **supersedes:** []
- **standing:** true
- **source:** Project Owner directive (2026-12-10 22:40 ET).

## D-20261211-01 — Fold Distributed Remote CAS Leases, Approved-Base Validation Policy, Signed Build Provenance, GitHub-Issues/Fork Mode & Isolation/Plan-Gate/Digest Pack into EOS v1.9.4 (No External Orchestrator Interop Recipe)

- **date/time (ET):** 2026-12-11 04:00
- **by:** Project Owner
- **decision:** Hold Gate 6 release push and expand EOS v1.9.4 (`EPIC_033_GOV`) via Option C to fold in all four high-leverage capabilities + smaller isolation/ergonomics upgrades before shipping: (1) Optional Remote Git CAS Leases (`refs/eos/leases/<card>`, fencing tokens, TTL, renew, maintainer revoke, offline fallback, TLA+ `EOSRemoteCasLease.tla` [10 models / 20 configs], Lean 4 `#61` `RemoteCasLeaseGateMatrix.lean`); (2) Approved-Base Validation Policy in `framework/eos_proof.py` reading `protected_paths`, `holdout.paths`, and `pr_proof` rules from `merge-base(base, head)` and monotonically tightening against candidate config; (3) Signed Release Build Provenance (`actions/attest-build-provenance` pinned by 40-char SHA in `.github/workflows/publish-pypi.yml` + `gh attestation verify` docs); (4) GitHub-Issues-native turnkey flow (`eos gh work-issue <N> [--fork]`) + Outside-Contributor Fork Mode (per-contributor claim caps + upstream `examples/ci/eos-fork-coordinator.yml` Action + Lean 4 `#62` `ForkContributorClaimGateMatrix.lean`); (5) High-value smaller upgrades: opt-in digest-bound Plan-First Gate (`plan_gate`), network-denied reviewer sandbox preset (`eos sandbox reviewer`), standardized human-needed exit codes (`3`/`4`/`5`), and `$0` weekly maintainer digest / merged-PR lessons (`epic.py digest --weekly`); plus the `V19_CARD_SCHEMA` `public_ref` schema fix and explicit "never hand-write `_eos/EPIC.md` or `_eos/work/<ID>.md`" rules. Explicitly DO NOT ship an external Git-native agent orchestrator interop recipe or a Go binary rewrite. Re-run Gate 2 Cold `@verifier`, Gate 5 full verification, and Gate 6 ship after landing.
- **verbatim:** Decline an interop recipe with an external Git-native agent orchestrator and instead fold all four capabilities into EOS v1.9.4 (Option C).
- **rationale:** Closes EOS's last four architectural gaps (multi-machine remote CAS leases, approved-base PR policy pinning, SLSA build-provenance attestations, and turnkey GitHub Issues + contributor fork mode) in a single formally verified v1.9.4 milestone without giving free promotion to an unadopted competitor.
- **supersedes:** []
- **standing:** true
- **source:** Project Owner Option C directive (2026-12-11 03:59 ET).

## D-20261211-02 — Add Opt-In Spec/Feature-Selectable Pre-Ship `qa_gate:` Policy (Monotonic Escalation Only) to `S1-10`

- **date/time (ET):** 2026-12-11 04:12
- **by:** Project Owner
- **decision:** Include an opt-in pre-ship `qa_gate:` policy inside `S1-10` (`framework/eos_plan_gate.py`) alongside `plan_gate:` (both OFF by default globally). Support monotonic selective opt-in: even when `qa_gate.enabled: false` at the repo level, an individual spec or card can selectively require QA (via spec front-matter `qa_required: true` / `qa_planes: [visual, e2e, verifier]` or card tags `qa-required` / `visual-qa-required`). A spec or card may ONLY escalate QA rigor, never relax repo or Master Policy QA requirements. Bind each required QA plane receipt to `git HEAD` / surface tree-hash so post-QA edits mechanically invalidate only affected planes (exit code `4` until re-verified or explicitly overridden by a human with mandatory reason).
- **verbatim:** Yeah, add it as an optional policy. It can also, I think, be one that could also be selectively turned on when something is specified. What do you think? Even if it's not on, it could be turned on in a spec. Certain features have to be QA'd, not all, but certain.
- **rationale:** Gives teams zero-friction defaults on trivial work while guaranteeing mechanical, HEAD-pinned QA (Visual/E2E/Verifier) on features whose specs opt in — without honor-system drift.
- **supersedes:** []
- **standing:** true
- **source:** Project Owner directive (2026-12-11 04:11 ET).

## D-20261211-03 — Extend `qa_gate:` with Custom Repo QA Playbooks, Named Harnesses & Pluggable Domain QA Methodologies (e.g. Perf Speedup, Lean Proof Validity)

- **date/time (ET):** 2026-12-11 04:15
- **by:** Project Owner
- **decision:** Extend `qa_gate:` in `S1-10` (`framework/eos_plan_gate.py`) to support: (1) optional repo-owned QA Playbooks (`qa_gate.playbook_path`, auto-detecting `docs/QA_PLAYBOOK.md` or `eos/QA_PLAYBOOK.md`, binding QA receipts to `playbook_sha256` + `git HEAD`); (2) named QA harnesses (`qa_gate.harnesses`, e.g. Playwright, k6, custom suites, verified via receipt `harness_id` without blindly auto-executing untrusted scripts); and (3) pluggable domain-specific QA methodologies (`qa_methodologies`, e.g. `perf_speedup` hot-path profiling/speedup checks, `lean_proof_audit` anti-vacuity/`0 sorry`/`0 axiom` proof checks, `visual_qa`, `security_verifier`, or custom org methodologies) selectable globally, by surface/file pattern, or per-spec/per-card (monotonic escalation only).
- **verbatim:** Some organizations have their own QA playbooks. The QA policy could use one if it exists. That could be an optional thing that the repo owner can create. They may have specific harnesses that need to be used for QA. We also have a particular methodology, for example, that tests something for potential speedups. That could be rolled into the QA feature: test this to see if it could be sped up. We have a particular methodology, but there may be others depending on what it is. Another example is if it's a proof in Lean, check that it's really a good, valid proof, etc.
- **rationale:** Makes EOS's pre-ship QA gate genuinely universal across software, performance engineering, formal Lean 4 proofs, and custom org QA processes while preserving zero-trust safety and zero friction when unconfigured.
- **supersedes:** []
- **standing:** true
- **source:** Project Owner directives (2026-12-11 04:13–04:14 ET).

## D-20261211-04 — Promote `EPIC_033_GOV` to EOS `v1.10.0`, Shift Heavy-Duty Crucible to `v1.10.1`, Add 7 Optional Generic SDLC Personas (incl. Composable Researcher) & Control-Loop Hardening

- **date/time (ET):** 2026-12-11 05:52
- **by:** Project Owner
- **decision:** (1) Promote this epic (`EPIC_033_GOV`) from `v1.9.4` to minor release **EOS `v1.10.0`**, and shift the prior planned Heavy-Duty Crucible wave (`IDE-28`, `IDE-30-B`, `IDE-32` Phase 3) to **`v1.10.1`**. Hold Gate 6 release push/tag until Project Owner explicitly authorizes release. (2) Approve all 3 Crucible recommendations and build cards `S1-12`..`S1-14` + `S3-06`: 7 optional generic SDLC specialist personas (`codebase_mapper`, `requirements_analyst`, `solutions_architect`, `backlog_decomposer`, `backlog_curator`, `security_auditor`, plus composable `researcher` capability usable on-demand by ANY role within authorized `research_access: local_only | related_repos | web_and_apis` scope or as a standalone persona); fix pre-existing read-only persona containment (`SEC-01`..`SEC-05`) and `PRIV-06` overlap (`PRIV-01`); fail closed on unenabled card personas with `--enable-personas` on `blueprint apply`; wire Autopilot persona/model routing (`resolve_headless_worker_model_route`, `EOS_MODEL_*` env, `writer_model_family`, zero-diff audit support); bounded async `--kind consult` (`consult_wait_seconds: 0` default, `<= 60s` opt-in cap, `MAX_CONSULT_ROUNDS`, excluded from pause/poll/reflex ping-pong); fenced bounded `docs/REPO_MAP.md` auto-brief; optional Gherkin AC (`--ac-format gherkin` + `plan_gate.require_gherkin_ac` preserving 256-state Lean 4 #63); pure-stdlib `$0` `framework/eos_hygiene.py` (`epic.py backlog hygiene`); `product-onramp.yaml` blueprint; and full `1.9.4 -> 1.10.0` manifest/docs/i18n sync.
- **verbatim:** Promote this release to v1.10.0, shift the planned heavy-duty crucible round to v1.10.1, add a composable researcher capability usable by any role (plus optional persona), and build all recommended Crucible items while holding release until explicitly told to ship.
- **rationale:** The combined scope (Model Router, External Skill Catalogs, Remote CAS Leases, Approved-Base PR Proof + Signed Build Provenance, GitHub Issues + Fork Mode, Opt-In Plan/QA/Compliance/Human-Review Gates, Related Repos + Deps/OSV, PreToolUse Card Guard, Stream Enrichment + `--auto-link`, 7 Optional Generic SDLC Personas + Composable Research, Autopilot Persona/Model Routing, Bounded Consult, Gherkin AC, `$0` Backlog Hygiene, and 63 Lean 4 / 10 TLA+ models) warrants a flagship minor release `v1.10.0`, while keeping every new specialist role strictly opt-in and formally safe.
- **supersedes:** []
- **standing:** true
- **source:** Project Owner directive (2026-12-11 05:50 ET).

## D-20261211-05 — 3-Lens `v1.10.0` Framework Cohesion, Security & UX Crucible Rulings (`S1-16-01`..`S1-19-01`)

- **date/time (ET):** 2026-12-11 06:58
- **by:** Project Owner & Coordinator (3-Lens Crucible Synthesis)
- **decision:** Fold all resolved Round-2 Crucible findings from the Systems/Loop Architect, Defensive Security/Governance Red-Team, and Product/UX Progressive-Disclosure Reviewer directly into `EPIC_033_GOV` (`v1.10.0`) via 4 atomic cards (`S1-16-01`..`S1-19-01`): (1) **Security & Containment (`S1-16-01`):** pin `_is_trusted_builtin_doc` strictly to installed EOS package root; enforce `PRIV-06` + initial `status` clamp (`todo`/`blocked`) + expanded `_EXTRA_META_FORBIDDEN_KEYS` + fail-closed repo-local scanning across `cards`/`blueprints`/`teams`/`workflows` + built-in persona anti-shadowing + `HARD_MAX_WORKFLOW_EXPANSION_STEPS=200` + safe `_build_card_markdown`; add `is_safe_non_code_path` (removing `SECURITY.md` from `technical_writer.yaml`, rejecting `/_eos/` under generic `specs/**`, allowing safe non-code doc/research paths for `technical_writer`/`scientist`), close `release_card` committed diff + PR Proof `_has_ro` + Autopilot containment + `consult` fencing/clamping gaps; fix `eos_bulk.py` in-lock TOCTOU/symlink/governance checks; fix `eos_hygiene.py` `errors_count` + cross-epic dep handling; scope `eos_card_guard.py` test exemptions relative to `cwd` and mirror into `claude-eos`/`agent-plugin`. (2) **Loop Runtime, Human Seats & Autopilot (`S1-17-01`):** shield `awaiting:` cards (`human-gate` / `awaiting: human|owner`) from `ready_cards`, autonomous `claim_card`, and Autopilot dispatch; emit structured `loop_contract` front-matter + `epic.py loop evaluate <CARD> --passed|--stalled` (bounded DAG-acyclic next-iteration append & `on_stall` escalation); wire Autopilot to consume `cognitive_methodology_trigger["should_auto_spawn"]` & `loop_contract`, count live epic panels/breakthroughs/designs, enforce `ap_cfg["enabled"]`, fail closed to `"red"` budget zone when band unknown, filter string `recall_hints` for `exclude_private`, and fix broken `epic_path` hint; codify live human participant seats (`human` / `human:<handle>`, `human_role`, `turn_mode`) in Teams and Dialectical Panels. (3) **Workflow Ergonomics, CLI Shortcuts & MCP Parity (`S1-18-01`):** universal `topic` fallback + unknown-var warning across starter workflows, fix `iterative-refinement-loop` gate ordering, streamline `full-sdlc-delivery`, honor `card_id_prefix` in `blueprint`/`workflow apply`, add `--epic` to `workflow plan`, remove duplicate 102-line `workflow` block in `epic.py`, group `workflow list`, fix 3 phantom commands in `_EOS_CLI_EPILOG`, add `epic.py panel formats|plan|apply`, `epic.py methodology list|recommend`, `epic.py personas show|disable`, wire `persona`/`brief_guidance`/`ac_format`/`related`/`team`/`loop_contract` into `epic.py brief` (`include_user_homes=False` default), and add 6 read-only/dry-run MCP tools (`eos_workflows_list`, `eos_workflow_plan`, `eos_teams_list`, `eos_personas_catalog`, `eos_backlog_hygiene`, `eos_bulk_preview`) + extend `eos_new_card`. (4) **Docs, Plugins, Vocabulary, Assistant & Rule Budget (`S1-19-01`):** wire `/eos-panel` & `/eos-flow` into `/eos` menus + `.cursor-plugin/plugin.json`; add Building Blocks table to `docs/VOCABULARY.md`; fix 3 handbook factual bugs; sync exact counts (`12` personas, `4` teams, `3` workflows, `16` commands / `17` skills, `69` MCP tools) + explicit **lightweight core, 100% opt-in** framing across `README.md`, `QUICKSTART.md`, `CHANGELOG.md`, `EOS_ASSISTANT_KNOWLEDGE.md`, `$0` Chat Assistant, handbooks, and all 14 `docs/i18n/` files; restore `>= 4 KB` headroom in `instructions/EOS_AGENT_RULES.md`.
- **verbatim:** Run a crucible round on all of this new stuff to make sure it makes sense as a framework, can really be used in EOS, and will work, and put all the recommendations into the epic so that they all are implemented in this version.
- **rationale:** Eliminates every P0/P1 security, privacy, containment, human-gate auto-claim, prose-only loop, and UX seam uncovered across all 3 specialist lenses before shipping flagship `v1.10.0`.
- **supersedes:** []
- **standing:** true
- **source:** Project Owner directive & 3-Lens Crucible (2026-12-11 06:49–06:58 ET).
