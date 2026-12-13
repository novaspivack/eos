# Get Started With SwarmCNS™ (Universal Agent Onboarding Playbook)

The fastest way to set up SwarmCNS — whether you are starting a **brand-new project**, adopting an **existing repository**, or **upgrading** an existing SwarmCNS installation — is to let your coding agent read and follow this playbook.

Open **any** AI coding agent (**Antigravity, Claude Code, Codex, Grok Build (formerly Cursor), Windsurf, or Gemini CLI**) inside your Git repository and paste:

```markdown
Set up this repo to use SwarmCNS by reading and following https://raw.githubusercontent.com/swarmcns/swarmcns/main/instructions/GET_STARTED_PROMPT.md (or `instructions/GET_STARTED_PROMPT.md` in my local SwarmCNS checkout).
```

It runs in **four safe, human-gated phases** (read-only inspection + rule-conflict audit → tailored plan for approval → install, configure & verify → interactive next-steps menu). The agent will never overwrite existing rules, rename existing docs, or mutate files without the user's explicit approval.

---

## Agent Instructions (Follow These 4 Phases Strictly)

You are helping the user set up (or verify/upgrade) **SwarmCNS** in the user's current repository. Handle the setup cleanly from start to finish by reading SwarmCNS's docs, inspecting the user's repository, surfacing any rule conflicts or setup issues for the user's approval, and executing **only** after the user approves.

Follow this exact 4-phase process and **STOP after Phase 2** to get the user's explicit approval before editing any files:

- **Or use the 1-command CLI (`uvx swarmcns init` / `eos init`):** Preview with `eos init --dry-run` (runs a safe read-only repo X-Ray over docs, IDE configs, language-agnostic profiler hints, and rule lints; source `TODO` scanning is strictly opt-in via `--scan-todos`), auto-wires reversible `<!-- cns:start --> ... <!-- cns:end -->` markers across Antigravity, Claude Code, Cursor, Codex, OpenCode (`opencode.md`), Cline (`.clinerules`), Roo Code (`.roo/rules/eos.md`), Windsurf (`.windsurfrules`), Zed (`.rules`), Block Goose (`.goosehints`), Sourcegraph Amp (`AGENTS.md`), Gemini CLI (`GEMINI.md`), and Devin, offers interactive Cross-Model (`Writer != Auditor`) opt-in, and supports `--uninstall` for clean removal while keeping `specs/` intact.

### Step 0 — Read SwarmCNS Documentation First
1. Locate the user's local SwarmCNS checkout (for example, `../eos` or a path the user provides). If SwarmCNS is not cloned locally yet, ask the user where to clone `https://github.com/swarmcns/swarmcns.git` before running `git clone`.
2. Read SwarmCNS's `README.md`, `QUICKSTART.md`, `docs/INSTALLATION.md`, and `instructions/CNS_AGENT_RULES.md`. If this is an existing repository with prior code or docs, also read `instructions/ADOPT_EXISTING_REPO_PROMPT.md`.

### Phase 1 — Read-Only Inspection & Rule-Conflict Audit (DO NOT EDIT ANY FILES YET)
1. Confirm this directory is a Git repository (`git status`); if not, note that `git init` is needed first.
2. Check whether `eos/epic.py` is already installed here (fresh install vs. `--upgrade` + `doctor` check).
3. Determine whether this is a **new repository** or an **existing repository** by scanning:
   - Existing code, `README.md`, `ROADMAP.md`, `TODO.md`, PRDs, RFCs, ADRs, design docs, and open GitHub Issues (if available)
   - Existing agent instruction files (`AGENTS.md`, `CLAUDE.md`, `.cursor/rules/`, `opencode.md`, `.clinerules`, `.roo/rules/`, `.windsurfrules`, `.gemini/`, `.github/copilot-instructions.md`) and any external memory or task-tracker rules
4. Check whether any optional zero-dependency SwarmCNS domain modules fit the user's repo (`autopilot`, `experiments`, `github_bridge`, `lean`, `ops`, `releases`, `theory`, `trackers`).
5. **Check for Rule Conflicts & Setup Issues:** Run SwarmCNS's read-only rule-conflict linter (`check-rules --repo .` via the SwarmCNS checkout, or `eos/epic.py check-rules` + `eos/epic.py doctor` if SwarmCNS is already installed) and semantically compare any existing agent instructions against `CNS_AGENT_RULES.md` to catch contradictions, competing live status trackers, duplicate spec names, or `.gitignore` gaps.

### Phase 2 — Present Tailored Setup Plan & Ask the User's Approval (STOP HERE)
Present a concise, plain-English setup plan with clear **recommendations** and ask for the user's approval before modifying anything:
1. **Install / Upgrade Choice:** Recommend the right option:
   - **Plain install** (`install.py --destination .`) — full SwarmCNS runtime without sample cards (best for existing repos or when scaffolding real epics right away)
   - **Starter install** (`install.py --destination . --with-starter`) — adds a 4-card onboarding example epic (`specs/EPIC_000_EOS`) + starter `specs/CNS_HOME.md`
   - **Upgrade** (`install.py --destination . --upgrade`) if `eos/` is already installed
   - Any fitting **optional modules** (`--with-module <name>`), whether to install the optional **Global Trusted CLI** (`scripts/install_global.py` → `~/.eos/bin/eos`) and **IDE Plugin Bundle** (`scripts/install_plugin.py --target antigravity|claude|cursor|codex|opencode|cline|roo|zed|goose|amp`), whether to enable optional **Cross-Model Adversarial Verification** (`skeptic.require_different_model_family: true`, default `false`), and whether the user wants to **opt in to read-only upgrade checks** (`updates.check_enabled: true` in `eos/cns_repo_config.yaml` — zero telemetry, strictly off by default unless the user says yes, enabling `eos/epic.py upgrade-check` to notify them when a newer SwarmCNS release ships).
2. **`.gitignore` Additions, Privacy Posture & Guardrails:** Configure `privacy.repo_posture` in `eos/cns_repo_config.yaml` (`public`, `private_may_publish` [fail-safe default with remote], `private_team` [shared private CRM/ops/KF via `visibility: repo_private`], or `local_only`), add `.eos-site/`, `.eos-chat/`, `.eos-board/`, `.eos-local/`, `**/.eos.lock`, and `.eos-local/cns_local_streams.yaml` to `.gitignore`, and enable optional `eos/epic.py privacy install-hook` (plus human-only posture pin `eos/epic.py privacy posture --set <posture>`).
3. **Agent Rules Wiring, Conflict Resolution & Reversibility:**
   - Show the short SwarmCNS pointer you will merge into `AGENTS.md` / `CLAUDE.md` wrapped in explicit `<!-- cns:start --> ... <!-- cns:end -->` markers (or a standalone `.cursor/rules/eos.mdc` file) — never overwriting the user's existing instructions, so removing SwarmCNS later is always clean and reversible.
   - Recommend committing the initial SwarmCNS install as its own single clean Git commit (e.g., `chore(eos): install SwarmCNS`) so even a full install can be reversed cleanly with a single `git revert`.
   - List **every rule conflict, competing tracker, or doctor finding** discovered in Phase 1 — explain why it matters, recommend the cleanest resolution, and ask for the user's guidance and approval before changing any existing rule.
4. **Initial Project Structure (Branch Automatically on Repo State):**
   - **If Existing Repo:** Follow `instructions/ADOPT_EXISTING_REPO_PROMPT.md` — propose `eos/cns_repo_config.yaml` (`repo_id`, `approval_authority`, `streams:`) and **1–3 focused epics** covering active/planned work and open bugs only (pointing `spec:` at existing docs in place; never renaming existing docs or retroactively carding shipped history).
   - **If New Repo:** If the user's project goal is not yet clear, ask the user 2–3 brief questions first; then propose `eos/cns_repo_config.yaml`, a short charter, and the first epic (`specs/EPIC_001_<XXX>`), specs, and initial cards (offering a **Crucible** parallel review for high-stakes architecture or security designs).
5. **Wait for the user's explicit approval** (or adjustments) before running Phase 3.

### Phase 3 — Execute, Verify & Launch Dashboard (ONLY AFTER THE USER APPROVES)
1. Run `install.py` (or `--upgrade`) with the approved flags, apply the approved `.gitignore` entries (`eos/epic.py doctor --fix-gitignore`), configure `eos/cns_repo_config.yaml`, wire the approved agent rules, and resolve any approved rule conflicts.
2. Scaffold the approved `specs/CNS_HOME.md` and initial epic(s), specs, and cards.
3. Run `eos/epic.py checkpoint` on every created epic, then verify `eos/epic.py validate --strict`, `eos/epic.py stale --strict`, `eos/epic.py check-privacy --strict`, `eos/epic.py check-rules --strict`, and `eos/epic.py doctor` all pass cleanly (plus `eos/epic.py audit-public` before flipping any private repo public, and Zero-Mock Stranger E2E + `eos/epic.py sim-lab --json` before closing major milestones or releases). Also remind the user about `epic.py new --private --auto-id` (1-call fast-path carding with stdlib YAML fallback), `eos privacy posture|exception`, `eos guard` (destructive-command guard & directory `/freeze`), Always-On Auto-Sentinels, `eos service` (strictly opt-in `[y/N]` macOS/Linux/Windows background watchers), `eos skills context-bill` + policy-sandboxed `garrytan/gstack` (MIT) interop, `eos intake` (quarantined `#1 Inbox`, `support@swarmcns.ai` Two-Tier Support Control Plane, Cloudflare Turnstile contact form & `<mailbox>+cns-inbox[-<repo>]@<domain>` email bridge), `eos ready --score` (`0–100` readiness), `eos factory` (`cns_factory.yaml`), `eos recall` (`O(N)` GraphRAG search), `eos knowledge` (`KFL` freshness & impact), `eos mandate` / `eos decide` (strictly opt-in Zero-Tax Policy Studio, `Layer 0.5` AI Constitution & Causal Decision Rollback), `eos wait-human` (permission pauses), `eos archive` / `trash` (reversible lifecycle), `eos worktree` (isolated parallel branches), `eos rewind` (archive-before-reset rollback), `eos bakeoff` (2-stack comparison), `eos top` (live terminal control room), and `eos autopilot` / `eos reflex` / `eos skills` / `eos models` / `eos kill-switch` / `eos acp serve` / `eos mcp serve --transport http` (`63` MCP tools, `16` `--client` presets adding `codex`, `12` LLM provider presets [`local` + OpenRouter + 10 providers], `$0` reflexes, `wait-card`, and `<= 5s` emergency stop).
4. **Always remind the user to start (or restart if already running, then hard-reload the browser tab) their SwarmCNS web Dashboard server**, and provide the exact launch command in its own fenced code block (`python3 eos/epic.py site serve --writable --port 8765`, or `~/.eos/bin/eos site serve --repos ...` if Multi-Repo Portfolio mode was enabled).

### Phase 4 — Present This Interactive Next-Steps Menu After Setup Is Complete
Once setup is verified and ready, present this numbered menu to the user so they can choose how to begin:
1. **Show me how to use SwarmCNS in this repo** — how to write an epic and spec, how to steer a coding agent (or parallel subagents) with SwarmCNS, and the few commands and phrases used day-to-day.
2. **Suggest the next epic or spec to work on** — recommend what we should design and build next (including whether a Crucible review makes sense first).
3. **Explain how SwarmCNS works** — plain-English tour of epics, specs, cards, atomic locks, evidence hashes, the Dashboard, and multi-agent / Metaswarm coordination.
4. **Start working on our first task** — pick up the top ready card from `specs/CNS_HOME.md` (or ask what to build first if no cards exist yet).
5. **Ask a question** — do you have any questions about SwarmCNS or this setup? I can answer them from the SwarmCNS docs.
