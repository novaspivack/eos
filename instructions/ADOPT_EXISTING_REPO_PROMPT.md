# Adopting SwarmCNS™ in an Existing Repository (Copy-Paste Agent Prompt)

Already have a working repository with PRDs, RFCs, ADRs, `ROADMAP.md`, `TODO.md`, GitHub Issues, or scattered design notes — and **no** SwarmCNS epics yet?

> **Want your coding agent to handle installing *and* adopting SwarmCNS in one shot?** Use the universal prompt in **[instructions/GET_STARTED_PROMPT.md](GET_STARTED_PROMPT.md)** instead. Use this prompt if you have already run `install.py` and want the focused existing-repo adoption flow.

1. First, install SwarmCNS into your Git repository:
   ```sh
   python /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo
   ```
2. Then open your AI coding tool (**Antigravity, Claude Code, Codex, or Grok Build (formerly Cursor)**) in `/path/to/your-repo` and paste the prompt below.

It runs in **three safe, human-gated phases** (read-only inventory → proposed SwarmCNS map for your approval → clean scaffolding & verification), never moves or renames your existing docs without permission, and avoids bloating SwarmCNS with hundreds of already-finished historical tickets.

---

## Copy-Paste Prompt

```markdown
We just installed SwarmCNS (`cns/epic.py`) into this existing Git repository and want to onboard our current project state cleanly into SwarmCNS without disrupting our existing codebase or renaming existing docs.

Follow this exact 3-phase process and STOP after Phase 2 to get my approval before creating any SwarmCNS epics, cards, or config edits:

### Phase 1 — Read-Only Discovery & Inventory (DO NOT EDIT ANY FILES YET)
1. Confirm this directory is a Git repository (`git status`) and check `cns/epic.py` and `cns/CNS_AGENT_RULES.md` exist.
2. Scan the repository for existing planning, design, and tracking artifacts — whatever this repo calls them:
   - Existing specs, PRDs, RFCs, ADRs, design docs (`docs/`, `design/`, `rfcs/`, `specs/`, `adr/`, `notes/`)
   - Roadmaps, changelogs, task lists (`ROADMAP.md`, `TODO.md`, `BACKLOG.md`, `PLAN.md`, `CHANGELOG.md`)
   - Open GitHub Issues / Milestones / PRs (if `gh` CLI is authenticated and available; skip gracefully if not)
   - Active feature branches or obvious `TODO`/`FIXME` hotspots if relevant
   - Existing agent instruction files (`AGENTS.md`, `CLAUDE.md`, `.cursor/rules/`) and any configured external agentic memory tools or trackers (e.g., `TODO.md` tracking rules, Mem0/Letta/Notion/Obsidian memory instructions)
3. **Audit for Rule Conflicts & Memory Overlap:** Run `eos/epic.py check-rules` (read-only) and semantically compare existing agent instructions against `eos/CNS_AGENT_RULES.md`, noting any contradictions or ambiguities (e.g., incompatible card/spec numbering, competing task trackers, in-place edits to `DECISIONS.md`, bypassing `claim`/`owns_paths`, `git add -A` in multi-agent workflows, or duplicating live repo state into an external agentic memory).
4. **Do NOT move, rename, or rewrite any existing docs, rules, or code.**

### Phase 2 — Propose an SwarmCNS Adoption Map (STOP & ASK MY APPROVAL)
Present a concise, actionable onboarding plan covering:
1. **Repository config (`cns/cns_repo_config.yaml`):** Suggested `repo_id`, `approval_authority`, `push_policy`, and `streams:` mapping:
   - Map any existing living notes/RFC/ADR folders (`kind: markdown_dir`) or watchlists (`kind: markdown_table`) as Dashboard streams right where they already live.
   - Ask if I have any private/local-only streams (such as a CRM or founder notes) that belong in gitignored `cns/cns_local_streams.yaml`.
2. **Initial Epics & Cards (Anti-Bloat Rule):**
   - **Do NOT retroactively create cards for hundreds of already-shipped historical features.** Summarize already-shipped foundation work in a single baseline context note (or link to `README.md`/`docs/`).
   - Propose **1–3 focused initial epics** (`EPIC_001_<XXX>`, etc.) covering **only**:
     - Active in-flight work (`in_progress` or `todo`),
     - Upcoming planned milestones / roadmap items (`todo`),
     - Known open bugs or high-priority tech debt (`todo`), and
     - Optionally a `DEFERRED/EPIC_099_IDE` Ideas Backlog for unscheduled future ideas (`deferred`).
   - For each proposed card, show which existing PRD / RFC / ADR / design doc it will point to via `spec: [...]` (keeping existing file paths!), or flag major active features that currently have no design doc so I can decide whether to write a short spec.
3. **Agent Rules Wiring & Conflict Resolution:**
   - Show the exact short section you plan to merge into `AGENTS.md` / `CLAUDE.md` / `.cursor/rules/cns.mdc` pointing to `cns/CNS_AGENT_RULES.md` (and ask whether I also want to opt into the recommended spec numbering in `cns/EPIC_DEVELOPMENT_DISCIPLINE.md` or keep my repo's existing doc naming).
   - List every rule conflict or external-agentic-memory overlap found in Phase 1, with a **recommended resolution** for each, and ask for my explicit approval before changing any existing rule.
4. **Ask me to confirm or tweak the plan before running Phase 3.**

### Phase 3 — Scaffold, Configure & Verify (ONLY AFTER I APPROVE)
1. Update `cns/cns_repo_config.yaml` with the approved `repo_id`, `approval_authority`, and `streams:`.
2. Add `.cns-site/`, `.cns-chat/`, `.cns-board/`, `.cns-local/`, `**/.cns.lock`, and `cns/cns_local_streams.yaml` (plus legacy `.eos-site/`, `.eos-chat/`, `.eos-board/`, `.eos-local/`, `**/.eos.lock` if migrating) to `.gitignore` (or run `cns/epic.py doctor --fix-gitignore`).
3. Initialize the approved epics (`cns/epic.py init`), create the approved cards (`cns/epic.py new`) pointing `spec:` at existing docs where applicable, record any major standing architectural decisions in `_cns/DECISIONS.md`, and create a short `specs/CNS_HOME.md`.
4. Wire the localized SwarmCNS rules pointer into `AGENTS.md` / `CLAUDE.md` / `.cursor/rules/`.
5. Run `cns/epic.py checkpoint --epic <EPIC_DIR>` on every created epic and confirm `validate --strict: OK` with zero errors.
6. Build a quick verification snapshot (`cns/epic.py site build --out .cns-site`), **remind me to start (or restart if already running, then hard-reload the browser tab) the SwarmCNS web Dashboard server**, and print the exact launch command (`python3 cns/epic.py site serve --writable --port 8765`) inside its own fenced code block.
```
