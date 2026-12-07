# Get Started With EOS (Universal Smart Agent Prompt)

The fastest way to set up EOS — whether you are starting a **brand-new project**, adopting an **existing repository**, or **upgrading** an existing EOS installation — is to let your coding agent handle the entire setup for you.

1. Make sure EOS is cloned somewhere on your machine (or let your agent clone `https://github.com/novaspivack/eos.git` next to your project).
2. Open **any** AI coding agent (**Antigravity, Claude Code, Codex, Grok Build (formerly Cursor), Windsurf, or Gemini CLI**) inside your target repository.
3. Paste the prompt below.

It runs in **four safe, human-gated phases** (read-only inspection + rule-conflict audit → tailored plan for your approval → install, configure & verify → interactive next-steps menu). Your agent will never overwrite your existing rules, rename existing docs, or mutate files without your approval.

---

## Copy-Paste Universal Onboarding Prompt

```markdown
I want to set up (or verify/upgrade) **EOS (Epic Operating System)** in this repository. Please handle the setup cleanly from start to finish by reading EOS's docs, inspecting this repository, surfacing any rule conflicts or setup issues for my approval, and then executing only after I approve.

Follow this exact 4-phase process and **STOP after Phase 2** to get my approval before editing any files:

### Step 0 — Read EOS Documentation First
1. Locate my local EOS checkout (for example, `../eos` or a path I provide). If EOS is not cloned locally yet, ask me where to clone `https://github.com/novaspivack/eos.git` before running `git clone`.
2. Read EOS's `README.md`, `QUICKSTART.md`, `docs/INSTALLATION.md`, and `instructions/EOS_AGENT_RULES.md`. If this is an existing repository with prior code or docs, also read `instructions/ADOPT_EXISTING_REPO_PROMPT.md`.

### Phase 1 — Read-Only Inspection & Rule-Conflict Audit (DO NOT EDIT ANY FILES YET)
1. Confirm this directory is a Git repository (`git status`); if not, note that `git init` is needed first.
2. Check whether `eos/epic.py` is already installed here (fresh install vs. `--upgrade` + `doctor` check).
3. Determine whether this is a **new repository** or an **existing repository** by scanning:
   - Existing code, `README.md`, `ROADMAP.md`, `TODO.md`, PRDs, RFCs, ADRs, design docs, and open GitHub Issues (if available)
   - Existing agent instruction files (`AGENTS.md`, `CLAUDE.md`, `.cursor/rules/`, `.gemini/`, `.github/copilot-instructions.md`) and any external memory or task-tracker rules
4. Check whether any optional zero-dependency EOS domain modules fit this repo (`experiments`, `lean`, `ops`, `releases`, `theory`).
5. **Check for Rule Conflicts & Setup Issues:** Run EOS's read-only rule-conflict linter (`check-rules --repo .` via the EOS checkout, or `eos/epic.py check-rules` + `eos/epic.py doctor` if EOS is already installed) and semantically compare any existing agent instructions against `EOS_AGENT_RULES.md` to catch contradictions, competing live status trackers, duplicate spec names, or `.gitignore` gaps.

### Phase 2 — Present Tailored Setup Plan & Ask My Approval (STOP HERE)
Present a concise, plain-English setup plan with clear **recommendations** and ask for my approval before modifying anything:
1. **Install / Upgrade Choice:** Recommend the right option:
   - **Plain install** (`install.py --destination .`) — full EOS runtime without sample cards (best for existing repos or when we are about to scaffold real epics)
   - **Starter install** (`install.py --destination . --with-starter`) — adds a 4-card onboarding example epic (`specs/EPIC_000_EOS`) + starter `specs/EOS_HOME.md`
   - **Upgrade** (`install.py --destination . --upgrade`) if `eos/` is already installed
   - Any fitting **optional modules** (`--with-module <name>`), plus whether to install the optional **Global Trusted CLI** (`scripts/install_global.py` → `~/.eos/bin/eos`) for Multi-Repo Portfolio mode and zero-trust verification of external repos
2. **`.gitignore` Additions:** `.eos-site/`, `.eos-chat/`, `.eos-board/`, `.eos-local/`, `**/.eos.lock`, and `eos/eos_local_streams.yaml`.
3. **Agent Rules Wiring & Conflict Resolution:**
   - Show the short EOS pointer you will merge into `AGENTS.md` / `CLAUDE.md` / `.cursor/rules/` (never overwriting my existing instructions).
   - List **every rule conflict, competing tracker, or doctor finding** discovered in Phase 1 — explain why it matters, recommend the cleanest resolution, and ask for my guidance/approval before changing any existing rule.
4. **Initial Project Structure (Branch Automatically on Repo State):**
   - **If Existing Repo:** Follow `instructions/ADOPT_EXISTING_REPO_PROMPT.md` — propose `eos/eos_repo_config.yaml` (`repo_id`, `approval_authority`, `streams:`) and **1–3 focused epics** covering active/planned work and open bugs only (pointing `spec:` at existing docs in place; never renaming existing docs or retroactively carding shipped history).
   - **If New Repo:** If my project goal is not yet clear, ask me 2–3 brief questions first; then propose `eos/eos_repo_config.yaml`, a short charter, and our first epic (`specs/EPIC_001_<XXX>`), specs, and initial cards (offering a **Crucible** parallel review for high-stakes architecture or security designs).
5. **Wait for my explicit approval** (or adjustments) before running Phase 3.

### Phase 3 — Execute, Verify & Launch Dashboard (ONLY AFTER I APPROVE)
1. Run `install.py` (or `--upgrade`) with the approved flags, apply the approved `.gitignore` entries (`eos/epic.py doctor --fix-gitignore`), configure `eos/eos_repo_config.yaml`, wire the approved agent rules, and resolve any approved rule conflicts.
2. Scaffold the approved `specs/EOS_HOME.md` and initial epic(s), specs, and cards.
3. Run `eos/epic.py checkpoint` on every created epic, then verify `eos/epic.py validate --strict`, `eos/epic.py stale --strict`, `eos/epic.py check-rules --strict`, and `eos/epic.py doctor` all pass cleanly.
4. Give me the exact copy-ready command to launch the local writable EOS Dashboard (`python3 eos/epic.py site serve --writable --port 8765`, or `~/.eos/bin/eos site serve --repos ...` if Multi-Repo Portfolio mode was enabled).

### Phase 4 — Interactive Next-Steps Menu
Once setup is verified and ready, present this numbered menu so I can choose how to begin:
1. **Show me how to use EOS in this repo** — how to write an epic and spec, how to steer my coding agent (or parallel subagents) with EOS, and the few commands and phrases I'll actually use day-to-day.
2. **Suggest the next epic or spec to work on** — recommend what we should design and build next (including whether a Crucible review makes sense first).
3. **Explain how EOS works** — plain-English tour of epics, specs, cards, atomic locks, evidence hashes, the Dashboard, and multi-agent / Metaswarm coordination.
4. **Questions or jump straight into building** — answer any questions I have or start working on our first task right now.
```
