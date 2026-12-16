# SwarmCNS™ — Frequently Asked Questions (FAQ)

Practical, code-grounded answers to the 112 most common questions about **SwarmCNS** — **the agentic nervous system**, a breakthrough cross-platform coordination layer for AI agents and swarms — covering `v2.5.0` **Opt-In Zero-Noise Upstream Ecosystem Drift Radar (`cns upstream init|check|ack|status|sweep`), Graduated Auto-Maintenance (`report_only` / `approve_pr` / `autopilot_patch`), Weekly Isolated Live-SDK Canary CI (`langgraph` / `crewai` / `google-adk` / `openai-agents`), Lean 4 `#78` (`UpstreamDriftGateMatrix.lean`, `256` states), `86` MCP tools (`43/43/2/20/84/86` adding `cns_upstream_status`), and 14-Locale Dashboard Radar UI (`2,712` UI keys)**, `v2.3.3` **Utility-Confirmed Hebbian GraphRAG Traversal Hardening (`evaluate_hebbian_signal_gate` Lean 4 `#73`, 15m follow-up open & release citation confirmation, anchor-only co-activation)**, `v2.3.2` **Unified Next-Batch Triage Audit (`cns next`), Reviewed-vs-Draft Working Notes (`cns review`, `cns recall --reviewed-only`), Dashboard What's New Post-Upgrade Banner & Experiments Hardware Filter**, `v2.3.1` **Idle/Planned vs. Running Operational Clarity, Mechanical Interactive-Chat Follow-On Harvester (`Stop` hook + `<50ms` `PreInvocation` sweeper + `cns release --followon`), and `v2.3.0` Single-Orchestrator Background Swarm Chains (`cns chain`), Durable Structured Follow-On Ledger (`cns followon`) across Chat ↔ 14-locale Dashboard ↔ Autopilot v2, `5` Non-Engineering Vertical Starter Blueprints (`24` blueprints total), Local-Only Strategy Digest (`cns digest --strategy`), and `84` MCP tools (`41/41/2/20/82/84`)**, `v1.10.0` **lightweight core by default + 100% opt-in 4-Layer Stack (`13` Specialist Personas with read-only containment & `product-onramp`, `5` Named Agent Teams with human participant seats, Hybrid Dialectical Panels `/cns-panel` & `8`-strategy Breakthrough Discovery, and Composable & Bounded-Recursive Workflows `/cns-flow` + `loop evaluate`), `PreToolUse` `cns_card_guard.py` + `stream_settings.<stream>.enrichment` + `$0` `--auto-link`, opt-in symmetric `plan_gate` & `qa_gate` (exit codes `3/4/5`), Remote Git CAS Leases (`epic.py lease`), Approved-Base Monotonic PR Proof + SLSA Build Provenance, GitHub Issues `gh work-issue` & Outside-Contributor Fork Mode (`--fork`), read-only `sandbox reviewer`, `$0` `backlog hygiene`, dry-run `bulk` ops, `$0` `digest`, `related_repos` & offline-first `deps check`, Autopilot persona/model/methodology routing & bounded `--kind consult`, optional Gherkin AC, optional per-task Model Routing (`cns models` + OpenRouter), opt-in External Skill Catalogs, `$0` `wait-card` / `--wake-on-release`, budget-reclaim lifecycle, standardized 3-tier `push_policy` (`no_push` default) + `RL-10`, reversible fast-delete Trash (`Undo`), and MCP `2025-06-18` (`core` 20-tool default and creator-scoped `cns_intake_resolve` + `cns_autopilot_report`, `ToolAnnotations` + `structuredContent`)**, alongside posture-aware privacy (`repo_posture`, `PRIV-06` Confidential-Split, `cns audit-public`, fast-path `cns new --private --auto-id`), `47` operational handbooks, `cns guard` & `/freeze`, Always-On Auto-Sentinels, cross-platform `cns service`, Cloudflare Turnstile Contact Form, `garrytan/gstack` MIT interop, Non-Autopilot Zero-Tax defaults, the Default SwarmCNS AI Constitution (`Layer 0.5`), 3-Choice Policy Studio (`cns/mandates.yaml`, 8 dials, Shadow mode), Autopilot v2 (`3A–3D` self-healing & guarded Auto-PR), Causal Decision Rollback (`DEC-*`), Two-Tier Community & Support Control Plane (`support@swarmcns.ai` + `PRIV-05` + loopback HTTP MCP `owner_readonly`), Git-Native Knowledge Factory (`KFL`/`DEC` + `O(N)` GraphRAG `cns recall` + Cross-Repo Links), `wait-human` gates, reversible Archive/Trash, quarantined `#1 Inbox` & Dual Email Bridge, Doctor `DOC-01`..`DOC-21`, customizable Release Playbooks, `/cns-design`, `/cns-govern` & `/cns-autopilot`, Hot-Path Speedup, Eval Gates, Expand-Contract Migrations & SRE Ops, `ready --score`, Merge Confidence, `cns_factory.yaml`, Google Workspace Gemini & `--client gemini-cli`, collisions, crash and retry-loop recovery, conversation forking safety, Layer-1 safety kernel (`<= 5s` kill-switch, `$0` reflexes, `cns skills`, `cns acp serve`), mechanical `wake_on:` triggers, role-stack bake-offs, Holdout Scenarios, live `#epic` Factory Rooms, `$0` Sim-Lab, native Git worktrees, `cns rewind`, `cns top --portfolio`, empirical FinOps v2, PR Proof Packets, 10-second onboarding, `cns replay`, Cross-Model verification, privacy guardrails, Chief of Staff MCP agents & `cns://` resources, 14-language RTL Dashboard, webhooks, IDE plugins (`17` slash commands / `18` `Apache-2.0` skills), tracker/GitHub sync, cost, and licensing. Written for both new evaluators and experienced operators running multi-agent swarms.

## Table of Contents

- **[Swarms, Metaswarms & Collisions](#swarms-metaswarms--collisions)**
  1. [How does SwarmCNS guarantee that agents don't collide or overwrite each other's work?](#1-how-does-swarmcns-guarantee-that-agents-dont-collide-or-overwrite-each-others-work)
  2. [If I run two chats (or two different AI tools) on my own computer on the same epic, do I need to invite myself?](#2-if-i-run-two-chats-or-two-different-ai-tools-on-my-own-computer-on-the-same-epic-do-i-need-to-invite-myself)
  3. [How does coordination work across two of my own devices vs. with other people?](#3-how-does-coordination-work-across-two-of-my-own-devices-vs-with-other-people)
  4. [Is the invite system strictly required if teammates already share GitHub access to the same repo?](#4-is-the-invite-system-strictly-required-if-teammates-already-share-github-access-to-the-same-repo)
  5. [What happens if someone's laptop goes down or an agent crashes mid-task? Does it block the whole swarm?](#5-what-happens-if-someones-laptop-goes-down-or-an-agent-crashes-mid-task-does-it-block-the-whole-swarm)
  6. [Can another agent work on the same files while a card is claimed or stalled?](#6-can-another-agent-work-on-the-same-files-while-a-card-is-claimed-or-stalled)
  7. [How is a Metaswarm different from a single-app Swarm or Teamwork mode?](#7-how-is-a-metaswarm-different-from-a-single-app-swarm-or-teamwork-mode)
- **[Security, Zero-Trust & Joining Someone Else's Swarm](#security-zero-trust--joining-someone-elses-swarm)**
  8. [How safe is it to join someone else's swarm, and how can I verify a repo before trusting it?](#8-how-safe-is-it-to-join-someone-elses-swarm-and-how-can-i-verify-a-repo-before-trusting-it)
  9. [Can a malicious teammate's card or board message hijack my laptop or edit my `AGENTS.md` / `.git/`?](#9-can-a-malicious-teammates-card-or-board-message-hijack-my-laptop-or-edit-my-agentsmd--git)
  10. [How do I keep someone else's Metaswarm from burning all my AI tokens or maxing out my CPU/RAM?](#10-how-do-i-keep-someone-elses-metaswarm-from-burning-all-my-ai-tokens-or-maxing-out-my-cpuram)
  11. [Do all these multi-user security checks slow me down when I'm working solo?](#11-do-all-these-multi-user-security-checks-slow-me-down-when-im-working-solo)
  12. [How can I independently verify SwarmCNS's concurrency and security guarantees?](#12-how-can-i-independently-verify-swarmcnss-concurrency-and-security-guarantees)
- **[Chief of Staff (CoS) Agents & MCP](#chief-of-staff-cos-agents--mcp)**
  13. [What is a Chief of Staff agent, and how do I connect mine (OpenClaw, Claude Desktop, Antigravity, etc.) to SwarmCNS?](#13-what-is-a-chief-of-staff-agent-and-how-do-i-connect-mine-openclaw-claude-desktop-antigravity-etc-to-swarmcns)
  14. [Can one Chief of Staff agent coordinate multiple SwarmCNS repositories at the same time?](#14-can-one-chief-of-staff-agent-coordinate-multiple-swarmcns-repositories-at-the-same-time)
  15. [Is giving a Chief of Staff agent MCP access safe? Can it bypass human security controls?](#15-is-giving-a-chief-of-staff-agent-mcp-access-safe-can-it-bypass-human-security-controls)
  16. [How do the Master Orchestrator, monotonic policy ceilings, and recursive Metaswarm trees work?](#16-how-do-the-master-orchestrator-monotonic-policy-ceilings-and-recursive-metaswarm-trees-work)
- **[Quality, Review & Live Swarm Controls](#quality-review--live-swarm-controls)**
  17. [What are Master Orchestration, `EPIC.md`, `DECISIONS.md`, `STATE.md`, and SwarmCNS Home — and how do cards connect to them?](#17-what-are-master-orchestration-epicmd-decisionsmd-statemd-and-swarmcns-home--and-how-do-cards-connect-to-them)
  18. [Who checks the work — agents, humans, or both? Can I add human-in-the-loop review stops?](#18-who-checks-the-work--agents-humans-or-both-can-i-add-human-in-the-loop-review-stops)
  19. [How do I encode custom methodologies (Crucibles, cross-model audits, QA rounds, release gates) into an epic?](#19-how-do-i-encode-custom-methodologies-crucibles-cross-model-audits-qa-rounds-release-gates-into-an-epic)
  20. [What are the control mechanisms for steering a running swarm or Metaswarm?](#20-what-are-the-control-mechanisms-for-steering-a-running-swarm-or-metaswarm)
  21. [How do I chain two overnight or multi-epic swarms sequentially so Swarm B waits until Swarm A pushes and CI is green?](#21-how-do-i-chain-two-overnight-or-multi-epic-swarms-sequentially-so-swarm-b-waits-until-swarm-a-pushes-and-ci-is-green)
  22. [What stops an agent from claiming "done" when later commits break or invalidate the evidence?](#22-what-stops-an-agent-from-claiming-done-when-later-commits-break-or-invalidate-the-evidence)
- **[Agentic Memory, Extensibility & Rule Compatibility](#agentic-memory-extensibility--rule-compatibility)**
  23. [Is SwarmCNS an agentic memory? How is it different from standalone agentic memory tools?](#23-is-swarmcns-an-agentic-memory-how-is-it-different-from-standalone-agentic-memory-tools)
  24. [Can I use SwarmCNS alongside another agentic memory I already have without migrating everything?](#24-can-i-use-swarmcns-alongside-another-agentic-memory-i-already-have-without-migrating-everything)
  25. [How do SwarmCNS rules relate to my existing repo rules — and what happens if there is a conflict?](#25-how-do-swarmcns-rules-relate-to-my-existing-repo-rules--and-what-happens-if-there-is-a-conflict)
  26. [What if different users in a shared Metaswarm have different personal rules or naming schemes?](#26-what-if-different-users-in-a-shared-metaswarm-have-different-personal-rules-or-naming-schemes)
- **[Everyday Workflow, Cost, Adoption & Licensing](#everyday-workflow-cost-adoption--licensing)**
  27. [Does core SwarmCNS cost money, call an LLM, or require a database or SaaS account?](#27-does-core-swarmcns-cost-money-call-an-llm-or-require-a-database-or-saas-account)
  28. [Why can't I edit a card while an agent is working on it — and how do I steer a running agent?](#28-why-cant-i-edit-a-card-while-an-agent-is-working-on-it--and-how-do-i-steer-a-running-agent)
  29. [How do I adopt SwarmCNS in an existing repo without rewriting my PRDs, RFCs, or roadmaps?](#29-how-do-i-adopt-swarmcns-in-an-existing-repo-without-rewriting-my-prds-rfcs-or-roadmaps)
  30. [Does SwarmCNS work with Cloud Agents (Cursor Cloud, Codex Cloud, Codespaces) and cloud GPU/Docker nodes?](#30-does-swarmcns-work-with-cloud-agents-cursor-cloud-codex-cloud-codespaces-and-cloud-gpudocker-nodes)
  31. [How can I publish a public Metaswarm status page or embeddable progress widget without exposing my local Dashboard?](#31-how-can-i-publish-a-public-metaswarm-status-page-or-embeddable-progress-widget-without-exposing-my-local-dashboard)
  32. [Does using SwarmCNS in my private or commercial repository affect my code's license?](#32-does-using-swarmcns-in-my-private-or-commercial-repository-affect-my-codes-license)
- **[Dashboard Localization, Pop-Outs & Live Multi-Swarm Steering](#dashboard-localization-pop-outs--live-multi-swarm-steering)**
  33. [Does the SwarmCNS Dashboard support multiple languages and right-to-left (RTL) layouts — including offline static builds?](#33-does-the-swarmcns-dashboard-support-multiple-languages-and-right-to-left-rtl-layouts--including-offline-static-builds)
  34. [Can I pop out Dashboard tabs onto a second monitor and keep everything synced live?](#34-can-i-pop-out-dashboard-tabs-onto-a-second-monitor-and-keep-everything-synced-live)
  35. [How do `board post --to-epic`, `board watch --wake-on-message`, and `--role program-lead` coordinate live swarms without burning tokens?](#35-how-do-board-post---to-epic-board-watch---wake-on-message-and---role-program-lead-coordinate-live-swarms-without-burning-tokens)
  36. [How do I eliminate terminal permission-prompt fatigue — and how do I connect Grok Bot to my live SwarmCNS board?](#36-how-do-i-eliminate-terminal-permission-prompt-fatigue--and-how-do-i-connect-grok-bot-to-my-live-swarmcns-board)
- **[Ecosystem Bridges, Webhooks, IDE Plugins & OpenResearch](#ecosystem-bridges-webhooks-ide-plugins--openresearch)**
  37. [Can I connect SwarmCNS to Zapier, IFTTT, n8n, Make, Slack, Discord, Linear, Jira, or approve escalations from my phone?](#37-can-i-connect-swarmcns-to-zapier-ifttt-n8n-make-slack-discord-linear-jira-or-approve-escalations-from-my-phone)
  38. [Is there an official SwarmCNS plugin for Antigravity, Claude Code, Cursor, or Codex?](#38-is-there-an-official-swarmcns-plugin-for-antigravity-claude-code-cursor-or-codex)
  39. [How does two-way GitHub Issues & PR verification receipt sync work?](#39-how-does-two-way-github-issues--pr-verification-receipt-sync-work)
  40. [How does SwarmCNS pair with `alphaXiv/OpenResearch` (`orx`) and scientific research swarms?](#40-how-does-swarmcns-pair-with-alphaxivopenresearch-orx-and-scientific-research-swarms)
  41. [How do I sync Jira, Linear, Trello, Notion, or Salesforce/HubSpot CRM items without bloating Git or leaking PII?](#41-how-do-i-sync-jira-linear-trello-notion-or-salesforcehubspot-crm-items-without-bloating-git-or-leaking-pii)
  42. [What happens if I fork a conversation (`/fork` in Antigravity or CLI `/fork`) while a card is claimed?](#42-what-happens-if-i-fork-a-conversation-fork-in-antigravity-or-cli-fork-while-a-card-is-claimed)
  43. [How does SwarmCNS catch an agent stuck in a failing tool or command retry loop?](#43-how-does-swarmcns-catch-an-agent-stuck-in-a-failing-tool-or-command-retry-loop)
  44. [How does SwarmCNS prevent private cards or local CRM streams from leaking into Git?](#44-how-does-swarmcns-prevent-private-cards-or-local-crm-streams-from-leaking-into-git)
  45. [How do I inspect uncommitted work left behind when a card is reclaimed (`epic.py diff`)?](#45-how-do-i-inspect-uncommitted-work-left-behind-when-a-card-is-reclaimed-epicpy-diff)
  46. [How does SwarmCNS integrate with Cognition Devin and keep promoted backlog cards in sync?](#46-how-does-swarmcns-integrate-with-cognition-devin-and-keep-promoted-backlog-cards-in-sync)
  47. [How do SwarmCNS Proof Packets and the 5-line `Verified by SwarmCNS` GitHub PR Check work?](#47-how-do-swarmcns-proof-packets-and-the-5-line-verified-by-swarmcns-github-pr-check-work)
  48. [How does 10-second onboarding (`cns init`) work safely without clobbering existing files?](#48-how-does-10-second-onboarding-cns-init-work-safely-without-clobbering-existing-files)
  49. [How do Zero-CDN Animated Build Replays (`cns replay`) and privacy-filtered `cns://` MCP resources protect sensitive data?](#49-how-do-zero-cdn-animated-build-replays-cns-replay-and-privacy-filtered-cns-mcp-resources-protect-sensitive-data)
  50. [How does Cross-Model Adversarial Verification (`Writer != Auditor`) work, and how do I import Sentry, Datadog, or CI logs?](#50-how-does-cross-model-adversarial-verification-writer--auditor-work-and-how-do-i-import-sentry-datadog-or-ci-logs)
- **[Native Worktrees, `cns rewind`, `cns top` & Empirical FinOps](#native-worktrees-cns-rewind-cns-top--empirical-finops)**
  51. [How do native Git worktrees and IDE auto-discovery (`cns worktree`) prevent split-brain state?](#51-how-do-native-git-worktrees-and-ide-auto-discovery-cns-worktree-prevent-split-brain-state)
  52. [How does `cns rewind` roll back failed attempts and build Negative Memory safely?](#52-how-does-cns-rewind-roll-back-failed-attempts-and-build-negative-memory-safely)
  53. [What is `cns top` and how does it run without extra dependencies or LLM tokens?](#53-what-is-cns-top-and-how-does-it-run-without-extra-dependencies-or-llm-tokens)
  54. [How does Empirical FinOps (`cns usage`) work, and how do I override pricing or use subscription/local modes?](#54-how-does-empirical-finops-cns-usage-work-and-how-do-i-override-pricing-or-use-subscriptionlocal-modes)
  55. [How does opt-in signed commit verification work?](#55-how-does-opt-in-signed-commit-verification-work)
  56. [What are count-only diffstats on `reclaim` and `rewind`, and why do they omit filenames?](#56-what-are-count-only-diffstats-on-reclaim-and-rewind-and-why-do-they-omit-filenames)
- **[Hybrid Recall, `wake_on:` Triggers, Bake-Offs, Factory Rooms & Sim-Lab](#hybrid-recall-wake_on-triggers-bake-offs-factory-rooms--sim-lab)**
  57. [How does `cns recall` find past decisions and negative memory without leaking private streams?](#57-how-does-cns-recall-find-past-decisions-and-negative-memory-without-leaking-private-streams)
  58. [Can `wake_on:` triggers auto-claim or mutate cards without human approval?](#58-can-wake_on-triggers-auto-claim-or-mutate-cards-without-human-approval)
  59. [How does `cns bakeoff` compare two models or role stacks fairly?](#59-how-does-cns-bakeoff-compare-two-models-or-role-stacks-fairly)
  60. [How do Holdout Scenarios, Typed Personas, and Live `#epic` Factory Rooms work?](#60-how-do-holdout-scenarios-typed-personas-and-live-epic-factory-rooms-work)
  61. [What do `$0` `cns sim-lab`, `cns top --portfolio`, and OTLP/OpenCode/Devin FinOps add?](#61-what-do-0-cns-sim-lab-cns-top---portfolio-and-otlpopencodedevin-finops-add)
- **[Autopilot Safety Kernel, `$0` Reflexes, Admitted Skills & ACP (`v1.7.0`)](#autopilot-safety-kernel-0-reflexes-admitted-skills--acp-v170)**
  62. [Is SwarmCNS Autopilot (`cns dispatch`) enabled by default, and how do I stop it in an emergency?](#62-is-swarmcns-autopilot-cns-dispatch-enabled-by-default-and-how-do-i-stop-it-in-an-emergency)
  63. [How do the Layer-1 Safety Kernel, Green/Amber/Orange/Red budget pacing, and stdio SPI plugins enforce limits?](#63-how-do-the-layer-1-safety-kernel-greenamberorangered-budget-pacing-and-stdio-spi-plugins-enforce-limits)
  64. [What are the `$0` Reactive Reflex Tree (`cns reflex`) and Admitted Skill Library (`cns skills`)?](#64-what-are-the-0-reactive-reflex-tree-cns-reflex-and-admitted-skill-library-cns-skills)
  65. [What is the native ACP adapter (`cns acp serve`), and how does SwarmCNS work alongside SuperPlane or hosted CI pipelines?](#65-what-is-the-native-acp-adapter-cns-acp-serve-and-how-does-swarmcns-work-alongside-superplane-or-hosted-ci-pipelines)
- **[Quarantined `#1 Inbox`, `DOC-18`, Release Playbooks, Methodology Packs & Factory-as-Code (`v1.8.0`)](#quarantined-1-inbox-doc-18-release-playbooks-methodology-packs--factory-as-code-v180)**
  66. [How do Stream #1 `Inbox` (`cns intake`), blind `inbox_only` MCP, and topbar `Attention` keep external drops quarantined?](#66-how-do-stream-1-inbox-cns-intake-blind-inbox_only-mcp-and-topbar-attention-keep-external-drops-quarantined)
  67. [How do the Dual Email Bridge (`<mailbox>+cns-inbox[-<repo>]@<domain>`), Push-on-Intake notices, and `$0` 60s `--watch-inbox` work?](#67-how-do-the-dual-email-bridge-mailboxcns-inbox-repodomain-push-on-intake-notices-and-0-60s---watch-inbox-work)
  68. [How does Doctor `DOC-18` (`--fix-stale-locks`) safely remove stale `.git/*.lock` files without corrupting concurrent Git writes?](#68-how-does-doctor-doc-18---fix-stale-locks-safely-remove-stale-gitlock-files-without-corrupting-concurrent-git-writes)
  69. [How do customizable consumer Release Playbooks (`epic.py rel init-playbook`) and `HEAD`-pinned formal QA (`rel gate-check`) work?](#69-how-do-customizable-consumer-release-playbooks-epicpy-rel-init-playbook-and-head-pinned-formal-qa-rel-gate-check-work)
  70. [How do `/cns-design`, Hot-Path Speedup (`profile-guided-speedup`), Golden Eval Gates, Expand-Contract Migrations, and SRE Ops Rounds work?](#70-how-do-cns-design-hot-path-speedup-profile-guided-speedup-golden-eval-gates-expand-contract-migrations-and-sre-ops-rounds-work)
  71. [What do `epic.py ready --score`, PR Proof `Merge Confidence`, and `cns_factory.yaml` (`cns factory export|plan|apply`) add?](#71-what-do-epicpy-ready---score-pr-proof-merge-confidence-and-cns_factoryyaml-cns-factory-exportplanapply-add)
  72. [How do Google Workspace Gemini (`workspace.google.com/gemini`) and standalone `--client gemini-cli` integrate with SwarmCNS?](#72-how-do-google-workspace-gemini-workspacegooglecomgemini-and-standalone---client-gemini-cli-integrate-with-swarmcns)
- **[Autonomous Lifecycle, AI Constitution, Two-Tier Support & Knowledge Factory (`v1.9.0`)](#autonomous-lifecycle-ai-constitution-two-tier-support--knowledge-factory-v190)**
  73. [Does `v1.9.0` governance or Autopilot v2 add overhead if I only want solo coding or manual swarms?](#73-does-v190-governance-or-autopilot-v2-add-overhead-if-i-only-want-solo-coding-or-manual-swarms)
  74. [What is the Default SwarmCNS AI Constitution (`Layer 0.5`), and can agents ever edit or weaken it?](#74-what-is-the-default-swarmcns-ai-constitution-layer-05-and-can-agents-ever-edit-or-weaken-it)
  75. [How do the 3-Choice Policy Studio (`cns/mandates.yaml`), 8 dials, Shadow Mode, and `L0..L4` Self-Improvement Envelope work?](#75-how-do-the-3-choice-policy-studio-cnsmandatesyaml-8-dials-shadow-mode-and-l0l4-self-improvement-envelope-work)
  76. [How do blocking `DEC-*` decisions and Causal Decision Rollback (`cns decide rollback`) handle human commits and diamond dependencies?](#76-how-do-blocking-dec--decisions-and-causal-decision-rollback-cns-decide-rollback-handle-human-commits-and-diamond-dependencies)
  77. [How does Autopilot v2 (`3A–3D`) prevent phantom exit-0 wins, retry churn, and unsafe Auto-PRs?](#77-how-does-autopilot-v2-3a3d-prevent-phantom-exit-0-wins-retry-churn-and-unsafe-auto-prs)
  78. [How do the Two-Tier Community & Support Control Plane (`support@swarmcns.ai`), `PRIV-05`, Owner Email-to-CoS, and Loopback HTTP MCP (`owner_readonly`) work?](#78-how-do-the-two-tier-community--support-control-plane-supportswarmcnsai-priv-05-owner-email-to-cos-and-loopback-http-mcp-owner_readonly-work)
  79. [How do the Git-Native Knowledge Factory (`KFL`/`DEC`), `O(N)` GraphRAG `cns recall`, Cross-Repo Links, `wait-human`, and Reversible Archive/Trash work?](#79-how-do-the-git-native-knowledge-factory-kfldec-on-graphrag-cns-recall-cross-repo-links-wait-human-and-reversible-archivetrash-work)
- **[Safety Guards, Auto-Sentinels, Background Services, Turnstile Intake & `gstack` Interop (`v1.9.1`)](#safety-guards-auto-sentinels-background-services-turnstile-intake--gstack-interop-v191)**
  80. [How do `cns guard` (destructive-command guard) and `/freeze` protect against unsafe shell commands and out-of-scope edits?](#80-how-do-cns-guard-destructive-command-guard-and-freeze-protect-against-unsafe-shell-commands-and-out-of-scope-edits)
  81. [How do Always-On Per-Epic Auto-Sentinels (`cns sentinel`) enable plug-and-play downstream swarm chaining?](#81-how-do-always-on-per-epic-auto-sentinels-cns-sentinel-enable-plug-and-play-downstream-swarm-chaining)
  82. [How does cross-platform `cns service` install opt-in background services on macOS, Linux, and Windows?](#82-how-does-cross-platform-cns-service-install-opt-in-background-services-on-macos-linux-and-windows)
  83. [How does the Cloudflare Turnstile Web Contact & Support Form feed quarantined `#1 Inbox`?](#83-how-does-the-cloudflare-turnstile-web-contact--support-form-feed-quarantined-1-inbox)
  84. [How does `garrytan/gstack` MIT-attributed interop integrate with SwarmCNS methodologies, `cns skills context-bill`, and `review_contract`?](#84-how-does-garrytangstack-mit-attributed-interop-integrate-with-swarmcns-methodologies-cns-skills-context-bill-and-review_contract)
- **[Posture-Aware Privacy, `audit-public` & Fast-Path Carding (`v1.9.3`)](#posture-aware-privacy-audit-public--fast-path-carding-v193)**
  85. [How do the 4 repository privacy postures (`public`, `private_may_publish`, `private_team`, `local_only`) and Confidential-Split (`PRIV-06`) work?](#85-how-do-the-4-repository-privacy-postures-public-private_may_publish-private_team-local_only-and-confidential-split-priv-06-work)
  86. [How does the offline 5-plane publication audit (`cns audit-public`) protect repos before going public?](#86-how-does-the-offline-5-plane-publication-audit-cns-audit-public-protect-repos-before-going-public)
  87. [How do fast-path 1-call carding (`cns new --private --auto-id`), stdlib YAML fallback, and Smart Thinking / Inbox Promotion Enrichment work?](#87-how-do-fast-path-1-call-carding-cns-new---private---auto-id-stdlib-yaml-fallback-and-smart-thinking--inbox-promotion-enrichment-work)
- **[Model Routing, External Skill Catalogs, Stream Skeptic, `wait-card` & `push_policy` (`v1.9.4`)](#model-routing-external-skill-catalogs-stream-skeptic-wait-card--push_policy-v194)**
  88. [How do the optional Model Router (`cns models`), OpenRouter support, fallback chains, and daily USD caps work?](#88-how-do-the-optional-model-router-cns-models-openrouter-support-fallback-chains-and-daily-usd-caps-work)
  89. [How do opt-in External Skill Catalogs (`skills.trusted_catalogs`) and the `.claude/agents/*.md` persona importer stay zero-trust?](#89-how-do-opt-in-external-skill-catalogs-skillstrusted_catalogs-and-the-claudeagentsmd-persona-importer-stay-zero-trust)
  90. [How do custom `card_id_prefix`, per-stream `skeptic_policy`, and 3-tier `--override-skeptic` governance work?](#90-how-do-custom-card_id_prefix-per-stream-skeptic_policy-and-3-tier---override-skeptic-governance-work)
  91. [How do `$0` `wait-card` / `--wake-on-release` and the automatic Budget Reclaim lifecycle save tokens?](#91-how-do-0-wait-card----wake-on-release-and-the-automatic-budget-reclaim-lifecycle-save-tokens)
  92. [What are the 3 tiers of `push_policy` (`no_push` default), and what does rule linter `RL-10` catch?](#92-what-are-the-3-tiers-of-push_policy-no_push-default-and-what-does-rule-linter-rl-10-catch)
  93. [How do reversible fast-delete Trash (`Undo`), MCP `2025-06-18` `openWorldHint`/`structuredContent`, and multi-MCP guardrails work?](#93-how-do-reversible-fast-delete-trash-undo-mcp-2025-06-18-openworldhintstructuredcontent-and-multi-mcp-guardrails-work)
- **[Opt-In Workflows, Teams, Panels, Quality Gates, Remote Leases & Hygiene (`v1.10.0`)](#opt-in-workflows-teams-panels-quality-gates-remote-leases--hygiene-v1100)**
  94. [Does `v1.10.0` add mandatory ceremony if I only want lightweight solo or swarm coding?](#94-does-v1100-add-mandatory-ceremony-if-i-only-want-lightweight-solo-or-swarm-coding)
  95. [How do the `13` Opt-In Specialist Personas, read-only containment, and `product-onramp` work?](#95-how-do-the-13-opt-in-specialist-personas-read-only-containment-and-product-onramp-work)
  96. [How do Named Agent Teams (`5` teams) and first-class human participant seats work?](#96-how-do-named-agent-teams-5-teams-and-first-class-human-participant-seats-work)
  97. [How do Hybrid Dialectical Panels (`/cns-panel`, live human seats) and Breakthrough Discovery work?](#97-how-do-hybrid-dialectical-panels-cns-panel-live-human-seats-and-breakthrough-discovery-work)
  98. [How do Composable & Bounded-Recursive Workflows (`/cns-flow`, `loop evaluate`) prevent runaway loops?](#98-how-do-composable--bounded-recursive-workflows-cns-flow-loop-evaluate-prevent-runaway-loops)
  99. [How do opt-in `plan_gate` and `qa_gate`, named QA playbooks, `human_review`, and `sandbox reviewer` work?](#99-how-do-opt-in-plan_gate-and-qa_gate-named-qa-playbooks-human_review-and-sandbox-reviewer-work)
  100. [How do Remote Git CAS Leases (`epic.py lease`), Approved-Base PR Proof, SLSA provenance, and Fork Mode work?](#100-how-do-remote-git-cas-leases-epicpy-lease-approved-base-pr-proof-slsa-provenance-and-fork-mode-work)
  101. [How do `$0` `backlog hygiene`, dry-run `bulk` ops, `$0` `digest`, and offline-first `deps check` work?](#101-how-do-0-backlog-hygiene-dry-run-bulk-ops-0-digest-and-offline-first-deps-check-work)
  102. [How do Autopilot persona/model/methodology routing, bounded `--kind consult`, and optional Gherkin AC work?](#102-how-do-autopilot-personamodelmethodology-routing-bounded---kind-consult-and-optional-gherkin-ac-work)

- **Multi-Stream Routing, Shipped GC, Compact Core MCP, Extensions, Chains, Follow-Ons & Strategy Digest**
  103. [How do multi-stream intake routing and Cloudflare email workers work?](#103-how-do-multi-stream-intake-routing-and-cloudflare-email-workers-work)
  104. [How do shipped-card garbage collection, DOC-21, and doctor auto-fixes work?](#104-how-do-shipped-card-garbage-collection-doc-21-and-doctor-auto-fixes-work)
  105. [How does the compact 20-tool core MCP profile work?](#105-how-does-the-compact-20-tool-core-mcp-profile-work)
  106. [How does the cns_extensions hook SPI keep Layer-1 security intact?](#106-how-does-the-cns_extensions-hook-spi-keep-layer-1-security-intact)
  107. [How do Single-Orchestrator Background Swarm Chains (`cns chain`) avoid multi-chat prompt copy-pasting?](#107-how-do-single-orchestrator-background-swarm-chains-cns-chain-avoid-multi-chat-prompt-copy-pasting)
  108. [How does the Durable Follow-On Ledger (`cns followon`) keep Chat, Dashboard, and Autopilot v2 in sync?](#108-how-does-the-durable-follow-on-ledger-cns-followon-keep-chat-dashboard-and-autopilot-v2-in-sync)
  109. [How do the 5 vertical starter blueprints and local-only `cns digest --strategy` keep confidential strategy out of public Git?](#109-how-do-the-5-vertical-starter-blueprints-and-local-only-cns-digest---strategy-keep-confidential-strategy-out-of-public-git)
  110. [How do `cns migrate` rollback and legacy `EOS_*` key compatibility work?](#110-how-do-cns-migrate-rollback-and-legacy-eos_-key-compatibility-work)
  111. [How does Upstream Drift Radar differ from Dependabot/Renovate, and is it off by default?](#111-how-does-upstream-drift-radar-differ-from-dependabotrenovate-and-is-it-off-by-default)
  112. [How do graduated remediation modes (`report_only`, `approve_pr`, `autopilot_patch`) stay safe and protect consuming repos?](#112-how-do-graduated-remediation-modes-report_only-approve_pr-autopilot_patch-stay-safe-and-protect-consuming-repos)

---

## Swarms, Metaswarms & Collisions

### 1. How does SwarmCNS guarantee that agents don't collide or overwrite each other's work?

SwarmCNS enforces four mechanical layers of collision prevention rather than relying on LLM politeness:

1. **Advisory POSIX `flock` & atomic writes (`framework/_atomic.py`):** Every `claim`, `release`, Kanban reorder, and board write acquires an OS-level lock and writes via same-directory `mkstemp` + `fsync` + `os.replace`. Even if two agents race on the same millisecond, only one wins.
2. **Monotonic compare-and-swap (`claim_epoch` & `expected_queue_rev`):** Stale claims or stale Kanban drag-reorders fail closed instead of silently overwriting newer state.
3. **Active file-scope reservations (`owns_paths`):** Claiming a card registers its declared file and directory paths on `.cns-board/`. Any second agent trying to claim overlapping paths is blocked by default.
4. **Claimed-card immutability:** Once a card is `in_progress` with an active `agent:`, humans and peer agents cannot edit its scope mid-flight (the Dashboard returns `HTTP 409`, and the CLI refuses direct edits).

On a single machine (including across `git worktree`s), these invariants are machine-checked in TLA+ (`CnsClaimReorder.tla`, `11,448` distinct states, `0` violations) and verified by a 6-process OS chaos simulator. **Honest boundary:** across *separate* machines over Git-ref sync (see [#3](#3-how-does-coordination-work-across-two-of-my-own-devices-vs-with-other-people)), locking is asynchronous/eventual — offline duplicate claims are detected and surfaced deterministically on the next sync rather than silently clobbering work.

---

### 2. If I run two chats (or two different AI tools) on my own computer on the same epic, do I need to invite myself?

**No — zero invites and zero extra setup.**

On a single device, every chat and coding tool (such as two Antigravity `/swarm` sessions plus Claude Code, Codex, and Cursor) points at the same local checkout. Even across separate `git worktree`s, SwarmCNS resolves `.cns-board/` via `git rev-parse --git-common-dir` so every session shares one unified live board and lock space:

- **Chat A** runs `epic.py ready`, picks the top unblocked card (`S1-01`), and runs `epic.py claim`, locking the card and reserving its `owns_paths`.
- **Chat B** runs `epic.py ready`, immediately sees `S1-01` and its paths are reserved, and pulls the next non-overlapping ready card (`S1-02`).

*(Tip: when two swarms edit code concurrently on one workstation, assign disjoint `owns_paths` or isolate them in separate `git worktree`s — Antigravity `/swarm` handles worktree isolation automatically.)*

---

### 3. How does coordination work across two of my own devices vs. with other people?

POSIX `flock` works only on one host's filesystem, so cross-device coordination uses your existing Git remote as a zero-infrastructure sync bus:

- **Your own second device or cloud worker node (no invite needed):** Run `epic.py board sync`. SwarmCNS pushes and fetches presence, active claims, `owns_paths` reservations, messages, and pause state onto hidden orphan Git refs (`refs/eos/board`, `refs/eos/users/<handle>`, `refs/eos/control`) without cluttering `main`. Device B fetches Device A's hidden ref and sees which cards and paths are locked.
- **Another teammate on their own device (use an Invite):** Invites establish **identity, authorization, and zero-trust safety** in `multi_user` mode:
  1. The Team Leader runs `epic.py team invite --role member` to mint a 10-minute signed token.
  2. The teammate runs `epic.py team join`, which runs `verify-repo --strict`, enrolls their handle and SSH key onto their own sibling ref (`refs/eos/users/<handle>`), enables mandatory joiner sandboxing, and configures local contribution quotas.
  3. From then on, `epic.py board sync` merges everyone's signed refs while preventing spoofing or bypassing Leader pause controls.

For teams needing millisecond real-time cross-host locking instead of Git-ref sync, SwarmCNS also exposes a pluggable `BoardTransport` interface (for Redis, NATS, or an HTTP relay) with zero extra core dependencies.

---

### 4. Is the invite system strictly required if teammates already share GitHub access to the same repo?

**No — it is optional for simple async Git PRs, but strongly recommended for active multi-user Metaswarms.**

If teammates already share Git push/pull access and run SwarmCNS in default `solo` mode without invites, their agents can still read `_cns/work/<ID>.md` statuses and `_cns/DECISIONS.md` whenever they pull and push `main`. However, skipping `team invite` → `team join` loses four key multi-user safeguards:

- **Per-user identities & Team Roster:** No online human roster, no 1-click `Message @<handle>`, and no attribution of which human owns which running agent.
- **Isolated SSH-signed Git shards:** Everyone shares an unsigned board ref instead of isolated `refs/eos/users/<handle>` shards that block spoofing and overwrites.
- **Live Admin / Leader Governance:** No signed `refs/eos/control` global Pause/Resume, no Board moderation (`moderated` / `leader_only`), and no `team kick` or leader transfer.
- **Zero-trust joiner protections:** `team join` automatically runs `verify-repo --strict`, turns on mandatory joiner OCI sandboxing, enforces canonical SHA-256 peer card approvals, sets local contribution quotas, and wraps peer messages in `<untrusted_peer_content>` fences.

See the [Multi-User Metaswarm Admin Handbook](handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md) for the full governance flow.

---

### 5. What happens if someone's laptop goes down or an agent crashes mid-task? Does it block the whole swarm?

**No — it never blocks the whole swarm.**

Only the specific card claimed by that agent (and its declared `owns_paths`) stays held while the session is silent; every other agent continues claiming unblocked cards normally. To recover an orphaned card without race-corrupting a still-running agent, SwarmCNS checks **4 liveness signals** (`epic.py reclaim`):

1. **Claim age** (time elapsed since `claim`).
2. **Board presence heartbeat** (time since the agent's last `.cns-board/` check-in).
3. **Transcript activity** (freshness of the local IDE/CLI session log, if local).
4. **OS process liveness (`owner_pid`)** (whether the claiming process is still alive).

In addition, `.cns-board/` file reservations carry a finite TTL (default `1800s` / 30 minutes), and `epic.py release` (plus MCP `cns_release`) fails closed if another agent holds the lock (`CardClaimedError`). Running `reclaim --check-stalls` **only inspects** liveness without modifying any card; running `reclaim --sweep` (or `reclaim <CARD_ID>`) performs the recovery — returning clean stalls to `todo`, moving dirty working-tree stalls to `blocked` so uncommitted edits are never overwritten, clearing stale reservations, bumping the monotonic `claim_epoch` (fencing out any dormant session with `StaleClaimEpochError`), and appending the handoff to `## History`.

```sh
# 1. Inspect stalled claims across all 4 liveness signals (read-only; modifies nothing)
python3 cns/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP

# 2. Sweep all confirmed stalls (clean -> todo, dirty -> blocked, bumps claim_epoch)
python3 cns/epic.py reclaim --sweep --epic specs/EPIC_001_APP --by leader-handle

# 3. Or reclaim one specific orphaned card manually
python3 cns/epic.py reclaim S1-01 --by leader-handle --reason "Worker laptop offline" --epic specs/EPIC_001_APP
```

---

### 6. Can another agent work on the same files while a card is claimed or stalled?

- **Same checkout while active:** **No by default.** `epic.py claim` checks `.cns-board/` reservations and rejects overlapping `owns_paths` so parallel agents cannot overwrite each other's working tree.
- **Separate `git worktree`s & conflict adjudication:** Across separate worktrees, overlapping `owns_paths` emit a warning by default so parallel branches proceed smoothly — or you can enable `strict_path_locks: true` in `cns/cns_repo_config.yaml` (or pass `--strict-paths`) to hard-refuse overlaps everywhere. When parallel branches *do* collide, `epic.py orchestrator adjudicate` (or MCP `cns_adjudicate_conflict`) picks the lead branch deterministically (`dependency order -> priority -> diff blast radius -> claim age`) and posts a rebase directive, escalating semantic ties via `escalation_target`.
- **After release, reclaim, or TTL expiry:** Reservations release automatically and the paths become claimable immediately.
- **Explicit human override:** When two cards must intentionally touch overlapping paths in the same checkout, pass `--allow-overlap` to log an explicit override:

```sh
# Explicitly override an active file-scope overlap warning in the same tree
python3 cns/epic.py claim S1-02 --agent agent-2 --epic specs/EPIC_001_APP --owns-paths src/app.py --allow-overlap
```

---

### 7. How is a Metaswarm different from a single-app Swarm or Teamwork mode?

SwarmCNS does **not** replace Antigravity `/swarm`, Claude Code subagents, or Cursor agents — it gives them a shared, crash-safe, Git-native nervous system so multiple independent swarms work side by side without amnesia or collisions.

| Mode | Scope | Where State Lives |
| :--- | :--- | :--- |
| **Single-app Swarm / Teamwork** *(e.g., Antigravity `/swarm` or `/teamwork`)* | Multiple subagents inside **one chat session** in **one tool** | Ephemeral in-memory session context |
| **SwarmCNS Metaswarm** | A **swarm of swarms** coordinating across **separate chats**, **different coding tools** (Antigravity, Claude Code, Codex, Cursor), **multiple devices / cloud nodes**, and **multiple humans** | Durable Git-versioned Markdown/YAML (`_cns/`) + live `.cns-board/` + hidden Git sibling refs |

See [SwarmCNS Vocabulary](VOCABULARY.md) for the full glossary.

[↑ Back to Top](#table-of-contents)

---

## Security, Zero-Trust & Joining Someone Else's Swarm

### 8. How safe is it to join someone else's swarm, and how can I verify a repo before trusting it?

Never blindly open an untrusted repository in an AI IDE — malicious repositories can hide autorun traps in `.git/config`, `.vscode/tasks.json`, `.mcp.json`, `.devcontainer/`, or repo-local agent rules. SwarmCNS gives you an **out-of-repo Trusted Base** (`~/.cns/trusted/` at mode `0444`, launcher `~/.cns/bin/cns`) so you can verify any external checkout *before* opening it or running its code:

```sh
# 1. Install the global read-only CLI once from official swarmcns/swarmcns
python3 /path/to/swarmcns/scripts/install_global.py

# 2. Clone with hooks disabled and run strict verification (exit code 3 = TamperedRepoError)
git clone -c core.hooksPath=/dev/null https://github.com/org/target-repo target-repo
~/.cns/bin/cns verify-repo --repo target-repo --strict
```

| Inspection Surface | What `verify-repo --strict` Checks |
| :--- | :--- |
| **SwarmCNS Runtime Manifest** | Cross-verifies every `<repo>/cns/*.py` SHA-256 hash in `CNS_MANIFEST.json` against `~/.cns/trusted/OFFICIAL_MANIFEST.json` (catching modified files or deleted manifests). |
| **Git Hooks & Config** | Scans `.git/config` (`core.fsmonitor`, `core.hooksPath`, `[include*]`, `credential.helper`, custom filters), executable `.git/hooks/*`, and `.gitattributes` drivers. |
| **IDE & DevContainers** | Scans `.vscode/tasks.json` (`folderOpen` autoruns including JSONC comments and `\u` escapes) and `.devcontainer/devcontainer.json` (`initializeCommand`, `privileged: true`, `docker.sock`, `$HOME`/`~/.ssh` mounts). |
| **Repo MCP & Rules** | Scans `.mcp.json`, `.cursor/mcp.json`, `.codex/config.toml`, `.claude/settings.local.json`, and instruction files for rule overrides and invisible Unicode tag characters (`U+E0000..U+E007F`). |

See [SECURITY.md](../SECURITY.md) for the complete threat model.

---

### 9. Can a malicious teammate's card or board message hijack my laptop or edit my `AGENTS.md` / `.git/`?

SwarmCNS layers **five independent barriers** against hostile peer content in `multi_user` mode:

1. **Mandatory Joiner Container Sandbox:** Non-leader joiners cannot claim cards on bare metal (`SandboxRequiredError`) unless running inside a verified OCI container (`--cap-drop=ALL`, `--security-opt=no-new-privileges`, `--network=none`, `--pids-limit=256`, `.cns-local/` mounted read-only) or explicitly opting out via human-only CLI (`cns trust allow-unsandboxed --ack-host-risk`).
2. **`DangerousCardError` hard block:** Peer cards targeting any of 23 protected paths (`AGENTS.md`, `CLAUDE.md`, `.cursor/`, `.git/`, `.github/workflows/`, `cns/`, `cns_repo_config.yaml`, etc.) or containing high-risk shell patterns fail automatically at claim time.
3. **Canonical SHA-256 card approvals:** In `multi_user` mode, peer-authored cards (and forged YAML `created_by:` fields) require local human approval pinned to the card's canonical SHA-256 hash before claiming. Any later peer edit invalidates the hash and blocks execution.
4. **Prompt-injection fencing:** Peer board messages, cards, moderation items, and decisions are stripped of hidden terminal/Unicode tricks and wrapped in `<untrusted_peer_content>` / `<untrusted_card_content>` fences with `peer_cannot_authorize_execution: true`.
5. **No remote security escapes:** No peer message, card, or MCP tool can toggle sandbox opt-out, protected-path overrides, quota overrides, or `team kick`.

---

### 10. How do I keep someone else's Metaswarm from burning all my AI tokens or maxing out my CPU/RAM?

SwarmCNS includes **SETI@home-style local contribution quotas** and **OS-level compute throttles** stored outside Git in `0600` `.cns-local/usage_ledger.json` and `.cns-local/device_profile.json` so you stay in full control of local spend and hardware:

- **Rolling 24h contribution quotas (`cns usage` + Dashboard → Governance):** Enforce hard local caps on `max_concurrent_agents` (joiner default `1`), `max_subagents_per_card` (default `2`), `max_cards_per_day` (default `5`), `max_daily_tokens`, `max_daily_cost_usd`, plus per-card ceilings (`max_tokens_per_card`, `max_cost_usd_per_card`, `max_wall_minutes_per_card`). Breaches raise `QuotaExceededError` or `CardBudgetExceededError` (only local human CLI `--override-quota` can bypass; never over MCP).
- **Per-Card Budgets (`budget:` YAML front matter):** Cards can declare their own budget (`max_tokens`, `max_cost_usd`, `max_wall_minutes`, `on_exceed: pause_and_escalate`), enforced monotonically: a card or repo config can tighten your local cap but never weaken it (`on_exceed: warn` on a peer card never overrides a breached local cap). SwarmCNS warns at `>= 80%`, fails closed + escalates to Owner Inbox at `>= 100%` while leaving worktree edits untouched on disk, and renders a color-coded **Card Budget** bar in the Dashboard.
- **Hard CPU, Memory & Thread-Pool Caps (`cns sandbox`):** Enforces kernel CFS `--cpus`, `--memory`, and `--pids-limit=256` container limits plus `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS`, `RAYON_NUM_THREADS`, and `GOMAXPROCS` so runaway jobs cannot freeze your workstation.

```sh
# Inspect rolling 24h contribution usage or check a specific card's budget
python3 cns/epic.py usage show
python3 cns/epic.py usage show --card S1-01
```

---

### 11. Do all these multi-user security checks slow me down when I'm working solo?

**No — zero friction in `solo` mode and for `team.leader`.**

SwarmCNS's joiner security controls are intentionally **asymmetric**: in `solo` mode (the default) and for the repository's `team.leader`, container sandboxing, peer card approval prompts, and invite checks stay completely out of your way. You still receive all core safety protections automatically: POSIX `flock`, `owns_paths` collision guards, Claimed-Card Immutability, append-only decision checks, stale evidence detection, and `validate --strict`.

---

### 12. How can I independently verify SwarmCNS's concurrency and security guarantees?

Every formal proof, static invariant check, and chaos simulation is open source and runnable locally in minutes:

```sh
# 1. Full unit, integration, security, and MCP test suite (offline)
python3 -m pytest -q

# 2. <1s static AST and hygiene ratchets (zero-dep imports, module isolation, POST gates, XSS, Unicode tags)
python3 scripts/check_cns_invariants.py

# 3. Lean 4 formal proof sync & build (584 public zero-sorry, zero-axiom theorems across 67 modules)
python3 scripts/export_cns_tables_to_lean.py --check
lake -d formal/lean build

# 4. TLA+ / TLC concurrency model checker (12 models / 24 configs: 12 Fixed PASS + 12 Buggy FAIL)
python3 scripts/run_tlc.py --require-tlc --jar /path/to/tla2tools.jar --workers auto

# 5. 6-process OS Metaswarm collision simulator + 50-epic / 1,500-card scale benchmark
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json
python3 examples/collision-lab/metaswarm_sim.py --scale-bench --json
```

Recorded results and untested limits live in [Verification Report](VERIFICATION.md), and a hands-on playground walkthrough lives in [Demo & Collision Lab Handbook](handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md).

[↑ Back to Top](#table-of-contents)

---

## Chief of Staff (CoS) Agents & MCP

### 13. What is a Chief of Staff agent, and how do I connect mine (OpenClaw, Claude Desktop, Antigravity, etc.) to SwarmCNS?

A **Chief of Staff (CoS) agent** is a persistent executive-orchestrator agent sitting *above* your coding sessions — delivering morning briefings, triaging ideas and bugs ("card it"), dropping Owner Inbox directives, and steering priorities across tools rather than editing low-level code itself.

SwarmCNS ships a **zero-dependency local MCP server** (`cns mcp serve`) over `stdio` JSON-RPC 2.0 compatible with **OpenClaw**, **Claude Desktop / Cowork**, **Antigravity**, **Claude Code**, **Cognition Devin** (`--client devin`), **OpenCode** (`--client opencode`), **Cline** (`--client cline`), **Roo Code** (`--client roo`), **OpenAI Codex**, **Grok Build (Cursor)**, **VS Code / GitHub Copilot**, **Windsurf**, **Zed**, and custom frameworks (**LangGraph**, **CrewAI**, **PydanticAI**). Pair OpenClaw's Telegram/WhatsApp/Slack/Discord relays or daily email digests (`cos_daily_briefing`, `cns_ops_due`) with the Dashboard's **`🔔 Alerts`** desktop notification toggle for instant alerts on decisions, sentinels, pauses, and 100% epic completions.

```sh
# OpenClaw (~/.openclaw/openclaw.json -> mcp.servers)
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client openclaw

# Claude Desktop, Antigravity, Claude Code, Cursor, Windsurf, generic (mcpServers)
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client claude

# VS Code / GitHub Copilot (servers)
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client vscode
```

For OpenClaw, verify the connection with `openclaw mcp doctor --probe`. Never commit repo-local `.mcp.json` files — always register SwarmCNS in your **user-level** client configuration pointing at `~/.cns/bin/cns`.

---

### 14. Can one Chief of Staff agent coordinate multiple SwarmCNS repositories at the same time?

**Yes.** Register multiple named server entries in your CoS client (for example `eos-web` and `cns-api`), each pointing to its own `--repo /path/to/repo`:

```json
{
  "mcpServers": {
    "eos-web": {
      "command": "~/.cns/bin/cns",
      "args": ["--repo", "/path/to/web-app", "mcp", "serve", "--profile", "cos", "--agent", "cos-agent"]
    },
    "eos-api": {
      "command": "~/.cns/bin/cns",
      "args": ["--repo", "/path/to/api-service", "mcp", "serve", "--profile", "cos", "--agent", "cos-agent"]
    }
  }
}
```

Your Chief of Staff agent can then inspect live Metaswarm status, file bugs, queue follow-on cards, or call `cns_pause` across your entire portfolio from one conversation.

---

### 15. Is giving a Chief of Staff agent MCP access safe? Can it bypass human security controls?

Every MCP tool call passes through `evaluate_mcp_tool_gate(profile, tool_tier)` — formally verified in Lean 4 (`formal/lean/CnsFormal/McpProfileMatrix.lean`, `0 sorry`, `0 axiom`):

| Profile | Tool Count | Capabilities & Hard Boundaries |
| :--- | :--- | :--- |
| **`readonly`** | `37` tools | Status, ambient peer inspection (`cns_ambient_status`), OpenAPI listing (`cns_openapi_list`), one-call Autopilot digests (`cns_autopilot_report`), ready queue, card/brief reads, PR Proof Gate (`cns_check_pr_proof`), bounded dirty diffs (`cns_get_card_dirty_diff`), hybrid recall (`cns_recall_related`), cross-repo links (`cns_cross_repo_status`), policy envelope checks (`cns_mandate_check_change`), self-housekeeping dry-run plan (`cns_housekeep_plan`), Autopilot/Reflex/Skills/Models/Personas/Teams/Workflows read status, board snapshot, `verify-repo`, trust/usage/FinOps status, `validate`, `check-rules`, `sentinel_check`, read-only `orchestrator_tick`, `cns_notify_status`, PII-redacted `cns_ops_due`, and `8` privacy-filtered `cns://` resources (excluding private streams). Zero writes. |
| **`owner_readonly`** | `37` tools | Same `37` read-only tools plus owner-authorized read access to private streams and `cns://` resources for remote personal assistants over loopback HTTP MCP (`cns mcp serve --transport http`). Zero writes. |
| **`inbox_only`** | `2` tools | Blind write-only `cns_intake_add` + creator-scoped `cns_intake_resolve` (`inbox_intake` tier) for external email bridges, Workspace Gemini flows, and intake bots; zero `read` or `resources/list` exposure. |
| **`core`** *(default)* | `20` tools | Compact high-signal coding/swarm surface (`CORE_PROFILE_TOOLS`: `8` read + `2` `inbox_intake` + `8` `cos_write` [`cns_card_status`, `cns_card_archive`] + `2` `execution_claim`) for low-context-overhead day-to-day agent workflows. |
| **`cos`** | `76` tools | Adds quarantined intake (`cns_intake_add`, `cns_intake_resolve`), card status transitions (`cns_card_status`), ambient conflict arbitration (`cns_ambient_conflict_resolve`), governed OpenAPI calls (`cns_openapi_call`), creating cards/bugs/comments, atomic card promotion (`cns_promote_card`), opt-in `$0` self-housekeeping (`cns_housekeep_run`), Owner Inbox directives, Board posts, checkpoints, Pause/Resume, `sentinel_set`, `adjudicate_conflict`, `skeptic_audit`, `cns_mandate_propose_amendment`, `cns_decision_resolve`, `cns_request_human_permission`, `cns_intake_reply_draft`, `cns_rewind_card`, `cns_worktree_gc`, and `cns_kill_switch_trigger`. Cannot claim or execute code cards. |
| **`full`** | `78` tools | Adds `cns_claim` and `cns_release` with `override_quota=False` and `accept_remote_card=False` hardcoded. |

**Human-only security escapes are never exposed over MCP:** `cns_trash_purge`, `cns_policy_activate`, `cns_mandate_steer`, `cns_decision_resolve_human`, `cns_decision_rollback`, live outbound sends (`cns_intake_reply_send`, `cns_github_reply_send`, `cns_email_send`), `trust approve --allow-protected-paths/--allow-high-risk`, `trust allow-unsandboxed`, `--override-quota`, `team kick/leave`, `accept/decline-application`, and `sandbox shell/run` are absent from `tools/list` and unconditionally rejected (`deny_human_only`).

---

### 16. How do the Master Orchestrator, monotonic policy ceilings, and recursive Metaswarm trees work?

In `solo` mode, your coding IDE already orchestrates subagents, so `orchestrator.enabled` defaults to **`false`** (1-line opt-in: `orchestrator: {enabled: true}`). In `multi_user` mode, `orchestrator.enabled` defaults to **`true`** with conservative safe defaults (and any repo can disable it with `orchestrator: {enabled: false}`).

- **Monotonic policy ceilings (`min_authority`):** Your personal `~/.cns/master_policy.yaml` (override via `CNS_MASTER_POLICY_PATH`) merges with optional Parent Policy and repo `orchestrator:` settings on the lattice `escalate_and_wait < decide_and_notify < auto_decide`. Child configs can *tighten* limits, never widen beyond Master or Parent ceilings, and never unlock Root Human Escapes (`accept-application`, `decline-application`, `team kick`, `team leave`, `trust revoke`, `allow-unsandboxed`, destructive deletes, external spend/deploys).
- **Recursive swarm trees:** Sub-Metaswarms can configure `leader_type: human | agent` and `escalation_target: human | parent_orchestrator`. Parent agent leaders resolve only items within their monotonic ceiling; everything else bubbles upward, bounded by `max_escalation_depth` (default `3`) and `escalation_chain` cycle detection so every chain terminates at the Root Human Owner Inbox (while Root Human Escapes bypass intermediate agents immediately).
- **Watchdog, adjudication & Skeptic QA:** Use `epic.py orchestrator` (or MCP `cns_orchestrator_tick`, `cns_adjudicate_conflict`, `cns_skeptic_audit`) for deterministic Watchdog Action Plans, merge-order rebase directives, circuit-breaker auto-pauses, and Skeptic QA audits of `done` cards ([Master Orchestrator Handbook](handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).
  - **When Skeptic QA runs:** By default in `solo` mode, `orchestrator.enabled` is `false` so Skeptic QA does not run automatically. Run it on demand in solo mode with `--solo` (`epic.py orchestrator skeptic --solo`), or opt in to automatic checks whenever any card transitions to `done` (`release --status done` / `status done`) by setting `skeptic: { auto_on_done: true }` in `cns/cns_repo_config.yaml` (works in both `solo` and `multi_user` modes). Passing `--skip-skeptic` on a repo-level opt-in is never silent (it logs `[SKEPTIC QA SKIPPED]` in `## Comments` + `stderr` warning), and is **refused fail-closed** (reopening the card to `todo`) whenever `skeptic.auto_on_done: true` is locked in `~/.cns/master_policy.yaml` or a Parent Policy.
  - **Real evidence files & independent-agent / cross-model review:** Set `skeptic: { require_evidence_files: true, require_different_agent: true, preferred_model: "<model>" }` so Skeptic QA rejects prose-only summaries lacking a fresh hashed local artifact (or any `epic.py verify` receipt with a non-zero exit code), rejects self-audits when the auditor matches the agent that worked or completed the card, and routes reviews to a second model (paired with `reviewer_model:` on dedicated `cold-eye-align` audit cards).

```sh
# Run an outer-loop orchestrator tick, worktree adjudication, and Skeptic QA audit (add --solo in solo mode)
python3 cns/epic.py orchestrator tick --json
python3 cns/epic.py orchestrator adjudicate --epic specs/EPIC_001_APP --json
python3 cns/epic.py orchestrator skeptic --epic specs/EPIC_001_APP --solo --json
```

[↑ Back to Top](#table-of-contents)

---

## Quality, Review & Live Swarm Controls

### 17. What are Master Orchestration, `EPIC.md`, `DECISIONS.md`, `STATE.md`, and SwarmCNS Home — and how do cards connect to them?

Together, these five plain-text Markdown files form the **management and control plane** for any epic or Metaswarm — each holding one canonical kind of truth so nothing drifts:

| File | Role | How Swarms & Agents Use It |
| :--- | :--- | :--- |
| **`specs/CNS_HOME.md`** | **Repo front door** | Short ~20-line entrypoint showing the active epic, current phase gate, next authorized action, and holds. Every fresh chat reads this first. |
| **`<EEE>_000_<XXX>_MASTER_ORCHESTRATION.md`** | **Architecture & wave blueprint** | High-level system design, subsystem boundaries, wave plan, and index of child technical specs (`specs/<EEE>_<NNN>_<XXX>_*.md`). **Never** holds live status checkboxes. |
| **`_cns/EPIC.md`** | **Charter & standing rules** | Epic goal, scope/non-goals, and non-negotiable **Standing Rules** quoted *verbatim* into every agent's `epic.py brief`. |
| **`_cns/DECISIONS.md`** | **Append-only ruling ledger** | Permanent record (`D-YYYYMMDD-NN`) of *why* architectural, security, or product choices were made. Verified append-only against `git HEAD` by `validate --strict` (amend via `supersedes:`). |
| **`_cns/STATE.md`** + **`_cns/generated/{DAG.md,LEDGER.md}`** | **Live executive handoff & dependency graph** | Automatically regenerated by `epic.py checkpoint` from card files, giving humans and coordinators an instant live view of `done`, `in_progress`, `blocked`, and `ready` work. |

Every card (`_cns/work/<ID>.md`) connects all five layers: its YAML front matter links `spec:`, binds `decisions:`, wires `depends_on:` edges into `DAG.md`, locks `owns_paths:` on `.cns-board/`, and pins SHA-256 `evidence:`. Running `epic.py brief` pulls all matching rules, decisions, specs, dependencies, and board status into one self-contained context packet.

---

### 18. Who checks the work — agents, humans, or both? Can I add human-in-the-loop review stops?

**Both — and you decide the exact mix for every epic.**

Because work flows through cards wired by `depends_on` and `gate:`, you can combine automated checks, independent audits, and mandatory human sign-offs in any order:

1. **Agent self-verification:** Every card defines checkable `## Acceptance` criteria and hash-bound `evidence:` artifacts (test logs, screenshots, proof builds) required before marking the card `done`.
2. **Independent / cross-model verification cards:** Place dedicated read-only audit cards after implementation waves (for example `S3-01` depending on `S2-01..S2-03`) so a fresh agent or a second AI model inspects the finished work before release.
3. **Explicit human-in-the-loop review gates:** Require human approval on a review card so the agent messages you on the Board (`--to @<handle> --kind request`), lighting up your Dashboard **Human Attention Inbox**, and waits until you reply or log a sign-off in `DECISIONS.md`. Downstream cards with `depends_on` stay blocked automatically until that review card is `done`.

---

### 19. How do I encode custom methodologies (Crucibles, cross-model audits, QA rounds, release gates) into an epic?

In SwarmCNS, **your epic structure and cards are the executable workflow** — you encode your methodology in plain Markdown cards and `depends_on` edges without modifying SwarmCNS itself:

- **Adversarial Crucible card (pre-code):** Add an `S0` review card that every implementation card `depends_on`, stress-testing specs before coding begins.
- **Parallel build wave:** Add `S1-01`, `S1-02`, and `S1-03` with disjoint `owns_paths` so multiple agents or swarms run concurrently without collisions.
- **Hardening & formal checks:** Add an `S2` card (`depends_on` the build wave) requiring AST ratchets, chaos fuzzing, Lean 4 proofs, or TLA+ verification.
- **Cold-Eye & Align audit + Human Release Gate:** Add an `S3` audit card comparing implemented code against original specs and `DECISIONS.md`, then paging the owner for final sign-off.

You can scaffold proven workflows in one command using **23 pure-YAML card templates** (`epic.py template list`), **9 governance mandate templates** (`epic.py mandate templates`), and **15 atomic multi-card loop blueprints** (including `hardened-epic`, `nested-program`, `autoresearch`, `lean-proof-campaign`, `research-discovery`, `knowledge-curator-loop`, `rigorous-design-loop`, `evaluator-optimizer`, and `verified-release`) via `epic.py blueprint apply` or the Dashboard **`+ Quick Add`** menu ([Templates, Blueprints & Decks Handbook](handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md)).

---

### 20. What are the control mechanisms for steering a running swarm or Metaswarm?

SwarmCNS separates **structural controls** (encoded up front) from **live runtime controls** (used while agents are running):

| Layer | Control Mechanism | How It Works |
| :--- | :--- | :--- |
| **Structural** | DAG sequencing & gates | `depends_on`, `stage:`, and `gate:` enforce parallelism and mandatory stops. |
| **Structural** | File scopes & Standing Rules | `owns_paths` and `_cns/EPIC.md` standing rules prevent overlaps and inject non-negotiable constraints into every `brief`. |
| **Structural** | Append-only decisions | `_cns/DECISIONS.md` locks rulings against silent reversal. |
| **Leader / Owner** | Global Pause / Resume | `epic.py board pause` / `resume` (or Dashboard / MCP `cns_pause` / `cns_resume`) blocks new claims across the Metaswarm; proved in `CnsControlSync.tla` so Pause always beats concurrent Resume. |
| **Leader / Owner** | Live Queue Reprioritization | Drag unclaimed Kanban cards (`expected_queue_rev` CAS) or add new cards; agents honor priority automatically (`QueuePrecedenceError`). |
| **Leader / Owner** | Owner Inbox & Attention Triage | Post standing directives in `_cns/OWNER_INBOX.md` (`Direct to You`) and triage items by `FYI` vs. `Decision / Reply Needed` with 1-click `Mark Read` and `🔔 Alerts`. |
| **Leader / Owner** | Multi-Repo Portfolio Control Plane | Monitor and steer multiple repositories from one Dashboard switcher (`site serve --repos ... --writable-repos ...`) with per-repo CSRF isolation. |
| **Humans & Agents** | Direct Messages, Comments & Follow-Ons | Message running agents (`Message @<agent>`), append timestamped `## Comments`, queue follow-on cards (`depends_on`), or `reclaim` stalled cards without mutating locked card bodies. |
| **Team Leader** | Multi-User Governance | Switch board policy (`open`, `moderated`, `leader_only`), moderate queued posts, mint 10-minute invites, `team kick`, or `team transfer-leader`. |
| **Every Participant** | Local Sovereignty & Backlog Shaping | Add/edit/reorder unclaimed cards (peer cards still pass `DangerousCardError` and canonical SHA-256 approval), message teammates, and adjust local CPU/RAM/sandbox limits or 24h quotas anytime. |

---

### 21. How do I chain two overnight or multi-epic swarms sequentially so Swarm B waits until Swarm A pushes and CI is green?

Use `depends_on:` for card-to-card dependencies inside one epic, and use **Swarm Chaining Sentinels** (`epic.py sentinel` or MCP `cns_sentinel_set` / `cns_sentinel_check`) when sequencing two separate overnight or multi-epic chats across external exit gates (push, green CI, and numbering offsets):

- **Upstream chat:** Writes an atomic gitignored sentinel under `.cns-board/sentinels/<slug>.json` only *after* commit, `git push`, and green CI — or writes `--status BLOCKED --error "..."` if stopped by an unresolvable error.
- **Downstream chat:** Touches zero files and runs zero Git commands while polling `sentinel check` (`0` = `READY` with `high_water_marks`, `2` = still waiting, `3` = `BLOCKED`).
- **Tool-agnostic prompts & Executive Chain Watcher:** SwarmCNS agents output copy-ready fresh-session launch prompts plus an optional read-only ~10-minute Executive Chain Watcher that monitors sentinels, board status, card counts, and CI without touching files or Git.

```sh
# Upstream chat: publish READY sentinel after push + green CI
python3 cns/epic.py sentinel set series-a --status READY --ci-green --hwm last_migration=0104

# Downstream chat: poll safely without touching Git or workspace files
python3 cns/epic.py sentinel check series-a --require-ci --verify-head
```

See [Chaining Overnight and Sequential Swarms With Sentinels](handbooks/LOCAL_METASWARM_HANDBOOK.md#chaining-overnight-and-sequential-swarms-with-sentinels).

---

### 22. What stops an agent from claiming "done" when later commits break or invalidate the evidence?

When a card transitions to `done` (via `epic.py release`, `epic.py status`, or `epic.py new --status done`), SwarmCNS computes a **content SHA-256 digest** for every local file or directory listed in the card's `evidence:` array and writes it into the card's `evidence_hashes:` front-matter map. Running `epic.py stale --strict` recomputes those SHA-256 digests and exits `1` on **either** a missing path **or** a modified file (alongside section-level SHA-256 bindings in `_cns/audit/claims.yaml` when the scientific audit overlay is used).

- **No silent hash laundering on `done -> done`:** Re-running `epic.py status <ID> done` on a card that is already `done` **preserves** its existing pinned `evidence_hashes` so an agent cannot quietly rewrite an evidence file and re-mark the card `done` to renew the hash. Deliberately updating pinned hashes requires an explicit `--rehash-evidence` flag (or `epic.py stale --backfill --rehash`), both of which append an audible `[EVIDENCE REHASHED: ...]` entry to `## History`.
- **Real command verification receipts (`epic.py verify`):** Instead of trusting a prose summary ("tests passed"), run `epic.py verify <ID> --epic <DIR> -- <CMD...>` to execute the test/build command directly (`shell=False`), write `Git HEAD`, exit code, timestamps, and stdout/stderr into `<epic>/evidence/verify-<ID>.log`, attach it to `evidence:`, and return the real exit code. Pair with `skeptic: { auto_on_done: true, require_evidence_files: true }` so Skeptic QA rejects prose-only summaries and any receipt with a non-zero exit code.
- **Legacy cards without hashes:** Pre-`v1.0.9` `done` cards with `evidence:` paths but no `evidence_hashes:` keep working cleanly without breaking CI — `stale --strict` emits a warning and Post-Upgrade Doctor (`DOC-07`, info-only) suggests running `epic.py stale --backfill` (pass `--require-hashes` with `--strict` if you want CI to enforce hashes on legacy cards). Once an epic's `EPIC.md` is explicitly closed (`status: complete` or `superseded`), epic-local `evidence/` artifacts and snapshots remain hash-locked forever while shared living repo files outside the epic (like `README.md` or `CHANGELOG.md`) are allowed to evolve in future epics without breaking CI.
- **External non-repo inputs (API responses, DB extracts, model outputs):** External URLs (`https://...`) and labels (`commit:`, `pr:`, `issue:`) are not fetched automatically. Pin external inputs into `<epic>/evidence/snapshots/` with `epic.py snapshot` so any later snapshot refresh changes the file hash and immediately marks dependent `done` cards stale.

```sh
# Execute a real verification command and attach a tamper-evident receipt to the card
python3 cns/epic.py verify S1-01 --epic specs/EPIC_001_APP -- pytest -q

# Verify strict epic integrity and cross-epic evidence SHA-256 freshness
python3 cns/epic.py validate --strict --epic specs/EPIC_001_APP
python3 cns/epic.py stale --strict

# Backfill SHA-256 evidence_hashes on legacy done cards
python3 cns/epic.py stale --backfill

# Pin an external non-repo input (API, DB, or model output) as a hash-tracked evidence artifact
python3 cns/epic.py snapshot api-rates --epic specs/EPIC_001_APP --from-file /tmp/rates.json --format json --source "https://api.example.com/v1/rates" --card S1-01
```

[↑ Back to Top](#table-of-contents)

---

## Agentic Memory, Extensibility & Rule Compatibility

### 23. Is SwarmCNS an agentic memory? How is it different from standalone agentic memory tools?

**Yes — SwarmCNS is a Git-native, work-integrated agentic memory.**

Standalone agentic memories typically store unstructured chat snippets in a vector database separate from your code and commits, allowing remembered "facts" to drift out of sync with reality. SwarmCNS anchors memory directly inside your versioned repository:

- **Structured, status-aware memory:** Every card records explicit `status`, `depends_on`, `decisions`, `## Key facts`, `## History`, and SHA-256 hash-bound `evidence` so agents rehydrate verified state instead of fuzzy summaries.
- **Append-only institutional memory:** `DECISIONS.md` preserves *why* choices were made (checked against `git HEAD`), while Rolling Phased Chat seals long sessions into searchable handoff capsules.
- **Composable optional modules (all off by default):** Snap in `theory`, `lean`, `experiments`, `releases`, `ops`, `github_bridge`, or `trackers` via `--with-module` when specialized memory, tracker sync, or workflow checks are needed ([modules/README.md](../modules/README.md)).
- **Zero-code & custom Streams:** Add unlimited topic Streams (CRM, Deferred Ideas, Research Notes, Watchlists, Outreach) or manage **zero-code** knowledge-base repositories ([Knowledge Base & Non-Code Handbook](handbooks/KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md)).

---

### 24. Can I use SwarmCNS alongside another agentic memory I already have without migrating everything?

**Yes — you do not need to migrate an existing agentic memory to adopt EOS.**

To prevent redundancy or drift alongside Mem0, Letta/MemGPT, Zep/Graphiti, Obsidian/Notion MCP, or OpenClaw/Claude memory files, add a clear **source-of-truth boundary rule** in your agent instructions:

- **SwarmCNS owns repo-scoped operational truth:** Active epics, cards, task statuses, claims/locks, `DECISIONS.md`, hash-bound evidence, and project streams. Never duplicate live task status into external memory.
- **Your external memory owns personal / cross-project context:** Preferences, writing style, cross-company contacts, broad domain libraries, or multi-repo archives.
- **Bridge cleanly via MCP:** A Chief of Staff agent can read your external memory for background context and drive SwarmCNS over `cns mcp serve` for repo operations, promoting items into SwarmCNS cards only when they become actionable project work.

---

### 25. How do SwarmCNS rules relate to my existing repo rules — and what happens if there is a conflict?

SwarmCNS never silently overwrites or deletes your existing `AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/`. Instead, [`instructions/CNS_AGENT_RULES.md`](../instructions/CNS_AGENT_RULES.md) and [`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](../instructions/ADOPT_EXISTING_REPO_PROMPT.md) separate mechanical SwarmCNS invariants from repository conventions and detect clashes proactively:

- **Mechanical schema inside `_cns/`:** Cards (`S1-01`, `BUG-04`) and append-only decisions (`D-YYYYMMDD-NN`) are always enforced by `epic.py validate --strict`.
- **Legacy specs stay in place:** Existing PRDs, RFCs, and ADRs stay where they are (`spec: ["docs/rfcs/auth.md"]`) with zero forced renames. For *new* epics and specs, SwarmCNS recommends unique-keyed names (`EPIC_<EEE>_<XXX>` and `<EEE>_<NNN>_<XXX>_<NAME>.md`) so parallel branches never collide.
- **Active conflict detection & linter:** Whenever an agent spots a rule clash (such as tracking checkboxes in `TODO.md` or rewriting `DECISIONS.md` in place), it surfaces the clash with a recommended resolution and asks your approval before editing rule files. You can also run the read-only conflict linter anytime ([Rules & Conflict Linter Handbook](handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md)):

```sh
# Lint repository rules for clashes (add --strict for CI, --include-global for user rules)
python3 cns/epic.py check-rules
python3 cns/epic.py check-rules --include-global --strict
```

---

### 26. What if different users in a shared Metaswarm have different personal rules or naming schemes?

SwarmCNS protects shared multi-user Metaswarms through a **4-Layer Precedence Stack** (highest priority first):

1. **Local Host Safety (Personal Sovereignty):** Each contributor's zero-trust protections (`~/.cns/bin/cns`, `verify-repo --strict`, container sandbox, `DangerousCardError`, local quotas) always protect their own machine and cannot be weakened by repo rules.
2. **SwarmCNS Mechanical Invariants (`epic.py` & `validate --strict`):** Card IDs (`CARD_ID_RE`), append-only decision IDs (`D-YYYYMMDD-NN`), required fields, `flock`/CAS locks, and `owns_paths` reservations are enforced mechanically so one user's personal habits cannot corrupt another's graph.
3. **Shared Repository Contract (One Standard Per Repo):** Committed in Git (`cns/cns_repo_config.yaml`, repo `AGENTS.md` / `CLAUDE.md`, `_cns/EPIC.md`, `_cns/DECISIONS.md`). Every participant follows the repository's single committed workflow and naming contract.
4. **Personal / Global User Rules:** Personal ergonomics, tone, and external memory rules apply everywhere they do not conflict with Layers 1–3; any clash defers immediately to Layers 2–3 inside that repository.

[↑ Back to Top](#table-of-contents)

---

## Everyday Workflow, Cost, Adoption & Licensing

### 27. Does core SwarmCNS cost money, call an LLM, or require a database or SaaS account?

**No — `$0` to run, zero LLM calls, zero database, zero SaaS.**

Core SwarmCNS (`cns/epic.py`, local Dashboard, and MCP server) is pure **Python 3.10+ stdlib + `PyYAML`** operating directly on plain Git-versioned Markdown and YAML files inside your repository. Your existing coding agents use their own models and subscriptions, and even the Dashboard's built-in Assistant Chat defaults to a **`$0` offline deterministic mode** (with optional BYO-LLM support for Ollama, LM Studio, OpenRouter, OpenAI, Anthropic, or Gemini configured strictly via environment-variable names).

---

### 28. Why can't I edit a card while an agent is working on it — and how do I steer a running agent?

If a human silently edits a card's scope or priority while an agent is mid-flight, the agent finishes the *old* spec while the tracker says something else — causing silent drift and wasted work.

SwarmCNS locks actively claimed cards against direct edits (`HTTP 409` in the Dashboard; cyan highlight) and gives you four non-destructive ways to steer running work:

- **Owner Inbox (`_cns/OWNER_INBOX.md` / Human Attention Inbox):** Drop a standing directive that the agent picks up cleanly at its next checkpoint.
- **Board Direct Message (`Message @<agent>`):** Send an in-thread note or course correction on `.cns-board/`.
- **Queue a Follow-On Card (`depends_on`):** Create the next card wired to run immediately after the current card completes.
- **Pause Switch (`cns board pause` / Dashboard Pause / MCP `cns_pause`):** Halt new claims and require active agents to check in before continuing.

---

### 29. How do I adopt SwarmCNS in an existing repo without rewriting my PRDs, RFCs, or roadmaps?

You do not need to rename or rewrite any existing documentation:

```sh
# Install SwarmCNS into your existing repository without touching existing docs or AGENTS.md
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo
```

1. **Install SwarmCNS** using the command above.
2. **Wire `cns/CNS_AGENT_RULES.md`** into your agent instruction file (`AGENTS.md`, `CLAUDE.md`, or `.cursor/rules/cns.mdc`).
3. **Paste [`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](../instructions/ADOPT_EXISTING_REPO_PROMPT.md)** into your coding agent. Its 3-phase workflow inventories your existing PRDs, RFCs, ADRs, and roadmaps in place and maps active work into SwarmCNS epics without breaking file paths.

---

### 30. Does SwarmCNS work with Cloud Agents (Cursor Cloud, Codex Cloud, Codespaces) and cloud GPU/Docker nodes?

**Yes.** SwarmCNS detects native Cloud Agents (**Cognition Devin** `devin-cloud`, **OpenHands** `openhands-cloud`, Grok Build / Cursor Cloud, OpenAI Codex Cloud, GitHub Codespaces) and hardened cloud Docker or GPU worker containers automatically via root-owned container markers — satisfying the multi-user joiner sandbox requirement while enforcing `verify-repo`, `DangerousCardError`, and local quotas. See [examples/integrations/devin-cns-integration.md](../examples/integrations/devin-cns-integration.md), [examples/zero-trust-sandbox/README.md](../examples/zero-trust-sandbox/README.md), the [Cloud Workers & Sandbox Handbook](handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md), and the [Autonomous Bot Fleet & Company Ops Handbook](handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md) for distributed multi-bot sync (`pull -> claim -> commit -> push + board sync`) and external DB/SaaS patterns.

---

### 31. How can I publish a public Metaswarm status page or embeddable progress widget without exposing my local Dashboard?

The local writable Dashboard (`epic.py site serve`) binds strictly to loopback (`127.0.0.1`, `localhost`, `::1`) and must never be exposed to the public internet. To share read-only progress externally, choose either static snapshots or the allowlist-only public embed portal ([Community Swarm Portal Handbook](handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)):

```sh
# 1. Generate a collaborator-safe static HTML snapshot (private streams omitted)
python3 cns/epic.py site build --out .cns-site-shared --exclude-private

# 2. Export an allowlist-only public status JSON + zero-CDN Shadow-DOM embed widget
python3 cns/epic.py site export-public --out .cns-public --with-embed
```

`site export-public --with-embed` (also available via the **`Embed`** button in the Dashboard's 3-mode Live Visual Progress Map) emits allowlist-only `public-status.json`, zero-CDN Shadow-DOM `cns-widget.js` (`<cns-progress-map>`), and CSP-hardened `embed.html` with optional `https://` Apply-to-Join CTA — stripping `board` messages, `owner_inbox`, `repo_root`, `ops`, emails, and PII. Contributors can also apply via SSH proof-of-possession (`epic.py team apply`).

---

### 32. Does using SwarmCNS in my private or commercial repository affect my code's license?

**No.** SwarmCNS core is **Fair Source (`FSL-1.1-Apache-2.0`)** — free for unlimited internal commercial and personal use, automatically converting to **`Apache-2.0`** after 2 years (see [fsl.software](https://fsl.software) and [fair.io](https://fair.io)).

- **Personal & commercial repositories remain completely yours:** Installing and running SwarmCNS inside a private or proprietary commercial repository does **not** affect your application's license.
- **`Apache-2.0` Edge Components:** Repo-touching CI Actions (`actions/cns-proof-check/`), IDE plugins (`plugins/`), skills, and CI templates (`examples/ci/`) are **`Apache-2.0`**.
- **Historical Releases (`<= v1.10.x`):** Releases `<= v1.10.x` published under the legacy name (`novaspivack/eos`) remain irrevocably **`AGPL-3.0-only`**.
- **Commercial Licenses:** Separate commercial licenses (for OEM embedding, proprietary derivatives, or hosted commercial offerings) are available from Nova Spivack.

[↑ Back to Top](#table-of-contents)

---

## Dashboard Localization, Pop-Outs & Live Multi-Swarm Steering

### 33. Does the SwarmCNS Dashboard support multiple languages and right-to-left (RTL) layouts — including offline static builds?

**Yes — 14 languages with full RTL layout support across live and offline static Dashboards.**

The SwarmCNS Dashboard localizes every UI label, status chip, navigation tab, and modal across **14 languages**: English (`en`), Spanish (`es`), French (`fr`), German (`de`), Portuguese (`pt`), Japanese (`ja`), Simplified Chinese (`zh`), Traditional Chinese (`zh-TW`), Arabic (`ar`), Korean (`ko`), Hindi (`hi`), Italian (`it`), Dutch (`nl`), and Hebrew (`he`).

- **Always-available Settings Language Switcher:** Click the **Settings** control in the Dashboard header to switch languages anytime across writable `site serve --writable`, read-only `site serve`, and offline single-file `site build` exports. Your selection persists in `localStorage` and boots cleanly before first paint.
- **Full RTL support (`ar` / `he`):** Selecting Arabic or Hebrew switches document direction to `dir="rtl"` and mirrors layout geometry, sidebars, drawers, and controls cleanly.

```sh
# Generate an offline static Dashboard with all 14 language bundles included
python3 cns/epic.py site build --out .cns-site --exclude-private
```

---

### 34. Can I pop out Dashboard tabs onto a second monitor and keep everything synced live?

**Yes — any major Dashboard tab (including optional Modules) pops out into its own window with live cross-window sync.**

Click **`↗ Pop Out`** beside **`Collapse All`** to open the active tab in a streamlined secondary window tailored for multi-monitor setups, and click **`↙ Dock Back`** whenever you want to return to the main view.

- **Instant state synchronization:** Changes to **theme**, **14-language locale**, **card edits/moves**, and **Cross-Session Board posts** propagate live across all open Dashboard windows on the same origin via `BroadcastChannel` (with a `localStorage` event fallback).

---

### 35. How do `board post --to-epic`, `board watch --wake-on-message`, and `--role program-lead` coordinate live swarms without burning tokens?

SwarmCNS pairs targeted cross-swarm routing with zero-token file watching and an optional interactive supervisory mode:

- **Direct-to-Live-Swarm Messaging (`board post --to-epic`):** Route a directive straight to whichever coordinator or session currently holds cards on `<EPIC_ID>` without looking up individual agent handles first (add `--allow-offline` to queue to `@all` if no session is active yet).
- **Zero-Token Reactive Wakeup (`board watch --wake-on-message`):** Polls `.cns-board/` via pure-stdlib `os.stat()` using **zero LLM tokens**, exiting immediately with exit code `12` (`NEW_BOARD_MESSAGE`) when matching unread messages arrive (or `0` after `--timeout`, default `300s`).
- **Optional Interactive Program Orchestrator (`--role program-lead`):** When running `>= 2` concurrent or Sentinel-chained swarms, you can optionally run a supervisory `--role program-lead` chat that stays read-only on source files while steering swarms and mirroring updates between chat and the Dashboard ([Program Orchestrator Handbook](handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md)).

```sh
# 1. Route a high-priority directive directly to the active swarm on an epic
python3 cns/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_APP --kind directive --priority high --message "Pause merge until schema migration lands"

# 2. Wait silently (0 LLM tokens) until an unread message wakes the session (exit 12)
python3 cns/epic.py board watch --agent program-lead --wake-on-message --timeout 300
```

---

### 36. How do I eliminate terminal permission-prompt fatigue — and how do I connect Grok Bot to my live SwarmCNS board?

Both setups are documented step by step in [Agent Terminal Permissions & Command Allowlists](AGENT_PERMISSIONS.md):

- **Stop terminal prompt fatigue safely:** Configure the **Defensive Allow + Defensive Deny** starter pack for **Antigravity**, **Claude Code**, **Codex CLI**, **Cursor / Grok Build**, and **Windsurf**. Safe `cns/epic.py`, `~/.cns/bin/cns`, and everyday `git` prefixes run smoothly while destructive `rm`/`git` flags, inline script heredocs (`python3 - <<'PY'`), and SwarmCNS human-only security escapes remain blocked or prompt-gated.
- **Connect Grok Bot to your live SwarmCNS board:** Because Grok Bot runs on its own cloud computer (meaning cloud `Command` custom connectors fail with `spawn ... ENOENT` and `Remote HTTPS` does not apply to SwarmCNS's local `stdio` server), install the Grok Bot desktop app on your machine (`Settings -> Computer`), add a read-only **Auto-review Allow** rule, and connect via either the local Board CLI or local stdio MCP (`--profile readonly`) — or point it at public GitHub raw files and the Releases API when no local checkout is needed ([Connecting Grok Bot to Your Live SwarmCNS Board](AGENT_PERMISSIONS.md#connecting-grok-bot-to-your-live-swarmcns-board)).

```sh
# Local read-only Board CLI and stdio MCP server for Grok Bot desktop execution
~/.cns/bin/cns --repo /path/to/repo board read
~/.cns/bin/cns --repo /path/to/repo mcp serve --profile readonly
```

[↑ Back to Top](#table-of-contents)

---

## Ecosystem Bridges, Webhooks, IDE Plugins & OpenResearch

### 37. Can I connect SwarmCNS to Zapier, IFTTT, n8n, Make, Slack, Discord, Linear, Jira, or approve escalations from my phone?

**Yes — with zero open laptop ports and zero extra Python dependencies.**

- **Outbound Signed Webhooks (`epic.py notify`):** Put your webhook URLs in strictly gitignored `.cns-local/webhooks.yaml` (mode `0600`) or `~/.cns/webhooks.yaml`. SwarmCNS formats payloads natively for `generic`, `zapier`, `ifttt`, `slack`, and `discord`, signs every request with `X-SwarmCNS-Signature-256` HMAC-SHA256 when `secret_env` is configured, and enforces a Lean 4–verified SSRF policy (`https://`-only, zero embedded credentials, private/loopback/metadata IPs blocked by default). When no `webhooks.yaml` exists, SwarmCNS makes zero network calls.
- **Inbound Zero-Port Intake (`examples/ci/cns-intake.yml`):** Any automation tool (Zapier, IFTTT, n8n, Make, Stripe, Sentry, Linear, Jira) can trigger GitHub `repository_dispatch` (`event_type: cns-intake`) to create fenced `todo` cards (`<untrusted_external_intake>`, `created_by: external-webhook`), append Owner Inbox notes, or pin `epic.py snapshot` artifacts without ever exposing your laptop to the internet.
- **Two-Way Mobile Approval Relay:** Pair signed outbound webhooks (`needs_human_decision`, `budget_exceeded`, `paused`) with an OpenClaw Telegram/Slack/WhatsApp relay connected to `~/.cns/bin/cns mcp serve --profile cos` to approve escalations or pause/resume swarms from your phone while keeping Master Policy ceilings intact ([Webhooks & Automation Bridges Handbook](handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md)).

```sh
# Inspect local webhook targets (URLs redacted, zero network calls) and test dry-run
python3 cns/epic.py notify status
python3 cns/epic.py notify test --dry-run
```

---

### 38. Is there an official SwarmCNS plugin for Antigravity, Claude Code, Cursor, or Codex?

**Yes — SwarmCNS ships an official Antigravity plugin bundle (`plugins/antigravity-swarmcns/`) plus a pure-stdlib multi-IDE installer (`scripts/install_plugin.py`).**

It installs `~/.cns/bin/cns mcp serve --profile cos`, `17` native `/cns*` slash commands (`/cns`, `/cns-status`, `/cns-next`, `/cns-card`, `/cns-bug`, `/cns-plan`, `/cns-design`, `/cns-flow`, `/cns-panel`, `/cns-govern`, `/cns-autopilot`, `/cns-crucible`, `/cns-audit`, `/cns-harden`, `/cns-rewind`, `/cns-ship`, `/cns-top`) backed by `18` on-demand `Apache-2.0` skills (zero always-on context bloat), the `PreToolUse` mechanical card guard (`cns_card_guard.py`), and a lean `check-rules --strict`-clean pointer rule without ever clobbering existing IDE settings ([IDE Plugins & GitHub Bridge Handbook](handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)):

```sh
# Preview or install for Antigravity, Claude Code, Cursor, or Codex
python3 /path/to/swarmcns/scripts/install_plugin.py --target antigravity --dry-run
python3 /path/to/swarmcns/scripts/install_plugin.py --target antigravity
```

---

### 39. How does two-way GitHub Issues & PR verification receipt sync work?

Enable the optional zero-dependency `github_bridge` module and copy `examples/ci/cns-github-bridge.yml` into `.github/workflows/`:

- **GitHub Issues → SwarmCNS Cards (`epic.py gh import-issue`):** Deterministically converts labeled GitHub Issue JSON into fenced SwarmCNS cards (`external_refs`, `<untrusted_external>`) with idempotent deduplication by issue URL so re-labeling updates instead of duplicating.
- **SwarmCNS Receipts → PR Comments (`epic.py gh format-pr-comment`):** Renders an idempotent PR status table (`<!-- eos-pr-summary -->`) citing card statuses, SHA-256 `evidence_hashes`, and attached `epic.py verify` PASS/FAIL exit-code receipts.
- **Read-Only Sync Plan (`epic.py gh sync-plan`):** Compares GitHub Issues against epic cards (`to_create`, `already_linked`, `closed_in_eos_open_in_gh`, `closed_in_gh_open_in_eos`) without mutating files.

```sh
# Enable github_bridge on an existing repo
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/repo --upgrade --with-module github_bridge
```

See the [IDE Plugins & GitHub Bridge Handbook](handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md).

---

### 40. How does SwarmCNS pair with `alphaXiv/OpenResearch` (`orx`) and scientific research swarms?

SwarmCNS and `alphaXiv/OpenResearch` (`orx`) sit at clean, complementary layers with zero overlap:

- **`orx` owns** literature search (alphaXiv/bioRxiv/PubMed), local SQL experiment trees, GPU job dispatch (Slurm/K8s/Modal/Ray/HF Jobs), and per-run worktree swarms.
- **SwarmCNS owns** the surrounding Git repository's append-only scientific/architectural rulings (`DECISIONS.md`), SHA-256 evidence & paper-claim freshness (`epic.py snapshot` + `stale --strict`), optional `experiments` / `lean` / `theory` modules, and multi-researcher Metaswarm governance.
- Register `~/.cns/bin/cns mcp serve --profile cos` alongside `orx` and pin winning `orx` run outputs (`artifacts/*.json`, metrics, plots) via `epic.py snapshot` so any newer experiment run automatically flags dependent paper claims stale ([OpenResearch & Scientific Swarms Handbook](handbooks/OPENRESEARCH_AND_SCIENTIFIC_SWARMS_HANDBOOK.md)).

---

### 41. How do I sync Jira, Linear, Trello, Notion, or Salesforce/HubSpot CRM items without bloating Git or leaking PII?

Enable the optional zero-dependency, zero-network `trackers` module (`--with-module trackers`). Your tracker or CRM stays the System of Record while SwarmCNS imports only a filtered active working set via `epic.py sync` ([Tracker & CRM Bridge Handbook](handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md)):

- **Hard working-set caps & thin cards:** `epic.py sync plan` and `sync import` cap each batch (`--limit 25` default, `100` ceiling, fail-closed `deny_over_limit`), truncate summaries to `<= 4096` characters, ignore comment threads and binary attachments, and deduplicate idempotently via `external_refs` and `<provider>:<external_id>` tags.
- **Prompt-injection fencing & PII guard:** Imported text is fenced inside `<untrusted_external>` with reserved SwarmCNS Markdown headings neutralized and `created_by: external-sync` quarantine applied. Raw emails, phone numbers, SSNs, street addresses, credit cards, and API tokens are blocked fail-closed from tracked public streams (`deny_pii_or_secret`); only untracked, gitignored private streams with explicit `--allow-pii-private` may ingest unredacted CRM PII.
- **Compact status & receipt export:** Run `epic.py sync export-status` to emit a concise status table citing `external_refs`, SHA-256 `evidence_hashes`, and `epic.py verify` PASS/FAIL receipts.

```sh
# 1. Enable the trackers module and preview a filtered Jira export without mutating disk
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/repo --upgrade --with-module trackers
python3 cns/epic.py sync plan --provider jira --epic specs/EPIC_001_APP --from-file /tmp/jira-working-set.json --limit 25

# 2. Import thin quarantined cards and export verification receipts
python3 cns/epic.py sync import --provider jira --epic specs/EPIC_001_APP --from-file /tmp/jira-working-set.json --limit 25
python3 cns/epic.py sync export-status --provider jira --epic specs/EPIC_001_APP --json
```

---

### 42. What happens if I fork a conversation (`/fork` in Antigravity or CLI `/fork`) while a card is claimed?

A forked chat starts with a new `session_id` while inheriting the parent chat's transcript memory of previously claimed cards and `--agent` handles. SwarmCNS prevents accidental self-collisions with mechanical `session_id` fencing (`ForkedSessionError`, CLI exit code `2`) paired with explicit **Conversation Forking Discipline** rules ([Local Metaswarm Handbook](handbooks/LOCAL_METASWARM_HANDBOOK.md#conversation-forking-safety-fork--forkedsessionerror)):

- **Mechanical fencing (`evaluate_forked_session_gate`):** When a card records a `claimed_session_id` and a forked session re-claims, expands `--owns-paths`, or runs `release` under the same `--agent` handle with a different `session_id`, SwarmCNS refuses the mutation (`ForkedSessionError`). Legacy cards and callers without a `session_id` remain 100% backward-compatible.
- **Safe workflow after forking:** Inspect `epic.py board presence`, `git status`, and `git worktree list` first, adopt a fresh `--agent` handle (such as `ag-fork-01`), pick an unclaimed ready card, and run `epic.py reclaim` only if the parent conversation actually crashed or closed.

---

### 43. How does SwarmCNS catch an agent stuck in a failing tool or command retry loop?

In addition to presence heartbeats, claim age, and `owner_pid`, `assess_card_liveness()` inspects a bounded `64 KB` tail of the active local JSONL session transcript (Antigravity, Claude Code, or Codex) via `detect_transcript_retry_loop()` ([Local Metaswarm Handbook](handbooks/LOCAL_METASWARM_HANDBOOK.md#transcript-retry-loop-stall-detection)):

- **Early stall detection even while `pid_alive` is `True`:** If the agent hits `reclaim.retry_loop_threshold` (default `5`; set `0` to disable) consecutive identical failing tool or command calls, SwarmCNS overrides `transcript_fresh` and flags the card as stalled before daily token or cost caps burn out.
- **Zero false positives on recovery:** Any successful tool/command result or distinct error signature immediately resets the consecutive failure streak to zero.
- **Safe recovery:** `epic.py reclaim --sweep` transitions clean retry-looping claims to `todo` and moves dirty working-tree claims to `blocked` so uncommitted edits are never lost.

---

### 44. How does SwarmCNS prevent private cards or local CRM streams from leaking into Git?

SwarmCNS enforces fail-closed privacy guardrails in `framework/cns_privacy.py` (formally verified in `CardPrivacyGateMatrix.lean`):

- **Policy-driven routing:** Configure `privacy:` rules (`force_private_categories`, `force_private_streams`, `force_private_tags`) in `cns/cns_repo_config.yaml` or gitignored `.cns-local/privacy_policy.yaml` (`0600`) so private work routes into gitignored `private: true` streams automatically.
- **Pre-push checks & Git hooks:** Run `epic.py check-privacy --strict` (also surfaced as `DOC-11` in `epic.py doctor`) or install non-destructive Git hooks via `epic.py privacy install-hook --pre-commit --pre-push` to block staged or tracked `visibility: private` cards before they reach a remote.
- **One-step remediation:** Move an accidentally tracked private card into a verified gitignored private stream via `epic.py privacy move <CARD> --to-stream <private-stream>` or the Dashboard **Move to Private Stream** modal (**Private** / **Tracked** badges and **Privacy Risk Alert** banner).

```sh
# Audit private streams and install idempotent pre-commit / pre-push privacy hooks
python3 cns/epic.py check-privacy --strict
python3 cns/epic.py privacy install-hook --pre-commit --pre-push
```

---

### 45. How do I inspect uncommitted work left behind when a card is reclaimed (`epic.py diff`)?

When an agent crashes or stalls with dirty uncommitted files, `epic.py reclaim` preserves those edits by moving the card to `blocked` and optionally captures a bounded, secret-redacted snapshot under gitignored `.cns-local/reclaim-diffs/` (`0600`):

- **Local-only inspection:** Run `epic.py diff <CARD>` (or `epic.py reclaim --diff`), call MCP `cns_get_card_dirty_diff` (`readonly` tier), or open the collapsible **Dirty Worktree Diff** drawer inside the Dashboard Card Inspector (`GET /api/card/dirty-diff`).
- **Hard redaction & isolation:** Sensitive files (`.env*`, private keys, keystores) are replaced with `[SENSITIVE FILE — CONTENT REDACTED]`, inline token patterns are masked to `[REDACTED_SECRET]`, and AST ratchets guarantee raw diff hunks never enter Git-tracked card files, `site build`, or `site export-public`.

```sh
# Reclaim with local dirty-diff capture or inspect an existing card's dirty worktree diff
python3 cns/epic.py reclaim S1-01 --epic specs/EPIC_001_APP --diff
python3 cns/epic.py diff S1-01 --epic specs/EPIC_001_APP
```

---

### 46. How does SwarmCNS integrate with Cognition Devin and keep promoted backlog cards in sync?

- **First-class Cognition Devin (`--client devin`):** Generate Devin MCP config with `cns mcp config --client devin --profile cos`, copy the 16 KiB-safe `AGENTS.md` snippet, Devin Playbook, and Pre-Tool/Pre-Push hooks from [`examples/integrations/devin-cns-integration.md`](../examples/integrations/devin-cns-integration.md), and run the offline multi-agent demo (`examples/collision-lab/devin_cross_agent_demo.py`). Inside verified containers, `cns sandbox status` reports `"devin-cloud"` in `cloud_agent_hints` without allowing environment-variable spoofing on bare metal.
- **Atomic card promotion & reconciliation:** Promote deferred ideas into active epics with `epic.py promote <SRC_CARD> --from-epic <SRC> --to-epic <DEST>` (or MCP `cns_promote_card`), which writes `promoted_from:` backlinks and atomically marks the source card `status: moved` (`moved_to:`), verified across epics by `epic.py stale --check-backlog` and Doctor `DOC-12`.

```sh
# Atomically promote a deferred idea and verify cross-epic backlog reconciliation
python3 cns/epic.py promote IDE-01 --from-epic specs/EPIC_001_IDE --to-epic specs/EPIC_001_APP
python3 cns/epic.py stale --strict --check-backlog
```

---

### 47. How do SwarmCNS Proof Packets and the 5-line `Verified by SwarmCNS` GitHub PR Check work?

`framework/cns_proof.py` (`evaluate_pr_proof_gate()`, formally verified in `PrProofGateMatrix.lean` across 256 states) checks every Pull Request against linked SwarmCNS cards, declared `owns_paths`, non-bypassable `security.protected_paths`, SHA-256 `verify-*.log` receipts, post-verify `Git HEAD` drift, and optional `Writer != Auditor` sign-off:

- **Local CLI, `github_bridge` & MCP:** Run `epic.py check-pr --strict` (available in core SwarmCNS even without `github_bridge`), `epic.py gh check-pr --strict`, or read-only MCP `cns_check_pr_proof` (`readonly` tier).
- **5-line GitHub Actions workflow:** Call `swarmcns/swarmcns/.github/workflows/cns-pr-proof-reusable.yml@v2` (backed by `actions/cns-proof-check/action.yml` and safe two-stage `workflow_run` fork-PR comments in [`examples/ci/cns-pr-proof-fork-comment.yml`](../examples/ci/cns-pr-proof-fork-comment.yml)) while Doctor `DOC-13` audits workflows for shallow checkouts (`fetch-depth: 0` missing) or unsafe `pull_request_target` patterns.

```sh
# Run the PR Proof Gate locally before pushing or opening a PR
python3 cns/epic.py check-pr --strict
```

---

### 48. How does 10-second onboarding (`cns init`) work safely without clobbering existing files?

Run `uvx swarmcns init` (or `cns init`, backed by `framework/cns_init.py` and `InitSafetyGateMatrix.lean`) to inspect your repository and wire SwarmCNS in one step:

- **Read-only X-Ray by default:** `cns init --dry-run` inspects project docs, existing IDE configurations, and `check-rules` hygiene without modifying disk; scanning source `TODO`/`FIXME` comments is strictly opt-in (`--scan-todos`) and secret-redacted.
- **Reversible markers & `--uninstall`:** Injected rule blocks are wrapped in `<!-- cns:start --> ... <!-- cns:end -->` across Antigravity, Claude Code, Cursor, Codex, OpenCode (`opencode.md`), Cline (`.clinerules`), Roo Code (`.roo/rules/cns.md`), Windsurf (`.windsurfrules`), and Devin without clobbering existing instructions, checked by Doctor `DOC-14`, and cleanly removable via `cns init --uninstall` (while preserving `specs/`).

```sh
# Preview safe repo X-Ray and planned reversible rule markers without writing files
python3 cns/epic.py init --dry-run
```

---

### 49. How do Zero-CDN Animated Build Replays (`cns replay`) and privacy-filtered `cns://` MCP resources protect sensitive data?

Both public build artifacts and read-only MCP resources enforce fail-closed privacy filters (`ReplayExportFilterMatrix.lean` and `McpResourcePrivacyMatrix.lean`):

- **Zero-CDN Build Replays (`framework/cns_replay.py`):** Run `epic.py replay --out build-replay.html --svg-out build-replay.svg` (or use the Dashboard **Export Replay** modal) to generate a single-file strict-CSP interactive build movie and crisp 1200×630 summary SVG card — automatically excluding `visibility: private` cards, private streams, `ops` streams, `.cns-local/`, and Git emails (and keeping token/USD totals opt-in via `--include-cost`).
- **8 privacy-filtered `cns://` MCP resources:** Read `cns://overview`, `cns://board`, `cns://trust`, `cns://usage`, `cns://decisions`, `cns://proof-packets`, `cns://active-scope`, and `cns://finops` safely without exposing private streams or host `repo_root` paths.

```sh
# Export a zero-CDN interactive build replay HTML movie and 1200x630 summary SVG card
python3 cns/epic.py replay --out .cns-site/build-replay.html --svg-out .cns-site/build-replay.svg
```

---

### 50. How does Cross-Model Adversarial Verification (`Writer != Auditor`) work, and how do I import Sentry, Datadog, or CI logs?

- **Opt-in Cross-Model Verification (`CrossModelAuditGateMatrix.lean`):** Defaults to `skeptic.require_different_model_family: false` for zero single-provider friction (surfacing a non-blocking `Same-Model Self-Audit` notice in Proof Packets). Enable `skeptic.require_different_model_family: true` in `cns/cns_repo_config.yaml` (or during `cns init --cross-model`, and lockable via Master/Parent Policy) with optional `allowed_writer_models`, `allowed_auditor_models`, and `recommended_auditor_model` / `recommended_pairings` to require distinct writer and auditor model families mechanically.
- **Zero-network Observability Intake (`modules/trackers/observability.py`):** Enable `--with-module trackers` and run `epic.py sync plan|import --provider sentry|datadog|ci-log` to convert crash dumps or failed CI logs into quarantined `BUG-*` cards with DSN/cookie/auth-header/stack-trace scrubbing and scrubbed `cns snapshot` evidence pinning.

```sh
# Preview quarantined BUG-* card creation from a Sentry export or CI log
python3 cns/epic.py sync plan --provider sentry --epic specs/EPIC_001_APP --from-file sentry-events.json
```

[↑ Back to Top](#table-of-contents)

---

## Native Worktrees, `cns rewind`, `cns top` & Empirical FinOps

### 51. How do native Git worktrees and IDE auto-discovery (`cns worktree`) prevent split-brain state?

`framework/cns_worktree.py` discovers linked worktrees across **Antigravity** (including `swarm-` branches), **Claude Code**, **Cursor**, **Devin**, and manual `git worktree` checkouts via `git worktree list --porcelain -z`, while routing every `_cns/` and `.cns-board/` write onto the primary checkout via `git rev-parse --git-common-dir`.

- **Safe allowlist & squash-merge gating:** Spawned sibling worktrees can copy opt-in files from symlink-safe `.cns-local/worktree_env_allowlist` without copying secrets blindly, verify squash-merged branches on Git `< 2.38` (`cherry`/`patch-id`) and `>= 2.38` (`merge-tree --write-tree`), detect split-brain `_cns/` edits via `DOC-08`, and clean up merged trees via `epic.py worktree gc --dry-run | --confirm` (never `git worktree remove --force`). See [Worktree & `cns rewind` Handbook](handbooks/WORKTREE_AND_REWIND_HANDBOOK.md).

```sh
# Claim with a sibling worktree, inspect IDE worktrees, and preview safe cleanup
python3 cns/epic.py claim S1-01 --agent worker-1 --epic specs/EPIC_001_APP --worktree auto
python3 cns/epic.py worktree list
python3 cns/epic.py worktree gc --dry-run
```

---

### 52. How does `cns rewind` roll back failed attempts and build Negative Memory safely?

Every `epic.py claim` stamps a lightweight `refs/eos/pre-claim/<EPIC>/<CARD>/epoch_<N>` ref and an atomic `0600` pre-claim untracked-file manifest. When an attempt fails, `epic.py rewind` archives bounded secret-redacted diffs and failing `verify-*.log` tails into `.cns-local/attempts/` (`0600`) **before** resetting to the pre-claim ref, cleans only post-claim regular non-symlink files (never running blind `git clean -fd`), invalidates stale `evidence_hashes`, logs `rework_rewind`, and appends a host-path-stripped, secret-redacted `## Prior Attempt Summary (Do Not Repeat)` entry (kept strictly local on `visibility: private` cards).

```sh
# Archive diagnostics and rewind a failed attempt to its pre-claim state
python3 cns/epic.py rewind S1-01 --epic specs/EPIC_001_APP --reason "Middleware deadlock" --failure-category test_failure
```

---

### 53. What is `cns top` and how does it run without extra dependencies or LLM tokens?

`epic.py top` (`framework/cns_top.py`) is a pure Python 3.10+ stdlib Terminal Control Room (`curses` + VT100 fallback + `--once --json`, `--plain`, and `--status-line` modes) with `os.stat()`-gated snapshot caching (`0` LLM tokens while idle) and mandatory `sanitize_terminal_text()` stripping ANSI/OSC-52/BiDi sequences across every render path. Interactive shortcuts (`[p]` Pause/Resume, `[r]` Reclaim, `[d]` Dirty Diff, `[m]` 1-line directive, `[l]` FinOps Leaderboard, `[q]` Quit) are gated by `evaluate_top_action_gate()` (`TopControlGateMatrix.lean`). See [Terminal Control Room & FinOps Handbook](handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md).

```sh
# Launch interactive TUI or print a single JSON / shell status-line frame
python3 cns/epic.py top
python3 cns/epic.py top --once --json
```

---

### 54. How does Empirical FinOps (`cns usage`) work, and how do I override pricing or use subscription/local modes?

`framework/cns_finops.py` and `framework/cns_finops_parsers.py` track **Verified Done**, **Rework** (`rework_reclaim`, `rework_verify_fail`, `rework_rewind`, `abandoned`), and **Unattributed** spend in gitignored `.cns-local/usage_ledger.json` (`0600`) via `epic.py usage record` or strictly opt-in bounded `epic.py usage ingest` (Claude Code and Codex JSONL logs only; never touches `.pb` or SQLite).

- **Pricing overrides & modes:** Define exact rates or set `"billing_mode": "subscription"` or `"local"` (`$0.00`) in `.cns-local/pricing.json` (per-repo) or `~/.cns/pricing.json` (user-global), audited for `0600` hygiene and staleness by Doctor `DOC-15`. Share anonymized metrics safely with `epic.py usage leaderboard --share-card` or MCP `cns://finops`.

```sh
# Opt in to ingesting recent local logs and inspect the FinOps leaderboard
python3 cns/epic.py usage ingest --tool all --since 48 --dry-run
python3 cns/epic.py usage leaderboard --share-card
```

---

### 55. How does opt-in signed commit verification work?

Both `security.require_signed_commits` and `pr_proof.require_signed_commits` default to **`false`** so solo developers experience zero signing friction. When set to `true` (or passed via `epic.py check-pr --require-signed-commits`), SwarmCNS runs pure-stdlib `git verify-commit --raw` (GPG, SSH, and X.509 signatures) to fail closed on unsigned or untrusted commits during `release --status done`, `validate --strict` (for `DECISIONS.md`, `EPIC.md`, and `cns_repo_config.yaml`), and `check-pr --strict`.

---

### 56. What are count-only diffstats on `reclaim` and `rewind`, and why do they omit filenames?

When `epic.py reclaim` or `epic.py rewind` logs recovery history in a Git-tracked card, it appends a 1-line count-only summary such as `diffstat: 3 files changed, +42/-18`. Omitting filenames and raw diff hunks prevents sensitive local file names or secrets from leaking into committed `_cns/work/` files, while full secret-redacted diffs remain accessible locally via `epic.py diff`, `.cns-local/attempts/`, and `cns top` (`[d]`).

[↑ Back to Top](#table-of-contents)

---

## Hybrid Recall, `wake_on:` Triggers, Bake-Offs, Factory Rooms & Sim-Lab

### 57. How does `cns recall` find past decisions and negative memory without leaking private streams?

`framework/cns_recall.py` maintains a local-only SQLite FTS5 index (`.cns-local/recall_index.sqlite`, `0o600`, symlink-guarded with `O_NOFOLLOW`) partitioned into separate `fts_public` and `fts_private` tables, paired with 45-day recency decay (`--no-decay` to disable) and bounded 2-hop graph traversal. When `exclude_private=True` is active (including `cns_recall_related` MCP calls and `--exclude-private`), queries only touch `fts_public`, re-check live `privacy_policy.yaml` rules, and strip private vertices before BFS so `A(pub) -> B(priv) -> C(pub)` never leaks private BM25 IDF weights, snippets, or intermediate nodes ([Recall, Triggers & Bake-Off Handbook](handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md)).

```sh
# Query local recall across Shipped, Active, Waiting, Standing Decisions & Negative Memory
python3 cns/epic.py recall "auth token" --limit 12
```

---

### 58. Can `wake_on:` triggers auto-claim or mutate cards without human approval?

**No — never.** `framework/cns_triggers.py` evaluates `wake_on:` conditions (`date`, `epic_complete`, `card_done`, `git_tag`, `sentinel_ready`, `snoozed_until`, `mode: any|all`) strictly read-only (`WakeOnTriggerGateMatrix.lean`). Fired conditions surface as `⚡` wake candidates in Doctor **`DOC-16`** and the Dashboard (`GET /api/wake-triggers`), requiring explicit human confirmation (**Wake to Todo** or **Snooze 7d**) before a card returns to the ready queue.

---

### 59. How does `cns bakeoff` compare two models or role stacks fairly?

`framework/cns_bakeoff.py` supports both zero-runner grading (`cns bakeoff compare <run_a> <run_b>`) across existing worktrees/branches sharing `card_uid` and base SHA, and sequential isolated execution (`cns bakeoff run`) from the exact same `--base-ref`. Runner environments strip host credentials (`GH_TOKEN`, `GITHUB_TOKEN`, `SSH_AUTH_SOCK`, `SSH_AGENT_PID`), `BakeoffDispatchGateMatrix.lean` blocks private cards from external runners, and outputs render as privacy-scrubbed `1200×630` dark-mode SVG and Markdown scorecards stored in `.cns-local/bakeoffs/` (`0o600`).

```sh
# Compare two isolated role-stack worktrees from the same base commit
python3 cns/epic.py bakeoff compare ../wt-a ../wt-b --card S1-01 --epic specs/EPIC_001_APP
```

---

### 60. How do Holdout Scenarios, Typed Personas, and Live `#epic` Factory Rooms work?

- **Holdout Scenarios (`holdout:` + `verify --holdout`):** Declare read-only evaluation paths under `holdout.paths` in `cns/cns_repo_config.yaml`. `epic.py verify --holdout` stamps `Holdout Gate: PASS` into `Receipt Schema: v2`, and Skeptic QA + `epic.py check-pr --strict` reject any PR or commit that tampered with holdout test files.
- **Typed Personas (`personas:`):** Setting `can_edit_code: false` on reviewer/planner personas blocks code claims (`PersonaPermissionError`) and PR code edits (`fail_persona_violation`) while still permitting `docs/`, `specs/`, `*.md`, and `*.txt`.
- **Live `#epic` Factory Rooms:** The Dashboard **Board & Swarms** tab provides Discord-style `#all` + `#EPIC_...` channels over `.cns-board/messages.jsonl` with 1-click `@agent` quick-reply chips, clickable card-ID badges, and `to_epic` routing (`exclude_private` enforced).

---

### 61. What do `$0` `cns sim-lab`, `cns top --portfolio`, and OTLP/OpenCode/Devin FinOps add?

- **`$0` Digital-Twin Sim-Lab (`epic.py sim-lab`):** Executes 6 real-process end-to-end scenarios (`claim_contention`, `rewind_negative_memory`, `board_pause_and_budget`, `pr_proof_scope_creep`, `recall_triggers_and_bakeoff`, `autopilot_safety_cycle`) in `< 15s` at `$0.00` AI token cost from both source checkouts and `pip`/`uvx` wheels.
- **Multi-Repo `cns top --portfolio`:** Monitors multiple local repositories in one pure-stdlib terminal cockpit (`--repos ...`, respecting `exclude_private` and `sanitize_terminal_text()`).
- **FinOps v2 (OTLP, OpenCode & Devin):** Adds opt-in loopback-only OTLP HTTP/JSON reception (`epic.py usage otlp-listen`, `127.0.0.1`/`::1`, bearer auth, `512 KiB` / `500`-span / `60 rps` limits, PII scrubbing), isolated OpenCode read-only SQLite ingestion (`?mode=ro` + `PRAGMA query_only=ON`), and explicit Cognition Devin `--acus` recording.

```sh
# Run the built-in $0 Digital-Twin Sim-Lab or inspect multi-repo terminal status
python3 cns/epic.py sim-lab --json
python3 cns/epic.py top --portfolio --once --plain
```

[↑ Back to Top](#table-of-contents)

---

## Autopilot Safety Kernel, `$0` Reflexes, Admitted Skills & ACP (`v1.7.0`)

### 62. Is SwarmCNS Autopilot (`cns dispatch`) enabled by default, and how do I stop it in an emergency?

**No — Autopilot is strictly opt-in and off by default.** `modules/autopilot/` only activates if you explicitly install it (`--with-module autopilot`) and enable `autopilot` in `cns/cns_repo_config.yaml` ([Autopilot & ACP Handbook](handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)). Use **Autonomy Levels 0–5** to adopt only what you need (Level 0 Solo -> Level 3 `--once` Canary -> Level 4 bounded `--max-waves` -> Level 5 `$0` Reflexes), invoke `/cns-autopilot` (`status`, `report`, `dry-run`, `start` with mandatory Pre-Flight Confirmation, `stop`), or inspect periodic status digests anytime at `$0`:

```sh
# 1. Inspect the durable status digest & 4-tier escalation state ($0, read-only)
python3 cns/epic.py autopilot report --since 24h --history 10 --json

# 2. Pause the board, write .cns-local/kill_switch.json, and SIGTERM->SIGKILL managed PGIDs in <= 5s
python3 cns/epic.py kill-switch trigger --actor owner --reason "Emergency stop" --json

# 3. Clear the kill-switch (warns if board remains paused; pass --unpause-board if authorized Leader)
python3 cns/epic.py kill-switch clear --actor owner --reason "Issue resolved" --unpause-board --json
```

In MCP or the Dashboard, call `cns_autopilot_report` or open **Modules → Autopilot** for the Status Digest panel, 4-part Stop-and-Ask handoff banner (`why_stopped`, `what_succeeded`, `question_for_human`, `resume_command`), reporting cadence selector, and `$0` Dry-Run Preview. Dirty worktrees are archived to `.cns-local/attempts/` via `cns rewind` before reset so no local progress is lost. To try Autopilot, breakers, and kill-switch safety at `$0` in a disposable temporary repo before touching production, run `python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json` (see [Autonomy Levels 0–5](handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md#safe-verification-via-advanced-test-lab-examplesadvanced-test-lab)).

---

### 63. How do the Layer-1 Safety Kernel, Green/Amber/Orange/Red budget pacing, and stdio SPI plugins enforce limits?

`framework/cns_autopilot_kernel.py` enforces **Layer-1 mechanical gates** (`AutopilotCapabilityGateMatrix.lean`, `BudgetPacingBandGateMatrix.lean`, `AutopilotDispatchGateMatrix.lean`) that runners, reflexes, and skills can never bypass:

- **Monotonic capability clamping:** `basic` and `engineer` profiles (plus local custom profiles) are monotonically clamped by `~/.cns/master_policy.yaml`, `protected_paths`, `holdout.paths`, and `HUMAN_ONLY_CAPABILITIES`. Explicit `allow: []` in `master_policy.yaml` fails closed to zero allowed capabilities.
- **Green / Amber / Orange / Red pacing:** `<60%` daily budget allows full workers (`green`), `60–80%` downshifts to `1` worker (`amber`), `80–95%` freezes all new launches (`orange`), and `>=95%` or kill-switch/cap breach triggers an immediate `hard_halt` (`red`).
- **Out-of-process stdio JSON-RPC SPI:** Custom lifecycle hooks (`on_wakeup`, `before_tool`, `after_tool`, `on_obstacle`, `on_finish`) run in isolated subprocesses wrapped by non-removable Layer-1 bookends with scrubbed `FORBIDDEN_CREDENTIAL_ENVS`, bounded streaming readers, and zero in-process `importlib` plugin loading.

---

### 64. What are the `$0` Reactive Reflex Tree (`cns reflex`) and Admitted Skill Library (`cns skills`)?

- **Zero-Token Reactive Reflex Tree (`framework/cns_reflex.py`):** Evaluates ready cards, unread `@mentions`, verify/CI failures, and budget alerts locally at `$0.00` token cost. LLMs wake only on `addressed` or `failed` events (`approval` routes strictly to Owner Inbox; `local_noop` noise is suppressed) under `evaluate_reflex_dispatch_gate()` (cooldown, hop cap, per-batch `slot_cap`, and `master_policy.yaml` clamps).
- **Admitted Skill & Rule Library (`framework/cns_skills.py`):** Raw observations (`cns skills observe`) stay quarantined in `.cns-local/skill_observations.json` (`0o600`, fenced in `<untrusted_skill_observation>`). Promotion via `cns skills admit` requires a passing `epic.py verify` receipt, positive `cns bakeoff` improvement, clean trap/BiDi scan, and SHA-256 content pinning, while hard-blocking any target path (including directory globs like `framework/**`) touching Layer-1 safety files or `protected_paths`.

---

### 65. What is the native ACP adapter (`cns acp serve`), and how does SwarmCNS work alongside SuperPlane or hosted CI pipelines?

- **Native SwarmCNS ACP Adapter (`framework/cns_acp.py`):** Serves Agent Client Protocol (`stdio` JSON-RPC 2.0) alongside MCP (`cns mcp serve`) for Zed and ACP-compatible editors with least-privilege `--mode readonly|cos|full` session clamps and `--exclude-private` isolation.
- **SuperPlane & hosted workflow integration:** SwarmCNS is local, Fair Source (`FSL-1.1-Apache-2.0` Core + `Apache-2.0` Edge), and Git-native — it coordinates the agents you already run inside your repo without a server or database. If your team uses **SuperPlane 1.1** (or GitHub Actions) for hosted PR pipelines, you can wire **`Verified by SwarmCNS`** (`eos-pr-proof`) directly as a required check in `.superplane/main.yml` — see [SuperPlane × Verified by SwarmCNS](../examples/integrations/superplane-verified-by-cns.md).

[↑ Back to Top](#table-of-contents)

---

## Quarantined `#1 Inbox`, `DOC-18`, Release Playbooks, Methodology Packs & Factory-as-Code (`v1.8.0`)

### 66. How do Stream #1 `Inbox` (`cns intake`), blind `inbox_only` MCP, and topbar `Attention` keep external drops quarantined?

SwarmCNS keeps high-trust human directives (`OI-*` in `OWNER_INBOX.md` via `epic.py inbox` / `cns_inbox_add`) completely separate from external drops (`INB-YYYYMMDD-NNN.md` via `cns intake add|sync-email|triage` / `cns_intake_add`):

- **Stream #1 `Inbox` & topbar `Attention`:** Built-in Stream #1 (`kind: triage_inbox`, `auto_dispatch: false`, `deletable: false`) owns untriaged external drops (`visibility: private`, `trust_tier: untrusted_external`), while the topbar `#topInboxBtn` button is visibly labeled **Attention** across all 14 locales.
- **Hard quarantine across all dispatch paths:** `evaluate_inbox_quarantine_gate()` (`InboxQuarantineGateMatrix.lean`) blocks coding workers in `ready_cards`, `claim_card`, `cns_reflex`, and `autopilot` from auto-claiming or dispatching `INB-*` items until a human triages them (`promote --confirm`, `route`, or `drop` via CLI or Dashboard).
- **Blind write-only `inbox_only` MCP profile:** Exposes **only** `cns_intake_add` and creator-scoped `cns_intake_resolve` (`2` tools), denying all `read`, `cos_write`, `execution_claim`, and `resources/list` access so external bots cannot read repo state or trigger `QueuePrecedenceError` DoS.

---

### 67. How do the Dual Email Bridge (`<mailbox>+cns-inbox[-<repo>]@<domain>`), Push-on-Intake notices, and `$0` 60s `--watch-inbox` work?

- **Official address convention:** Route primary-repo drops to `<mailbox>+cns-inbox@<domain>` and multi-repo drops to `<mailbox>+cns-inbox-<repo>@<domain>` (keeping personal/research and organization/work accounts strictly separated in `0o600` `.cns-local/inbox_bridge.yaml`).
- **Dual zero-server transports:** **Transport A** (`cns intake sync-email`) pulls `.eml`, `.mbox`, JSON, `stdin`, or local `pull_command_argv` (`shell=False`) enforcing `dkim=pass` AND (`spf=pass` OR `dmarc=pass`), sender allowlist, `<= 32 KiB` sanitization, and `4096`-ID dedup (`EmailIntakeGateMatrix.lean`). **Transport B** ([Cloudflare Email Worker](../examples/integrations/cloudflare-email-to-cns-inbox/README.md)) strips HTML/beacons at the edge and signs HMAC-SHA256 payloads (`<= 300s` replay window).
- **Push-on-Intake + `$0` 60s fallback:** Every `INB-*` drop posts a strictly **metadata-only** fenced `<untrusted_intake_notice>` onto `.cns-board/` (zero raw body text, `10s` coalescing) for instant `PreInvocation` pickup, backed by `$0` `cns board watch --wake-on-message --watch-inbox --inbox-poll-seconds 60` (`EXIT_NEW_INBOX_DROP = 13`, zero subprocesses). See the [Inbox Triage & Email Bridge Handbook](handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md).

---

### 68. How does Doctor `DOC-18` (`--fix-stale-locks`) safely remove stale `.git/*.lock` files without corrupting concurrent Git writes?

- **Read-only diagnostics (`DOC-18`):** `epic.py doctor` scans allowlisted `.git/*.lock` and `.git/worktrees/*/index.lock` files `>= 120s` old with zero live writer (`lsof`/`ps`), warns on stuck `MERGE_HEAD`/`CHERRY_PICK_HEAD`/`REBASE_HEAD` states (never deleting them), checks broken worktree `gitdir` pointers, and surfaces dead local `in_progress` PIDs (`O(1)` lock pre-flight also runs on `claim`, `checkpoint`, and `worktree`).
- **TOCTOU-safe `--fix-stale-locks` (never `--fix`):** Enforces `evaluate_stale_lock_gate()` (`StaleLockRemediationGateMatrix.lean`) and `CnsStaleLockRace.tla` — checking the allowlist, zero symlinks, `S_ISREG`, `st_nlink == 1`, `age >= 120s`, live-writer absence, and opening via `O_RDONLY | O_NOFOLLOW` + `fstat(fd)` `(st_dev, st_ino, st_mtime_ns)` match + writer re-check right before `unlink`.

---

### 69. How do customizable consumer Release Playbooks (`epic.py rel init-playbook`) and `HEAD`-pinned formal QA (`rel gate-check`) work?

Enable `--with-module releases` and generate a tailored `release_playbook:` block (`minimal`, `standard`, or `high_assurance`) in `cns/cns_repo_config.yaml`:

```sh
# Preview or write a release playbook, then verify clean tree + HEAD-pinned receipts
python3 cns/epic.py rel init-playbook --profile standard --write --json
python3 cns/epic.py rel gate-check REL-01 --epic specs/EPIC_002_REL --strict-playbook
```

`epic.py rel gate-check` calls `cns_proof.check_receipt_head_freshness()` (`ReleaseGateDriftMatrix.lean`), failing closed on dirty trees, missing/tampered SHA-256 receipts, post-verify `Git HEAD` drift, open `P0`/`P1` bugs or `SEV0`/`SEV1` incidents, missing `rollback_plan`, or missing cross-model sign-off when configured. See the [Releases & Postmortems Handbook](handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md).

---

### 70. How do `/cns-design`, Hot-Path Speedup (`profile-guided-speedup`), Golden Eval Gates, Expand-Contract Migrations, and SRE Ops Rounds work?

`v1.8.0` rounds out the 10-phase factory lifecycle with pure-YAML templates (`10 -> 20`), loop blueprints (`5 -> 13`), and zero extra runtime dependencies:

- **`/cns-design` (13th native slash command):** Skips `< 30 LOC` low-risk tweaks automatically, classifies non-trivial work (`visual_ui`, `product_workflow`, `system_api_data`, `redesign_audit`), opportunistically uses host UI skills if present, and runs `>= 2` role-matched cold critics ([Rigorous Design Handbook](handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md)).
- **Hot-Path Speedup (`profile-guided-speedup`):** Pairs `cns init` multi-language profiler hints (`cProfile`, `cargo-flamegraph`, `pprof`, `--cpu-prof`, `perf`) with measure-first Tier 0/1 optimization and quantitative Tier 2 Rust/JIT gating (`ast_purity == pure_cpu` and `self_cpu >= 10%`; [Hot-Path Speedup Handbook](handbooks/HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md)).
- **Eval Gates, Expand-Contract Migrations, SRE Ops & Hygiene:** `eval-driven-feature` + [`cns-eval-regression-gate.yml`](../examples/ci/cns-eval-regression-gate.yml), `expand-contract-migration` + `migration-safety`, `incident-postmortem-loop` + [SRE & Incident Ops Handbook](handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md), and `hygiene-and-docs-sweep` + [`cns-hygiene-docs-sweep.yml`](../examples/ci/cns-hygiene-docs-sweep.yml).

---

### 71. What do `epic.py ready --score`, PR Proof `Merge Confidence`, and `cns_factory.yaml` (`cns factory export|plan|apply`) add?

- **`epic.py ready --score` (`0–100`):** Deterministic `$0` readiness score (`owns_paths` +25, `## Acceptance` +25, resolved `depends_on` +20, zero `protected_paths`/`holdout.paths` conflict +15, zero recent verify-fail/rewind history +15) surfaced as `high` / `medium` / `draft` micro-pills on unclaimed `todo` cards in the Dashboard.
- **PR Proof 1-line `Merge Confidence`:** Renders `Merge Confidence: HIGH|MEDIUM|LOW` in PR Proof comments, JSON (`cns_check_pr_proof`), and the Dashboard Card Inspector.
- **Declarative `cns_factory.yaml` (`framework/cns_factory.py`):** `cns factory export|plan|apply` compiles single-file `cns_factory.yaml` (with `lifecycle_packs:` presets) atomically into `cns/cns_repo_config.yaml` with zero runtime dual-config drift and strict subordination to `~/.cns/master_policy.yaml` (`FactoryApplyPolicyMatrix.lean`).

---

### 72. How do Google Workspace Gemini (`workspace.google.com/gemini`) and standalone `--client gemini-cli` integrate with SwarmCNS?

- **Google Workspace Gemini (`workspace.google.com/gemini`):** Wire Studio Flows and Gems into quarantined `#1 Inbox` via `<mailbox>+cns-inbox[-<repo>]@<domain>`, pin Workspace Docs/Sheets/Drive artifacts with `epic.py snapshot`, or trigger cloud-to-repo `repository_dispatch` from Google Apps Script ([Google Workspace Gemini Guide](../examples/integrations/google-workspace-gemini-cns.md)).
- **Standalone Google Gemini CLI (`--client gemini-cli`):** One of `16` `--client` presets (`13` detected clients), generating `~/.gemini/settings.json` (`cos` or blind `inbox_only`) pointing to `~/.cns/bin/cns` plus reversible `<!-- cns:start -->` markers in `GEMINI.md` via `cns init`.

[↑ Back to Top](#table-of-contents)

---

## Autonomous Lifecycle, AI Constitution, Two-Tier Support & Knowledge Factory (`v1.9.0`)

### 73. Does `v1.9.0` governance or Autopilot v2 add overhead if I only want solo coding or manual swarms?

**No — SwarmCNS strictly enforces a Non-Autopilot Zero-Tax invariant.** When `cns/mandates.yaml`, `governance:` in `cns/cns_repo_config.yaml`, and `--with-module autopilot` are not configured, SwarmCNS shows zero governance modals, zero policy friction on `claim`/`release`, and Doctor **`DOC-19`** stays completely silent (`0` findings). Governance activates strictly on opt-in via `/cns-govern` or `epic.py mandate`.

---

### 74. What is the Default SwarmCNS AI Constitution (`Layer 0.5`), and can agents ever edit or weaken it?

Every governed repository inherits the **Default SwarmCNS AI Constitution (`Layer 0.5`)** (`framework/cns_mandates.py` and `framework/cns_templates/constitution/`), encoding five concise engineering principles grounded in *Core Principles of AI for Good (`PD1–PD5`)*, *Logical Foundations for Ethical AI*, and *Constitutional AI*:

- **Article I (Beneficial Impact & Non-Harm + Legal & Ethical Fair-Competition Clause):** Prevents physical, legal, financial, privacy, or security harm while explicitly affirming bold product building, honest benchmarking, and authorized defensive security auditing.
- **Articles II–V:** Protect human rights/privacy/fairness (**II**), epistemic honesty and evidence verification (**III**), human agency and causal reversibility (**IV**), and safety-bounded self-improvement (**V**).
- **Unconditionally immutable to agents:** Agents can never modify `cns/constitution.yaml` or `cns/constitution.md`, disable Articles I–V, or disable `fair_competition_clause`. Human owners can extend it additively in `cns/constitution.yaml` (preserved across `install.py --upgrade`), inspect it via `epic.py mandate constitution`, and optionally pin its SHA-256 in `~/.cns/master_policy.yaml`.

---

### 75. How do the 3-Choice Policy Studio (`cns/mandates.yaml`), 8 dials, Shadow Mode, and `L0..L4` Self-Improvement Envelope work?

The **3-Choice Policy Studio** lets you **(1) pick from `9` governance mandate templates** (`solo-builder`, `full-team-engineering`, `oss-maintainer-community`, `community-support`, `docs-knowledge-factory`, `executive-private-backoffice`, `research-formal-methods`, `security-appsec`, `sre-operations`), **(2) tune pure-AST rules and 8 monotonic operational dials** (`daily_cap_usd`, `spend_cap_hourly_usd`, `max_workers`, `max_waves`, `max_self_heal_retries`, `max_runner_invocations_per_hour`, `max_reflex_wakes_per_minute`, `auto_pr`), and **(3) test in Shadow Mode** (`cns mandate simulate` + `.cns-local/shadow_audit.jsonl`) before TOCTOU-guarded activation (`--expected-epoch` + `--expected-sha256` + `--confirm`, archiving up to `50` prior policy epochs). The **`L0..L4` Self-Improvement Envelope** (`PolicyAmendmentGateMatrix.lean`) keeps `L0` constitutional files frozen, restricts `L1`/`L3` edits to scoped cards, limits `L2` to proposal drafts, and reserves `L4` live activation strictly to humans.

```sh
# List the 9 governance templates, simulate a policy, and check L0..L4 path boundaries
python3 cns/epic.py mandate templates --json
python3 cns/epic.py mandate simulate --file cns/mandates.yaml --json
python3 cns/epic.py mandate check-change --paths src/app.py --tier L1 --json
```

---

### 76. How do blocking `DEC-*` decisions and Causal Decision Rollback (`cns decide rollback`) handle human commits and diamond dependencies?

`DecisionBlockGateMatrix.lean` and `CnsPolicyEpochDecisionBlock.tla` enforce **unconditional blocking**: any card linked to an unresolved `DEC-*` decision (`cns decide register`) is blocked from `claim` and `dispatch` until resolved (`cns decide resolve`, optionally `--save-rule`). When a resolved decision must be unwound:

- **`--dry-run` + `--confirm-sha`:** `cns decide rollback <DEC-ID> --dry-run` computes the causal downstream card lineage and TOCTOU `--confirm-sha` required for live rollback.
- **Human-Commit Guard & Diamond Preservation:** Automatic rollback halts on cards containing human-authored commits (`human_commit_conflicts`) and preserves ancestor context on cards depending on another kept decision (`diamond_conflicts`).
- **Non-Destructive `main` Revert:** Shipped commits on `main` use non-destructive `git revert`, open Autopilot PRs are quarantined, and `ResultsLedger` stamps `tombstoned_by_rollback`.

```sh
# Preview causal rollback blast radius and TOCTOU confirm digest
python3 cns/epic.py decide rollback DEC-042 --dry-run --reason "Revert OAuth policy" --json
```

---

### 77. How does Autopilot v2 (`3A–3D`) prevent phantom exit-0 wins, retry churn, and unsafe Auto-PRs?

Autopilot v2 (`modules/autopilot/` + `framework/cns_autopilot_kernel.py`, verified in `CnsAutopilotSelfHealLoop.tla`) enforces four mechanical safeguards:

- **4-Phase Journal (`No Exit-0 Phantom Wins`):** A runner exiting `0` only transitions `CLAIMED -> RUNNING -> VERIFYING_LOCAL`; reaching `DONE` or `PR_OPENED` requires a non-empty in-scope diff within `max_card_files = 25` / `max_card_loc = 1500`, a fresh `HEAD` verification receipt, and a Cross-Model `@verifier` `PASS`.
- **`3A` Bounded Self-Heal & Breakers:** Normalized failure-signature tracking, monotonic test progress (`failed_new <= failed_prev and passed_new >= passed_prev`), 3-wave inverse-patch churn detection, and `max_total_self_heal_retries_per_epic_24h = 10` (`SelfHealRetryGateMatrix.lean`).
- **`3B–3C` Watchdog, Canary & Cooloff:** `CNS_RUN_TOKEN` process-group tracking, live `mandate_epoch` / `rollback_fence` polling, Canary caps (`max_workers=1, max_waves=1`), and Consecutive-Rollback Cooloff (`auto_pr=off`).
- **`3D` Guarded Draft Auto-PR:** Pushes only `eos/autopilot/*` branches via `cns_remote_transport.py` after secret-diff scanning, rate-fuse checks, and `AutoPrGateMatrix.lean` verification — strictly Draft-only with a human merge wall. See [Autonomous Project Lifecycle Handbook](handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md).

---

### 78. How do the Two-Tier Community & Support Control Plane (`support@swarmcns.ai`), `PRIV-05`, Owner Email-to-CoS, and Loopback HTTP MCP (`owner_readonly`) work?

- **Two-Tier Community & Support Control Plane:** Public GitHub Issues/Discussions sync through `--with-module github_bridge` (`cns gh sync-community`, `cns intake sync-github`), while private inquiries sent to **`support@swarmcns.ai`** route via `support_public_quarantined` (Cloudflare Email Worker HMAC verification or local `.eml`/`.mbox`) strictly into gitignored `#1 Inbox` (`INB-*`) cards.
- **`PRIV-05` & Ship-to-Notify:** `epic.py check-privacy --strict` and Doctor `DOC-19` block private-department policies or raw sender PII from entering Git. Promoting an `INB-*` card to a public `BUG-*` records only `promoted_from: INB-...`, letting local Ship-to-Notify draft a `$0` `cns recall` reply (`cns intake reply-draft`) gated by human TOCTOU `--toctou-hash` (`OutboundReplyGateMatrix.lean`) and physical rate fuses (`cns_remote_transport.py`).
- **Owner Email-to-CoS, `launchd` & Loopback HTTP MCP:** Authenticated owner emails (`SPF`+`DKIM`+`DMARC`+allowlist via `cns_email_cos.py`) drive CoS summaries, `cns service install-launchd` manages macOS background services, and `cns mcp serve --transport http --profile owner_readonly` serves hashed `0o600` bearer-authenticated Streamable-HTTP MCP strictly on loopback (`127.0.0.1`/`::1`) behind zero-open-port Cloudflare Tunnels (`McpHttpAuthGateMatrix.lean`). See [Community & Support Control Plane Handbook](handbooks/COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md).

---

### 79. How do the Git-Native Knowledge Factory (`KFL`/`DEC`), `O(N)` GraphRAG `cns recall`, Cross-Repo Links, `wait-human`, and Reversible Archive/Trash work?

- **Git-Native Knowledge Factory (`KFL`/`DEC`):** Organize *Skills*, *Domain Knowledge*, and *Data Access* (`visibility: private` fail-closed) with `knowledge-card` / `knowledge-flag` / `decision-gate` / `human-gate` templates and the `knowledge-curator-loop` blueprint. Audit freshness and downstream blast radius via `cns knowledge check` (`ttl_expired()`, `stale_governance()`) and `cns knowledge impact <ID>`.
- **`O(N)` GraphRAG `cns recall` (`SCHEMA_VERSION = 2`):** Uses inverted path-bucket edge building (`O(N)`), partitioned `doc_chunks`/`doc_chunks_private` FTS5 tables, pre-redirection `is_private = 0` stripping, weighted bounded PPR, `ResultsLedger` tombstone salience, and tunable `--graph-weight`.
- **Cross-Repo Dependency Links (`cns_cross_repo.py`):** Express `<repo-slug>:<CARD_ID>` dependencies via a symlink-free local repo registry (`~/.cns/repos.yaml`) with cycle/depth validation and privacy redaction (`CrossRepoLinkGateMatrix.lean`).
- **`wait-human` & Reversible Archive/Trash:** `cns wait-human` / `resume-human` pause card budget clocks and exempt cards from stall reclaim while waiting on human permissions (`cns_human_wait.py`), while `cns archive` / `unarchive` and `cns trash` / `restore` make card cleanup reversible (reserving `cns purge --confirm-purge` strictly for human CLI). See [Knowledge Factory Handbook](handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md).

[↑ Back to Top](#table-of-contents)

---

## Safety Guards, Auto-Sentinels, Background Services, Turnstile Intake & `gstack` Interop (`v1.9.1`)

### 80. How do `cns guard` (destructive-command guard) and `/freeze` protect against unsafe shell commands and out-of-scope edits?

`framework/cns_guard.py` provides a pure-stdlib shell command analyzer and temporary edit-scope freeze backed by Lean 4 module #57 (`DestructiveGuardGateMatrix.lean`, `48` finite states, `0 sorry`):

- **Destructive-command detection (`cns guard check-cmd`):** Inspects shell pipelines and wrappers (including `bash -lc`/`sh -ec`, `find -delete`/`-exec`, broad `rm -rf`, `/tmp/../` traversals, `git reset --hard`, `git push --force`, `git clean -fdx`, `DROP TABLE`, and protected-path edits) with `100%` destructive recall and `0%` false positives on normal development commands.
- **Directory `/freeze` (`cns guard freeze <path>`):** Locks edits to a single directory in gitignored `.cns-local/guard_freeze.json` during sensitive debugging until `cns guard unfreeze` is run.

```sh
# Check a shell command and temporarily freeze edits to one directory
python3 cns/epic.py guard check-cmd "pytest -q" --json
python3 cns/epic.py guard freeze src/ --reason "Isolate auth fix"
python3 cns/epic.py guard unfreeze
```

---

### 81. How do Always-On Per-Epic Auto-Sentinels (`cns sentinel`) enable plug-and-play downstream swarm chaining?

On every `epic.py claim`, `release`, and `checkpoint` of a delivery epic, `framework/cns_sentinel.py` automatically writes a canonical gitignored sentinel at `.cns-board/sentinels/<epic_id_lower>.json` stamped with `origin: "auto"` (standing/ledger/triage streams such as `CRM`, `Ideas`, `Inbox`, `Roadmap`, `Watchlist`, and `Advisory` are skipped). While cards remain open (`done < total`), it keeps `status: "PENDING"` with live counts; when all cards finish (`done == total`, zero `blocked`/`in_progress`), it promotes `status: "READY"` with `head_sha` while keeping `ci_verified_green: false` until `epic.py sentinel set <slug> --status READY --ci-green` confirms green CI. Passive `origin: "auto"` sentinels stay quietly viewable and clearable in **Board & Swarms** without spamming the Dashboard Overview alert banner, which alerts only on `BLOCKED`, explicitly chained (`origin: "explicit"` / `next_series`), or live-swarm `PENDING` sentinels.

---

### 82. How does cross-platform `cns service` install opt-in background services on macOS, Linux, and Windows?

`framework/cns_service.py` adds pure-stdlib, non-root service management across **macOS (`launchd`)**, **Linux (`systemd --user` with `Persistent=true` catch-up timers)**, and **Windows (least-privilege Task Scheduler XML)** for four workloads (`watcher`, `reflex`, `dashboard`, `mcp_http`). Interactive `cns init` strictly defaults to `[y/N]` (`No`), and non-interactive/--yes runs never install OS services without explicit `--install-services`. See the [Background Services & Auto-Start Handbook](handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md).

```sh
# Preview OS service definitions without mutating host files
python3 cns/epic.py service render --json
```

---

### 83. How does the Cloudflare Turnstile Web Contact & Support Form feed quarantined `#1 Inbox`?

[`examples/integrations/cloudflare-turnstile-contact-form/`](../examples/integrations/cloudflare-turnstile-contact-form/README.md) pairs a zero-tracker accessible HTML form with a hardened Cloudflare Worker (`worker.js`) that verifies Turnstile tokens server-side (`siteverify`), enforces per-IP rate limits and `<= 32 KiB` body caps, strips active HTML/scripts/BiDi characters, and dispatches an HMAC-SHA256-signed `cns-intake-web` event to [`examples/ci/cns-intake-web.yml`](../examples/ci/cns-intake-web.yml) — landing strictly in quarantined Stream #1 `Inbox` (`auto_dispatch: false`).

---

### 84. How does `garrytan/gstack` MIT-attributed interop integrate with SwarmCNS methodologies, `cns skills context-bill`, and `review_contract`?

Inspired by [`garrytan/gstack`](https://github.com/garrytan/gstack) (MIT) and implemented in 100% pure Python stdlib with zero Bun/Node dependencies:

- **Policy-sandboxed `gstack` discovery (`framework/cns_methodologies.py`):** Discovers locally installed `gstack` skills (`/review`, `/qa`, `/office-hours`, `/careful`, `/test-audit`, `/ci-audit`, `/deslop-shared-libs`) at `$0` strictly inside SwarmCNS's `L0..L4` Layer-1 Policy Sandbox.
- **Quality gates & context budget (`cns skills context-bill`, `review_contract`, `/cns-audit`, `/cns-plan`):** Audits passive skill frontmatter footprint (`cns skills context-bill --json`), enforces opt-in `review_contract:` release gates on `epic.py release`, adds `[AUTO-FIX]`/`[ASK]` triage to `/cns-audit`, and adds `/office-hours` premise interrogation to `/cns-plan` and `/cns-crucible`.

[↑ Back to Top](#table-of-contents)

---

## Posture-Aware Privacy, `audit-public` & Fast-Path Carding (`v1.9.3`)

### 85. How do the 4 repository privacy postures (`public`, `private_may_publish`, `private_team`, `local_only`) and Confidential-Split (`PRIV-06`) work?

SwarmCNS configures `privacy.repo_posture` (`framework/cns_privacy.py`, pinned out-of-band in `~/.cns/repo_privacy_ledger.json` `0o600` so repo edits cannot silently weaken it) across four explicit postures and four storage tiers:

- **`public` & `private_may_publish` *(fail-safe default when a Git remote exists)*:** Allow only `public_tracked` (`visibility: public`) in Git; `.gitignored` `local_private` streams stay local-only.
- **`private_team`:** Allows `public_tracked` and `repo_private_tracked` (`visibility: repo_private` / `tracked`) in private Git for shared team CRM, ops, strategy, and Knowledge Factory cards (`export-public` and `replay` strip `repo_private` automatically, proven in `PublicExportFilterMatrix.lean`).
- **`local_only` *(default with no Git remote)*:** Allows `public` and `repo_private` locally while `DOC-11` warns if a Git remote is later added.
- **Layer-0 `hard_never_commit` & Human Exceptions:** `framework/cns_secret_patterns.py` blocks raw API keys, PEMs, JWTs, DB URLs, SSNs, and PANs across all 4 postures with zero exception bypass; human-only TOCTOU exceptions (`~/.cns/privacy_exceptions.json`, `VisibilityExceptionGateMatrix.lean` `384` states) exist for non-credential warnings only and are never exposed via MCP.
- **Confidential-Split (`PRIV-06`):** Enforces strict one-way `Private -> Public` links (`public_ref: <PUBLIC_EPIC>/<CARD>`) — zero private paths, private card/epic IDs, or `public -> private` edges in public files.

```sh
python3 cns/epic.py privacy posture --json
python3 cns/epic.py privacy posture --set private_team --by owner
```

---

### 86. How does the offline 5-plane publication audit (`cns audit-public`) protect repos before going public?

Before flipping a private repository public (or auditing a public OSS repo), `framework/cns_publish_audit.py` runs an offline, zero-network, read-only 5-plane scan (`epic.py audit-public --strict`, alias `epic.py privacy audit-publish`) and writes a prioritized `P0`/`P1`/`P2` punch list (`0o600`) to `.cns-local/publish_audit_<ts>.md`:

1. Scans working tree, Git index, and historical Git blobs for credentials, PII, local home paths, and private files (`internal/`, `.eos-local/`, `.env`, `*.pem`).
2. Checks `repo_posture`, pin integrity (`deny_policy_pin_tampered`), `PRIV-05`/`PRIV-06` split violations, and `.gitignore` coverage without modifying Git objects or rewriting history autonomously.

```sh
python3 cns/epic.py audit-public --strict --json
```

---

### 87. How do fast-path 1-call carding (`cns new --private --auto-id`), stdlib YAML fallback, and Smart Thinking / Inbox Promotion Enrichment work?

- **1-Call Fast-Path Plumbing (`< 3s`):** `epic.py new --private --auto-id` (and `--batch-json` for multi-card drops) auto-assigns the next sequential ID, routes to the verified `.gitignored` private stream, renders `LEDGER.md`/`DAG.md`/`STATE.md`, and runs `validate --strict` in a single call, backed by pure-stdlib `framework/cns_yaml_fallback.py` when `PyYAML` is unavailable in sandboxed Python interpreters (`DOC-11` reports fallback health).
- **Fast Plumbing, Smart Thinking (`/cns-card`):** Mode 1 (**Quick Inbox Capture**) drops raw sparks cleanly into private Inbox; Mode 2 (**Thoughtful Scoped Card**, default) checks target `LEDGER.md`/`DAG.md` or `cns recall` for duplicates/relationships and writes crisp scope + Acceptance criteria before firing the single `--auto-id` call. When promoting Inbox items to working streams, agents must enrich them (validity, deeper spec/Crucible needs, `depends_on`/overlaps, and `PRIV-06` split) rather than rubber-stamping raw notes.

```sh
python3 cns/epic.py new --private --auto-id --title "Capture partner idea" --scope "Draft notes" --acceptance "Enrich on promotion" --json
```

[↑ Back to Top](#table-of-contents)

---

## Model Routing, External Skill Catalogs, Stream Skeptic, `wait-card` & `push_policy` (`v1.9.4`)

### 88. How do the optional Model Router (`cns models`), OpenRouter support, fallback chains, and daily USD caps work?

Core SwarmCNS stays `$0` with zero API keys required. When you opt in to AI assistance across `7` active task surfaces (`dashboard_chat`, `email_cos`, `inbox_triage`, `autopilot_reflex`, `headless_worker`, `cross_model_verifier`, `summarizer_and_digest`), `framework/cns_llm_router.py` routes calls across OpenRouter + `11` provider presets (`12` total: `local`, `ollama`, `lmstudio`, `openrouter`, `openai`, `anthropic`, `gemini`, `deepseek`, `xai`, `groq`, `mistral`, `openai_compat`) using named profiles stored in gitignored `0o600` `.eos-local/models.json` (saving **only env-var names** like `OPENROUTER_API_KEY`, never raw keys). Fallback chains (max `5` hops) block higher-cost-tier escalation unless explicitly opted in, `cross_model_verifier` resolves OpenRouter vendor slugs on every hop (`openrouter/auto` fails closed), `MAX_TOKENS` truncation fails loudly, and hard daily/per-card USD caps automatically downgrade back to `$0` local mode with a deduplicated Owner Inbox notice — formally proved across all `256` states in Lean 4 `#59` `ModelRoutingBudgetGateMatrix.lean` (see [Optional Per-Task Model Routing, OpenRouter & API Keys Handbook](handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md)).

```sh
python3 cns/epic.py models status
python3 cns/epic.py models set --preset local_first_3_tier --max-usd-per-day 2.50
```

---

### 89. How do opt-in External Skill Catalogs (`skills.trusted_catalogs`) and the `.claude/agents/*.md` persona importer stay zero-trust?

- **External Skill Catalogs (OFF by default):** Only human-configured `L0` `skills.trusted_catalogs` pinned to immutable 40-char Git commit SHAs can be searched (`cns skills catalog search`) or fetched (`cns skills propose`, MCP `cns_skills_propose_external`). Bundles are inspected via SSRF-guarded Git Trees (`api.github.com`, Markdown-only default), verified against per-skill OSI `LICENSE*` files (overriding repo root), scanned for Unicode Variation-Selector smuggling, companion files, and Constitution traps, and quarantined as `EXTPROP-*` proposals requiring human TOCTOU SHA-256 admission (`allow_mandated_agent_constrained: false` by default; `cns skills admit-external` or Dashboard **Audit → Governance**, proved in Lean 4 `#60` `ExternalSkillAdmissionGateMatrix.lean`).
- **`.claude/agents/*.md` Persona Importer (`cns personas import`):** Imports agent personas into `cns_repo_config.yaml` with trap scanning, hard rejection of `permissionMode: bypassPermissions`, read-only `Bash` warnings, and direct binding to `cns_llm_router` profiles.

---

### 90. How do custom `card_id_prefix`, per-stream `skeptic_policy`, and 3-tier `--override-skeptic` governance work?

- **Custom `card_id_prefix` (`PRIV-06`-partitioned):** Streams can declare `card_id_prefix` (2–8 uppercase alphanumeric chars, rejecting reserved prefixes) in `cns_repo_config.yaml` (public) or gitignored `.cns-local/cns_local_streams.yaml` (`L0` private). Private prefixes are excluded from public error hints and `export-public`, and `PRIV-06` blocks tracked cards from citing private-exclusive prefixes.
- **Stream-Scoped Skeptic Governance:** `skeptic.scope` defaults to `delivery_epics`, and standing non-code streams (`inbox`, `crm`, `notes`, `ideas`, `watchlist`) default to `skeptic_policy: skip_non_code` — **never** exempting any card with code `owns_paths`, code diffs outside `_cns/`, or inside a `delivery_epic`.
- **3-Tier Pre-Mutation `--override-skeptic`:** Authorization runs *before* mutating `status: done`: explicit humans require `--override-reason` (unless `lock_even_for_human: true`), mandated orchestrators require all 4 mechanical proofs, and workers/MCP clients (`cns_override_skeptic`, `cns_release`) are unconditionally denied.

---

### 91. How do `$0` `wait-card` / `--wake-on-release` and the automatic Budget Reclaim lifecycle save tokens?

- **`$0` Wake-on-Release:** `release`, `reclaim`, and unblocking `done` transitions append compact metadata-only `card_freed` / `card_unblocked` events to `.cns-board/events.jsonl` (strictly separate from `board read --unread`). Parked agents run `$0` `os.stat()` polling via `epic.py wait-card <ID>` or `epic.py board watch --wake-on-release` (exit `14`) instead of burning LLM tokens polling.
- **Budget Reclaim Lifecycle:** Raising a paused card's budget and cleanly reclaiming it (`epic.py reclaim <ID>`) automatically resolves the deduplicated `[Budget Escalation]` entry in `_cns/OWNER_INBOX.md`.

---

### 92. What are the 3 tiers of `push_policy` (`no_push` default), and what does rule linter `RL-10` catch?

`cns_repo_config.yaml` standardizes `push_policy` into three tiers: `no_push` (default — commit locally freely, push only on explicit authorization or release), `push_on_release` (blocks Autopilot Draft PRs cleanly via `AutoPrGateMatrix.lean`), and narrowed `push_on_complete`. Rule linter check **`RL-10`** (`epic.py check-rules --strict`) scans instruction files and flags any rule telling agents to auto-push every commit or unit when `push_policy` is `no_push` or `push_on_release`, and `cns guard` warns on unapproved `git push`.

---

### 93. How do reversible fast-delete Trash (`Undo`), MCP `2025-06-18` `openWorldHint`/`structuredContent`, and multi-MCP guardrails work?

- **Reversible Fast-Delete & Agent-Trash Protection:** Deleting or trashing cards never triggers Skeptic QA; the Dashboard offers a 10-second **Undo** toast on Trash/Archive and quick `🗑` on unclaimed Inbox cards, while non-human agents are blocked from trashing `done`, verified, `BUG`, or audit cards (`CardArchiveTrashGateMatrix.lean`) and `cns purge` remains strictly human-only.
- **MCP `2025-06-18` & Multi-MCP Guardrail:** SwarmCNS exposes `86` typed tools (`43` `readonly` / `43` `owner_readonly` / `2` `inbox_only` / `20` `core` / `84` `cos` / `86` `full` — `43/43/2/20/84/86`) with complete `ToolAnnotations` (`openWorldHint: false` on `81` offline tools / `true` on `5` outbound tools) and `structuredContent` alongside `content[0].text`. `cns doctor` (`DOC-19`) and `cns guard` run `check_mcp_sibling_configs()` to warn if a repo `.mcp.json` co-mounts root-write `filesystem`/`git` servers alongside `/freeze` or read-only personas.

[↑ Back to Top](#table-of-contents)

---

## Opt-In Workflows, Teams, Panels, Quality Gates, Remote Leases & Hygiene (`v1.10.0`)

### 94. Does `v1.10.0` add mandatory ceremony if I only want lightweight solo or swarm coding?

**No — SwarmCNS stays lightweight by default.** Core workflows use zero daemons, zero databases, and pure Python 3.10+ stdlib + `PyYAML`:

```sh
# Lightweight core loop with zero personas, panels, gates, or model APIs required
python3 cns/epic.py new S1-01 --title "Add feature" --stage S1 --epic specs/EPIC_001_APP
python3 cns/epic.py claim S1-01 --agent worker-1 --epic specs/EPIC_001_APP
python3 cns/epic.py verify S1-01 --epic specs/EPIC_001_APP -- pytest -q
python3 cns/epic.py release S1-01 --status done --epic specs/EPIC_001_APP
python3 cns/epic.py checkpoint --epic specs/EPIC_001_APP
```

Every `v1.10.0` capability — Specialist Personas, Named Teams, Hybrid Dialectical Panels, Composable Workflows, `plan_gate`/`qa_gate`, Remote CAS Leases, and Model Routing — is **100% opt-in**. Meanwhile, the pure-stdlib cross-IDE `PreToolUse` hook (`plugins/antigravity-swarmcns/hooks/cns_card_guard.py`) blocks raw blind file creation under `_cns/EPIC.md` or `_cns/work/*.md` so new cards enter via `epic.py new` (supporting policy-driven `stream_settings.<stream>.enrichment` and `$0` `--auto-link` recall relationships) while still permitting targeted edits on existing cards.

---

### 95. How do the `13` Opt-In Specialist Personas, read-only containment, and `product-onramp` work?

`framework/cns_templates/personas/*.yaml` ships **`13` opt-in specialist personas** (`backlog_curator`, `backlog_decomposer`, `breakthrough_strategist`, `codebase_mapper`, `domain_expert`, `product_designer`, `program_manager`, `requirements_analyst`, composable `researcher` with `research_access`, `scientist`, `security_auditor`, `solutions_architect`, `technical_writer`), all dormant until explicitly enabled:

- **Read-only containment (`is_safe_non_code_path` + `SEC-01..05`):** Personas with `can_edit_code: false` are mechanically blocked from claiming code paths or passing `release`, PR Proof, and Autopilot diff checks if code files outside docs/specs change, while `persona` is pinned into `canonical_card_execution_hash()`.
- **Conditional `product-onramp` & `docs/REPO_MAP.md`:** `product-onramp.yaml` branches cleanly on `has_existing_code` and `include_security_precheck`, generating a fenced, bounded `docs/REPO_MAP.md` brief (`--no-repo-map` to skip).

```sh
# Browse the 13 opt-in personas, inspect one, and enable it in cns_repo_config.yaml
python3 cns/epic.py personas catalog
python3 cns/epic.py personas show security_auditor
python3 cns/epic.py personas enable security_auditor
```

---

### 96. How do Named Agent Teams (`5` teams) and first-class human participant seats work?

`framework/cns_templates/teams/*.yaml` provides **`5` opt-in Named Agent Teams** (`core_delivery`, `research_lab`, `product_discovery`, `program_governance`, `design_studio`) that bundle complementary specialist personas together with **first-class human participant seats** (`human` or `human:<handle>` assigned as `member` or `lead`):

```sh
# List the 5 built-in teams, inspect a roster, and enable its persona seats
python3 cns/epic.py teams list
python3 cns/epic.py teams show core_delivery
python3 cns/epic.py teams enable core_delivery
```

Human seats never auto-dispatch to headless workers — cards assigned to human seats stay cleanly shielded behind `awaiting:` human-gate checks across `ready`, `claim`, and Autopilot until a human acts.

---

### 97. How do Hybrid Dialectical Panels (`/cns-panel`, live human seats) and Breakthrough Discovery work?

- **Hybrid Multi-Round Dialectical Panels (`epic.py panel`, `/cns-panel`, `dialectical-panel.yaml`):** Run structured multi-perspective deliberations with `>= 3` members (default `5`), a **Moderator** chair, and `3–10` consecutively numbered rounds across `genius_team`, `tiger_team`, `user_panel`, `management_team`, `board_of_directors`, `expert_panel`, or historical-thinker lenses. Panels blend **3 seat sources**: Catalog Personas, Ad-Hoc Seats, and **Live Human Participants** (`human_role: observer|member|moderator`, `turn_mode: interactive|autonomous`), preserving Panel Notes, consensus, and minority dissents.
- **Breakthrough Discovery (`breakthrough-discovery.yaml` + `breakthrough-spike.yaml`, Handbook #43):** `epic.py methodology list|recommend` surfaces `$0` sandbox-adjudicated strategies (including the 8-strategy [Breakthrough Discovery Handbook](handbooks/BREAKTHROUGH_DISCOVERY_HANDBOOK.md) on stuck/rewind cards), while Autopilot `cognitive_methodologies` defaults to `recommend_only` (`auto_spawn` requires `Green` budget and stays non-recursive).

```sh
# List supported dialectical panel formats and preview a 5-member panel DAG
python3 cns/epic.py panel formats
python3 cns/epic.py panel plan --epic specs/EPIC_001_APP --topic "Auth Architecture" --type genius_team
```

---

### 98. How do Composable & Bounded-Recursive Workflows (`/cns-flow`, `loop evaluate`) prevent runaway loops?

`framework/cns_blueprints.py` supports composable multi-stage workflows (`research-to-spec`, `full-sdlc-delivery`, `iterative-refinement-loop`, `design-to-delivery`) via `epic.py workflow list|show|plan|apply` and `/cns-flow`, while enforcing hard safety bounds against infinite recursion or template injection:

- **Automatic DAG wiring & hard caps:** Nested `include_workflow:` blocks automatically wire entry/exit dependencies while enforcing `max_depth <= 6`, `<= 40` total cards, and a `200`-step expansion cap.
- **Deterministic bounded loops (`loop_contract` + `epic.py loop evaluate`):** Iteration steps (`max_iterations <= 10`) emit structured `loop_contract` metadata; calling `epic.py loop evaluate <CARD> --passed|--stalled` advances the bounded DAG-acyclic loop or routes cleanly to `on_stall`.
- **Fail-closed hygiene:** Workflow expansion enforces `PRIV-06` privacy separation, anti-shadowing rules, and repo-local template scanning before any card is created.

```sh
# List starter workflows, preview an expanded DAG, or evaluate a loop iteration
python3 cns/epic.py workflow list
python3 cns/epic.py workflow plan full-sdlc-delivery --epic specs/EPIC_001_APP
python3 cns/epic.py loop evaluate S1-03 --epic specs/EPIC_001_APP --passed
```

---

### 99. How do opt-in `plan_gate` and `qa_gate`, named QA playbooks, `human_review`, and `sandbox reviewer` work?

`framework/cns_plan_gate.py` (`PlanAndQaGateMatrix.lean` `#63`, `256` states) keeps both `plan_gate` and `qa_gate` **100% OFF globally by default**, while supporting monotonic selective opt-in per spec or card (`plan-gate-required`, `qa-required`):

- **Digest-bound receipts & exit codes `3/4/5`:** `epic.py plan-gate` and `epic.py qa-gate` bind approvals to `spec_sha256`, `playbook_sha256`, `git HEAD`, and surface tree digests. Any downstream edit invalidates stale receipts and returns standardized exit codes (`3` = `EXIT_AWAITING_HUMAN`, `4` = `EXIT_AWAITING_APPROVAL`, `5` = `EXIT_GOVERNANCE_BLOCKED`).
- **Custom playbooks, named harnesses & `human_review`:** Supports custom QA playbooks (never auto-executing untrusted scripts), named harnesses, and pluggable methodologies (`perf_speedup`, `lean_proof_audit`, `safety_eval`, `compliance_eval`, `reuse_and_integration`, `docs_sync`), with `human_review` strictly human-only by default (`mandated_agent` requires explicit active mandates).
- **Read-Only Reviewer Sandbox (`framework/cns_sandbox.py`):** `epic.py sandbox reviewer` runs or previews isolated, read-only, network-denied review checks (`auto` / `oci` / `macos` seatbelt) with scrubbed minimal env vars.

```sh
# Check plan/qa gate status or preview the read-only network-denied reviewer sandbox
python3 cns/epic.py plan-gate status --spec specs/EPIC_001_APP/spec.md
python3 cns/epic.py qa-gate status --epic specs/EPIC_001_APP
python3 cns/epic.py sandbox reviewer --dry-run
```

---

### 100. How do Remote Git CAS Leases (`epic.py lease`), Approved-Base PR Proof, SLSA provenance, and Fork Mode work?

- **Remote Git CAS Leases (`framework/cns_remote_leases.py`):** Off by default (`leases.remote_enabled: false`). `epic.py lease acquire|renew|release|revoke|status|verify` publishes atomic compare-and-swap JSON leases under `refs/eos/leases/<epic>/<card>` via `git push --force-with-lease` with strictly monotonic positive `fencing_token` checks and human-only `revoke` (`RemoteCasLeaseGateMatrix.lean` `#61`, `CnsRemoteCasLease.tla`).
- **Approved-Base Monotonic PR Proof & SLSA Provenance:** `cns_proof.py` checks `approved_base_commit` via `merge-base` so PR branches can tighten rigor but never weaken `pr_proof`, `protected_paths`, `holdout.paths`, or `skeptic` policy from the approved base. PyPI releases emit SLSA build provenance (`actions/attest-build-provenance`, verifiable via `gh attestation verify`).
- **GitHub Issues & Outside-Contributor Fork Mode (`epic.py gh work-issue`, `--fork`):** Turns an issue into a claimed card, optional worktree, and Draft PR Proof Packet body, while [`examples/ci/cns-fork-coordinator.yml`](../examples/ci/cns-fork-coordinator.yml) and `ForkContributorClaimGateMatrix.lean` (`#62`) enforce outside-contributor claim caps and protected-path gates with zero untrusted fork checkout under `pull_request_target`.

```sh
# Inspect a remote CAS lease or start work on a GitHub issue as a claimed SwarmCNS card
python3 cns/epic.py lease status S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py gh work-issue 42 --epic specs/EPIC_001_APP --dry-run
```

---

### 101. How do `$0` `backlog hygiene`, dry-run `bulk` ops, `$0` `digest`, and offline-first `deps check` work?

- **`$0` Offline Backlog Hygiene (`framework/cns_hygiene.py`, `epic.py backlog hygiene --strict`):** Detects duplicate cards, stale items, placeholders, broken DAGs, Gherkin AC issues, and readiness scores at `$0` token cost with strict `PRIV-06` disjoint partitioning (`private_findings`).
- **Safe Dry-Run-By-Default Bulk Ops (`framework/cns_bulk.py`, `epic.py bulk`):** Previews matched card diffs without writing unless `--apply` is passed, skips actively claimed cards, preserves `## History` and `evidence_hashes`, and refuses `done`/`moved` status bypasses.
- **`$0` Weekly Digest (`framework/cns_digest.py`, `epic.py digest`):** Produces `PRIV-06`-safe weekly maintainer digests and merged-PR/rewind negative-memory lessons (`--weekly`, `--lessons`, optional opt-in `--summarize`).
- **Related Repos & Offline-First Dependency Hygiene (`framework/cns_cross_repo.py`, `framework/cns_deps.py`):** Lists slug-validated `related_repos` catalogs (`epic.py deps list`) and checks lockfiles, pins, drift, deprecated SDKs, `blocked_versions`, and opt-in OSV advisories (`epic.py deps check`).

```sh
# Audit backlog hygiene at $0, preview a bulk tag update, and check dependencies offline
python3 cns/epic.py backlog hygiene --strict
python3 cns/epic.py bulk --epic specs/EPIC_001_APP --status todo --add-tag reviewed
python3 cns/epic.py digest --weekly
python3 cns/epic.py deps check
```

---

### 102. How do Autopilot persona/model/methodology routing, bounded `--kind consult`, and optional Gherkin AC work?

- **Autopilot Persona, Model & Methodology Routing:** `resolve_headless_worker_model_route()` and `CNS_MODEL_*` env vars (`CNS_MODEL_PROFILE`, `CNS_MODEL_PROVIDER`, `CNS_MODEL_ID`, `CNS_MODEL_FAMILY`) wire per-persona model profiles into headless workers while preserving `writer_model_family != auditor_model_family` Cross-Model verification. `autopilot.cognitive_methodologies` defaults to `recommend_only`, gating `auto_spawn` behind `Green` budget and non-recursive depth checks.
- **Bounded `--kind consult` (`consult_before_reject`):** Lets agents post bounded consultation questions (`consult_wait_seconds`, `max_consult_rounds`) before failing or rejecting a review gate, while `awaiting:` human-gate shields keep human-blocked cards out of automated dispatch.
- **Optional Gherkin (`Given/When/Then`) Acceptance Criteria:** Pass `--ac-format gherkin` on `epic.py new` (or configure monotonic `plan_gate.require_gherkin_ac` / `gherkin-ac-required`) alongside opt-in `docs_sync` (`docs-required`) living-docs checks. See [All 45 Handbooks](handbooks/README.md) (`#44` `WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md`, `#45` `QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md`) for complete guides.

[↑ Back to Top](#table-of-contents)

---

### 103. How do multi-stream intake routing and Cloudflare email workers work?

SwarmCNS routes incoming items declaratively across named streams using `cns_routing.yaml` and `framework/cns_routing.py`, keeping executable code strictly quarantined by default:

- **Two-Stage Routing Pipeline:** Every item first passes the deterministic `$0` Reflex matcher (exact address, domain, header, keyword, and pattern rules). Only ambiguous items fall through to the opt-in LLM Router (`llm_router.enabled: true`) when configured.
- **96-State Formal Safety Gate:** `evaluate_intake_routing_gate()` — formally verified in `formal/lean/CnsFormal/IntakeRoutingGateMatrix.lean` — enforces that external/untrusted drops never reach `executable_code` without `has_human_promotion = true`, and low-confidence matches always quarantine.
- **Inspect Routes & Render Cloudflare Worker:** Preview configured routes and generate a ready-to-deploy multi-address Cloudflare Email Routing Worker with:

```bash
cns intake routes
```

```bash
cns intake render-worker --domain example.com --dry-run
```

See the [Inbox Triage and Email Bridge Handbook](handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) for setup details.

[↑ Back to Top](#table-of-contents)

---

### 104. How do shipped-card garbage collection, DOC-21, and doctor auto-fixes work?

`framework/cns_gc.py` and `DOC-21` in `framework/cns_doctor.py` clean up completed-work drift non-destructively without ever calling filesystem deletion primitives:

- **Non-Destructive Shipped GC (`DOC-21`):** Scans for unclosed shipped epics, release-gate cards, and linked shipped cards, then marks cards `done`, sets completed epics to `status: complete`, and checkpoints affected epics with zero deletions. `cns gc --shipped` defaults to `--dry-run` preview; pass `--apply` to apply changes:

```bash
cns gc --shipped --dry-run
```

```bash
cns gc --shipped --apply
```

- **Automated Doctor Remediation (`cns doctor --fix`):** Safely updates `.gitignore`, prunes legacy `v1.x` migration leftovers, refreshes managed rule blocks, and applies FinOps repricing updates with:

```bash
cns doctor --fix
```

[↑ Back to Top](#table-of-contents)

---

### 105. How does the compact 20-tool core MCP profile work?

To minimize LLM context-window overhead while keeping full Chief of Staff capabilities available on demand, SwarmCNS now exposes **6 MCP profiles** (`core`, `readonly`, `owner_readonly`, `inbox_only`, `cos`, `full`):

- **Compact `core` Default (20 Tools):** Running the MCP server without `--profile` loads the 20 highest-signal tools (`CORE_PROFILE_TOOLS` in `framework/cns_mcp.py`: `8` read, `2` intake [`cns_intake_add`, `cns_intake_resolve`], `8` CoS write [`cns_card_status`, `cns_card_archive`], `2` claim/release), cutting schema token footprint dramatically for everyday agent sessions.
- **Full Profile Selection:** Switch to the Chief of Staff surface (`84` tools), unrestricted `full` (`86` tools), blind/creator-scoped `inbox_only` (`2` tools), or read-only modes (`43` tools) when needed:

```bash
cns-mcp
```

```bash
cns-mcp --profile cos
```

```bash
cns-mcp --profile full
```

See the [Chief of Staff MCP Handbook](handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) for the complete 86-tool matrix.

[↑ Back to Top](#table-of-contents)

---

### 106. How does the cns_extensions hook SPI keep Layer-1 security intact?

`framework/cns_extensions.py` provides an opt-in Python entry-point SPI (`cns_extensions` group, `EXTENSION_API_VERSION = "1.0"`) for third-party hooks without weakening SwarmCNS's security kernel:

- **Six Bounded Hooks:** Extensions can participate in `intake_route`, `governance_check`, `mcp_tool_register`, `doctor_check`, `dashboard_panel`, and `lifecycle_event` hooks.
- **Fail-Closed Trust & Escape-Tool Deny-List:** Third-party extensions cannot bypass Layer-1 safety gates, and MCP tool registration hooks enforce `HUMAN_ONLY_ESCAPE_TOOLS` so privileged escape hatch tools (such as `cns_approve`, `cns_rollback`, `cns_mandate_propose`, and `cns_freeze`) can never be shadowed or escalated.
- **Offline Core Purity:** Verified by AST CI ratchets in `scripts/check_cns_invariants.py`, `framework/cns_extensions.py` remains strictly offline with zero module-level network imports.

[↑ Back to Top](#table-of-contents)

---

### 107. How do Single-Orchestrator Background Swarm Chains (`cns chain`) avoid multi-chat prompt copy-pasting?

Instead of juggling multiple IDE tabs and manually pasting Sentinel prompts, you define a multi-stream / multi-wave DAG manifest and manage it from **one Orchestrator chat** via `cns chain`:

- **Dry-Run & SHA-256 Approval:** `cns chain plan --file <manifest.json> --save` validates acyclicity and disjoint `owns_paths`, then `cns chain approve <id> --confirm-sha <sha>` pins an immutable `0o600` snapshot under `.cns-local/chains/`.
- **Isolated Background Execution:** Under default `mode: background`, a pure-stdlib Python trampoline (`_run-stream`) holds an exclusive `fcntl.flock` `.pidlock`, runs inside an isolated `cns_worktree` checkout, scrubs credentials, and drives headless runners (`claude`, `codex`, `gemini`, `cursor-agent`, `opencode`, or `print_only`). Separate Antigravity GUI chats (`mode: chats`) are strictly opt-in, and GUI-only IDEs fall back honestly to `notify_only`.
- **`$0` OS Sidecar & `<= 5s` Halt:** `cns chain setup` registers the `chain` service (`AbandonProcessGroup: True` on macOS, `KillMode=process` on Linux) to poll ticks at `$0`, while `cns chain cancel` and the global kill-switch terminate active PGIDs within `<= 5s`.

```sh
python3 cns/epic.py chain plan --file examples/chains/two-wave-demo.json --json
```

```sh
python3 cns/epic.py chain status --json
```

See the [Local Metaswarm Handbook](handbooks/LOCAL_METASWARM_HANDBOOK.md) and [Background Services Handbook](handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md) for the full setup.

[↑ Back to Top](#table-of-contents)

---

### 108. How does the Durable Follow-On Ledger (`cns followon`) keep Chat, Dashboard, and Autopilot v2 in sync?

Every stream, swarm, or worker can emit structured follow-ons (`explicit`, `implied`, `bug`, or `decision`) into a single `0o600` ledger at `.cns-board/followons.json` (with `.cns-local/followons_archive.jsonl` FIFO archiving, SHA-256 deduplication, and strict untrusted runner harvester allowlisting):

- **Three Synchronized Consumers:** The **Single Orchestrator Chat** (`cns_overview` Turn-1 counts + `cns followon`), the **14-Locale Web Dashboard** (Chains & Follow-Ons cockpit + topbar Attention badge), and **Autopilot v2** (`modules/autopilot/` bounded Tier-1/Tier-2 consumer) all read and update the same ledger.
- **Human-Only Decision Walls:** Resolving `decision` items or unblocking halted chains requires human action via CLI or Dashboard — `cns_followon_resolve_decision_human` is blocked across all MCP profiles (`HUMAN_ONLY_ESCAPE_TOOLS`), and `cns followon promote` enforces `PRIV-06` visibility boundaries.

```sh
python3 cns/epic.py followon list --status open --json
```

```sh
python3 cns/epic.py followon summary --json
```

[↑ Back to Top](#table-of-contents)

---

### 109. How do the 5 vertical starter blueprints and local-only `cns digest --strategy` keep confidential strategy out of public Git?

SwarmCNS ships **5 opt-in non-engineering vertical blueprints** (`solo-founder`, `research-desk`, `agency-multi-client`, `operations-triage`, and `growth-and-content`; `24` blueprints total) alongside a pull-based **`$0` Strategy Digest** (`cns digest --strategy`) with mechanical `PRIV-06` enforcement:

- **Safe Vertical Streams:** `cns blueprint apply solo-founder --epic specs/EPIC_001_OPS --apply-streams --enable-personas` creates `custom: true` `stream_presets` without touching `specs/` auto-discovery (`agency-multi-client` pins `client-intake` strictly as `visibility: local_private`).
- **Strictly Local-Only Strategy Brief:** `cns digest --strategy --write` writes a bounded-token executive rollup exclusively to `0o600` `.cns-local/STRATEGY_BRIEF.md`. On `public` and `private_may_publish` repositories, `cns_digest.py` mechanically refuses any `--out` path outside local-private gitignored directories so strategy notes never leak into tracked Git.

```sh
python3 cns/epic.py blueprint list --category vertical
```

```sh
python3 cns/epic.py digest --strategy --days 7 --max-lines 120 --max-tokens 1500
```

[↑ Back to Top](#table-of-contents)

---

### 110. How do `cns migrate` rollback and legacy `EOS_*` key compatibility work?

`cns migrate` upgrades legacy pre-`v2.0.0` directory layouts (`eos/`, `_eos/`, `.eos-*`, `specs/EOS_HOME.md`) safely without breaking existing workflows:

- **Dry-run by default & collision-safe:** Running `cns migrate` (or `cns migrate --dry-run`) previews planned renames without modifying files, and `cns migrate --apply` never overwrites an existing canonical target (conflicts are preserved and reported).
- **Legacy `EOS_*` keys preserved via dual-read:** `cns migrate` does not rewrite `EOS_*` environment variables, config keys, or legacy card metadata keys in place—SwarmCNS reads both `CNS_*` and legacy `EOS_*` keys automatically so existing scripts keep working.
- **Standard Git rollback:** Commit or stash uncommitted changes before running `--apply`. To roll back a layout migration, use standard Git (`git checkout` before committing, or `git revert` after committing).

```sh
cns migrate --dry-run
```

```sh
cns migrate --apply
```

### 111. How does Upstream Drift Radar differ from Dependabot/Renovate, and is it off by default?

Dependabot and Renovate already track packages declared in `pyproject.toml`, `package.json`, and lockfiles. SwarmCNS Upstream Drift Radar (`framework/cns_upstream.py`) fills the orthogonal gap around **zero-dependency external ecosystem surfaces**—CLI flags, MCP `2025-06-18` protocol specs, IDE hook formats, HTTP APIs, GitHub Releases/Atom feeds, and framework integration adapters—where no lockfile pin exists.

- **Strictly Opt-In Default-OFF:** A repository does nothing and makes zero network requests until an operator explicitly creates `cns/upstream_watch.yaml` (via `cns upstream init --write`) with `enabled: true`. Default mode is disabled (`enabled: false`), and `cns upstream check --offline` / `cns upstream status` inspect cached `.cns-local/upstream_state.json` locally with zero network calls for CI and local testing.
- **Zero-Noise `checked_clean` Filter:** Routine non-breaking patch releases and untouched documentation churn stay recorded cleanly in `0o600` `.cns-local/upstream_state.json` without opening cards or notifying operators; only actionable drift (controlled by `filter_mode`: `major_minor`, `major_only`, `breaking_only`, `all`, plus `yanked`, `deprecated`, `breaking_keywords`, and `canary_status: failed` signals) crosses into deduplicated Stream `#1 Inbox` items and `cns next`.

```sh
python3 cns/epic.py upstream init --dry-run
```

```sh
python3 cns/epic.py upstream status --json
```

See the [Upstream Drift Radar & Auto-Maintenance Handbook](handbooks/UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md) for full details.

[↑ Back to Top](#table-of-contents)

---

### 112. How do graduated remediation modes (`report_only`, `approve_pr`, `autopilot_patch`) stay safe and protect consuming repos?

Every upstream watch run evaluates `evaluate_upstream_drift_gate()`, exhaustively machine-checked across all `256` boolean states in Lean 4 `#78` (`UpstreamDriftGateMatrix.lean`, `0 sorry`, `0 axiom`), enforcing strict separation between detection and code changes:

1. **Three Graduated Modes (`remediation_mode`):** `report_only` (default) only updates state and emits `#1 Inbox` / `cns next` reports; `approve_pr` files the deduplicated `INB-*` card and enters `hold_remediation_gate` (awaiting explicit `cns resume-human` permission) before planning an isolated Draft PR; `autopilot_patch` is opt-in for any repository's own `owned_adapters` (bounded by `mandates.yaml` `dials.auto_pr == "draft"`, Layer 0.5, Autopilot v2 capability profile, suspicious-notes checks, isolated worktree, and Draft PR only — never pushing to `main` or auto-merging, and consuming repos never target `cns/`, `eos/`, or `framework/`).
2. **Hard Consuming-Repo Core-Boundary Protection:** In consuming repositories, `validate_owned_adapters()` rejects any watch targeting core SwarmCNS files (`framework/`, `cns/epic.py`, `.cns-board/`, `formal/`), and the Lean 4 `#78` gate enforces `deny_core_boundary_violation` whenever adapter boundaries fail (while `autopilot_patch` fails closed to `hold_remediation_gate` whenever any safety, mandate, or capability gate is unmet).
3. **SSRF, Expat XML & `0o600` State Protections:** Outbound checks enforce pinned-IP HTTPS redirects, block private/loopback/metadata IP ranges, parse Atom/RSS feeds safely via `xml.parsers.expat` (`disallow DOCTYPE`), and store local state under `0o600` `.cns-local/` with POSIX `flock` locking.

```sh
python3 cns/epic.py upstream check --card --json
```

```sh
python3 cns/epic.py upstream ack <watch_id> --version <tag>
```

[↑ Back to Top](#table-of-contents)

---

*Still have a question? Open a thread in [GitHub Discussions](https://github.com/swarmcns/swarmcns/discussions), email private support at [support@swarmcns.ai](mailto:support@swarmcns.ai), browse the 47 step-by-step [Handbooks & Runbooks](handbooks/README.md), or read [README.md](../README.md), [QUICKSTART.md](../QUICKSTART.md), [docs/ARCHITECTURE.md](ARCHITECTURE.md), and [SECURITY.md](../SECURITY.md).*
