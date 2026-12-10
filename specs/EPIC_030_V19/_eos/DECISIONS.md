# EOS `v1.9.0` (`EPIC_030_V19`) — Decisions

Append-only. One entry per ruling, newest last: `## D-YYYYMMDD-NN — title`, then the required fields below.

## D-20261209-01 — Lock EOS v1.9.0 Scope, 100% Free AGPL-3.0 OSS, Zero New KNOWN_MODULES & Strict Non-Autopilot Zero-Tax Default

- **date/time (ET):** 2026-12-09 18:56
- **by:** Project Owner
- **decision:** Ship EOS `v1.9.0` (`EPIC_030_V19`, 19 strictly disjoint cards across Waves `1 -> 2A -> 2B -> 2C -> 3`, 100% Free / AGPL-3.0 OSS, pure Python 3.9+ stdlib + PyYAML, zero paid SDKs, zero mandatory API keys, zero dynamic `importlib`, zero new `KNOWN_MODULES` beyond `8`). Enforce strict Non-Autopilot Zero-Tax Default: normal EOS users who do not opt in see zero Autopilot pills, zero Autopilot menus, familiar `Audit & Rules` default tab, single-mode Repo Assistant chat, and zero CLI/Doctor/hook mandate noise. Keep Commercial Enterprise (`RDM-03`/`IDE-08`) and Hosted Cognitive Autopilot SaaS (`RDM-04`) strictly deferred, and defer visual flowchart editor, cross-org federated dispute arbitration, counterfactual optimizer, and AST hub-file merges to `v1.10.0`.
- **verbatim:** "All Project Owner decisions and Final Synthesis Crucible findings for EOS v1.9.0 (EPIC_030_V19 — 100% Free AGPL-3.0 OSS, pure Python 3.9+ stdlib + PyYAML, strict Non-Autopilot Zero-Tax default, Default EOS AI Constitution Layer 0.5, Commercial RDM-03/RDM-04 strictly deferred) are APPROVED and locked."
- **rationale:** Preserves zero-friction adoption for core EOS users while delivering defense-in-depth optional Autopilot, Governance, Community Support Control Plane, Multi-Repo Cross-Links, and Knowledge Factory in pure portable stdlib Python.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Final Synthesis Crucible Blueprint (`v190_crucible`) & User Launch Directive 2026-12-09.

## D-20261209-02 — Default EOS AI Constitution (`Layer 0.5`, Articles I–V) & Unconditional Agent Immutability

- **date/time (ET):** 2026-12-09 18:56
- **by:** Project Owner
- **decision:** Embed the Default EOS AI Constitution (`Layer 0.5`, Articles I–V, grounded in AI4G Prime Directives `PD1–PD5`, Constitutional AI, and *Logical Foundations for Ethical AI*, including an explicit Legal & Ethical Fair-Competition Clause) in `framework/eos_templates/constitution/EOS_AI_CONSTITUTION.md` and `eos_ai_constitution.yaml`. Load by default inside `load_effective_governance()`, evaluate actively in Policy Studio Critic, Dispute Evidence Packs, and Self-Improvement Reviews, allow human-only extensions via `eos/constitution.yaml` (preserved across `eos init --upgrade` and `verify-repo --strict`), and enforce unconditional immutability to all autonomous agents via `CONSTITUTIONAL_IMMUTABLE_PATHS` and `LAYER1_IMMUTABLE_PATH_PATTERNS`.
- **verbatim:** "Default EOS AI Constitution Layer 0.5 ... APPROVED and locked."
- **rationale:** Establishes a principled, non-preachy engineering ethical floor that guides Policy Studio critiques and self-improvement reviews without blocking bold product building or fair competition, while mathematically preventing self-weakening.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Final Synthesis Crucible Blueprint (`v190_crucible`).

## D-20261209-03 — Post-Verification Drift Invalidation, Formal Assurance & Causal Rollback Guarantees

- **date/time (ET):** 2026-12-09 18:56
- **by:** Project Owner
- **decision:** Any code, workflow, config, policy, or UI change added after `epic.py verify`, Cross-Seam Bug Hunt, or Cold Cross-Model `@verifier` PASS invalidates prior audit receipts and requires re-verification and fresh Cold `@verifier` PASS (`0 P0, 0 P1, 0 P2`) against final `HEAD`. Prove all 8 new `v1.9.0` finite gates in Lean 4 (`41 -> 49` zero-sorry `decide` modules), check 2 new orthogonal TLA+ models (`7 -> 9` / `18` configs: `EOSAutopilotSelfHealLoop` + `EOSPolicyEpochDecisionBlock`), add 8 `check_v190_*` AST ratchets + 5 lock-ordering registrations, and enforce unconditional 4-choke-point `DEC-*` blocking, human-only TOCTOU Causal Decision Rollback Saga (Human-Commit Guard, Diamond-Dependency Guard, non-destructive `main` revert branch), and unforgeable git-base `acceptance_sha256` proof checks.
- **verbatim:** "strictly enforcing D-20261209-03 post-verification drift invalidation"
- **rationale:** Prevents unverified late regressions and guarantees formally verified, causally reversible governance boundaries across CLI, MCP, Autopilot, Reflex, and Dashboard.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Final Synthesis Crucible Blueprint (`v190_crucible`) & `docs/RELEASE_PLAYBOOK.md`.

## D-20261209-04 — Explicit Approval Gate Before Flipping `support@epicos.dev` Live Routing Rule

- **date/time (ET):** 2026-12-09 18:56
- **by:** Project Owner
- **decision:** Complete all local code, Cloudflare Worker HMAC updates, multi-channel `v1.9.0` release, local `~/.eos` upgrade, and private tracker updates autonomously, but stop and ask explicit Project Owner approval before flipping the live `support@epicos.dev` Cloudflare Email Routing rule from disabled to enabled.
- **verbatim:** "ask explicit approval before flipping support@epicos.dev routing rule from disabled to enabled on Cloudflare."
- **rationale:** Respects external cloud infrastructure mutation approval boundaries while delivering turnkey ready-to-enable community support intake.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** User Launch Directive 2026-12-09.

## D-20261209-05 — Fold `IDE-21` Hybrid Dashboard Chat Into `EPIC_030_V19/S3-02` (Keep `IDE-22` Deferred Post-`v1.9.0`)

- **date/time (ET):** 2026-12-09 20:07
- **by:** Project Owner
- **decision:** Promote `IDE-21` (`specs/DEFERRED/EPIC_002_IDE/_eos/work/IDE-21.md` -> `status: moved`, `moved_to: EPIC_030_V19/S3-02`) directly into `S3-02` before Wave 3 verification: (1) `$0` explicit `/slash` fast-path + `local_slash_fast_path: true` default toggle in `eos_chat_store.py`, (2) deterministic pre-extractor passing advisory `candidate_intent` into `_build_relevant_context()` + `_SYSTEM_PROMPT`, (3) Regex Crucible hardening in `_local_grounded_chat()` (interrogative/negation guards, polite prefixes, explicit card precedence, honest fallback), and (4) honest 14-language Settings copy renaming `"Local Deterministic ($0, Offline)"` -> `"Built-In Commands Only ($0, No AI)"`. Keep `IDE-22` (optional macOS Apple Foundation Models) deferred for post-`v1.9.0` so `v1.9.0` stays 100% pure-stdlib cross-platform.
- **verbatim:** "OWNER ADD-ON FOR EPIC_030_V19 (v1.9.0) BEFORE VERIFICATION (S3-03/S3-04/S3-05): Project Owner wants to squeeze IDE-21 ... into v1.9.0 right now while S3-02 has not started yet!"
- **rationale:** Eliminates vague/brittle local chat UX and delivers an honest, fast `$0` `/slash` + lightweight LLM hybrid chat experience while `S3-02` already owns all touched chat/UI/i18n files.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Live `.eos-board/` directive `MSG-20261210-010700-2fa6f1` from `program-lead`.

## D-20261209-06 — Reallocate 5 Operational Add-Ons (`S3-02b..S3-02f` + `S3-02g`, Lean 4 `49->56`) Into `v1.9.0` & Approve Cloudflare Worker Deploy + `support@epicos.dev` Live Flip

- **date/time (ET):** 2026-12-09 21:25
- **by:** Project Owner
- **decision:** Move 5 operational capabilities forward from `EPIC_031_HRD` into `EPIC_030_V19` (`v1.9.0`) BEFORE `S3-03`/`S3-04`/`S3-05`: (1) `S3-02b` End-to-End Control Loops, Actor Authority & Multi-Swarm Routing (`eos_control_loops.py` + `ControlLoopAuthorityGateMatrix.lean`), (2) `S3-02c` Policy-Sandboxed `$0` Methodology & Local IDE/User Skill Router (`eos_methodologies.py` + `SkillPolicySandboxGateMatrix.lean`), (3) `S3-02d` (from `IDE-24`) Human-in-the-Loop Interactive Permission/Login Wait & Desktop-vs-Cloud Preflight (`eos_human_wait.py` + `HumanWaitGateMatrix.lean` + `CapabilityPreflightGateMatrix.lean`), (4) `S3-02e` (from `IDE-25`) Loopback Streamable-HTTP MCP (`eos_mcp_http.py` + `owner_readonly` profile + `McpHttpAuthGateMatrix.lean` + `cloudflare-tunnel-remote-mcp.md` + `export-snapshot --include-private` + `intake init-local`), (5) `S3-02f` (from `IDE-26`) Reversible Card Archive & Trash Bin (`eos_card_lifecycle.py` + `CardArchiveTrashGateMatrix.lean`), Proactive/Reply Outbound Email Engine & Authenticated Owner Email-to-CoS Loop (`eos_email_cos.py` + `OwnerEmailCosGateMatrix.lean`), and 1-command macOS `launchd` auto-start (`service install-launchd` / `watch-email --install-launchd`), unified via `S3-02g` (`49 -> 56` zero-sorry Lean 4 modules). Additionally, explicitly APPROVE `D-20261209-04` at Gate 6: deploy the upgraded `v1.9.0` Cloudflare Worker (`support_public_quarantined` + HMAC, forwarding `inbox@epicos.dev` to `nova+eos-inbox@novaspivack.com`), flip `support@epicos.dev` ON, and document `support@epicos.dev` in `README.md`/`SECURITY.md`. Commit re-trimmed `specs/EPIC_031_HRD/` (18 cards) and `IDE-23..IDE-28` cleanly on checkpoint.
- **verbatim:** "UNHOLD & CONFIRMED OWNER SCOPE REALLOCATION FOR EPIC_030_V19 (v1.9.0): Project Owner confirmed moving 5 operational add-on cards INTO EPIC_030_V19 BEFORE S3-03/S3-04/S3-05 (plus D-20261209-04 approval!)... Project Owner explicitly APPROVED deploying the upgraded v1.9.0 Cloudflare Worker ... and flipping support@epicos.dev ON + documenting support@epicos.dev in README.md/SECURITY.md at v1.9.0 Gate 6!"
- **rationale:** Ships a complete, end-to-end operational software factory in `v1.9.0` while focusing `EPIC_031_HRD` (`v1.9.1`) cleanly on deep hardening, shakeout, and Turnstile web contact form.
- **supersedes:** [D-20261209-04]
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** Live `.eos-board/` directives `MSG-20261210-022457-d299a4` and `MSG-20261210-022535-e16711` from `program-lead`.
