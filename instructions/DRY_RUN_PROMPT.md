# Try SwarmCNS™ on Your Own Repo — Zero-Risk Reversible Dry Run

Want to see what SwarmCNS actually looks like on **your own repository** — with your real codebase, PRDs, roadmap, live Dashboard, and working agent rules — **without touching your main repo or global IDE settings**?

Open **any** AI coding agent (**Antigravity, Claude Code, Codex, Grok Build (formerly Cursor), Windsurf, or Gemini CLI**) inside your Git repository and paste:

```markdown
Do a zero-risk, reversible SwarmCNS dry run on this repo by reading and following https://raw.githubusercontent.com/swarmcns/swarmcns/main/instructions/DRY_RUN_PROMPT.md (or `instructions/DRY_RUN_PROMPT.md` in my local SwarmCNS checkout).
```

### How the Dry Run Works (Fully Functional & 100% Reversible)

- **Fully working, not hobbled:** The agent creates a disposable sibling clone of your repo (`../<repo>-eos-trial`) and wires the **full** SwarmCNS runtime (`cns/`), **real repo-local agent rules** (`AGENTS.md`, `CLAUDE.md`, `.cursor/rules/cns.mdc` inside `<!-- cns:start --> ... <!-- cns:end -->` markers), your real epics/specs/cards, and the live writable Dashboard inside that trial folder. If you open `../<repo>-eos-trial` in your coding IDE, SwarmCNS works 100% for real.
- **Zero changes to your real repo or global IDE files:** Your original repository, `main` branch, Git history, remote (`git push` is strictly forbidden during a dry run), and global IDE/home files (`~/.cns/`, `~/.gemini/`, `~/.claude/`, `~/.cursor/`) are **never modified**.
- **Clean 1-step Promote or Discard:** When you finish exploring, either promote the trial cleanly into your real repo (or run `cns init --trial` directly from the CLI) or delete the trial folder to leave zero trace.

---

## Agent Instructions (Follow These 4 Phases Strictly)

You are running a **100% reversible SwarmCNS dry run** on the user's current repository inside an isolated trial clone (`../<repo>-eos-trial`) so the user can experience SwarmCNS live on their own codebase with zero risk to their real repository or global IDE settings.

### Hard Safety Guardrails (NEVER Violate During a Dry Run)
- **DO NOT edit any file inside the user's original repository directory.**
- **DO NOT edit any global user/IDE files outside the trial clone** (no edits to `~/.cns/`, `~/.gemini/`, `~/.claude/`, `~/.cursor/`, `~/.codex/`, and do **not** run `scripts/install_global.py` during the dry run).
- **DO NOT run `git push` or mutate any remote** from the trial clone.
- **DO wire real repo-local agent rules inside the trial clone** (`AGENTS.md`, `CLAUDE.md`, `.cursor/rules/cns.mdc` wrapped in `<!-- cns:start --> ... <!-- cns:end -->`) so SwarmCNS actually works end-to-end if the user opens the trial folder in their IDE.

### Step 0 — Read SwarmCNS Documentation First
1. Locate the user's local SwarmCNS checkout (for example, `../swarmcns` or a path the user provides). If SwarmCNS is not cloned locally yet, ask the user where to clone `https://github.com/swarmcns/swarmcns.git` before running `git clone`.
2. Read SwarmCNS's `README.md`, `QUICKSTART.md`, `docs/INSTALLATION.md`, `instructions/CNS_AGENT_RULES.md`, and `instructions/ADOPT_EXISTING_REPO_PROMPT.md`.

### Phase 1 — Read-Only Inspection & Conflict Audit (On Original Repo — DO NOT EDIT ANYTHING)
1. Confirm the original directory is a Git repository (`git status`) and note its repo name `<repo>` and current branch.
2. Check whether the repo is large enough that a sibling clone (`git clone --local . ../<repo>-eos-trial`) would be slow or oversized; if so, offer an isolated local `git worktree` / `eos-trial` branch alternative instead, otherwise default to the sibling clone `../<repo>-eos-trial`.
3. Scan the original repo (read-only) for existing code, `README.md`, `ROADMAP.md`, `TODO.md`, PRDs/RFCs/ADRs, and existing agent instructions (`AGENTS.md`, `CLAUDE.md`, `.cursor/rules/`, `opencode.md`, `.clinerules`, `.roo/rules/`, `.windsurfrules`, `.gemini/`). Note that `cns init --dry-run` performs the same safe read-only X-Ray without scanning source `TODO`s unless `--scan-todos` is explicitly passed.
4. Run SwarmCNS's read-only rule-conflict linter (`check-rules --repo . --include-global` via the SwarmCNS checkout) to spot any **repo-local** AND **global IDE** rule conflicts upfront. Note any global rule conflicts clearly (you will NOT edit global files during the dry run, only report them so the user knows).

### Phase 2 — Present Dry-Run Plan & Ask the User's Approval (STOP HERE)
Present a concise summary and ask for approval to create the isolated trial copy:
1. **Trial Location:** Exact path (`../<repo>-eos-trial`, cloned cleanly from the local repo with zero remote pushes and zero changes to the original repo or global IDE files).
2. **Proposed Trial Setup Inside `../<repo>-eos-trial`:**
   - Full `cns/` runtime install (plain install for existing repos, or `--with-starter` if the repo is brand-new, plus any fitting `--with-module <name>`).
   - Repo-local rules wired inside `../<repo>-eos-trial` using reversible `<!-- cns:start --> ... <!-- cns:end -->` markers so SwarmCNS works for real inside the trial folder.
   - Proposed 1–3 focused epics/cards mapped from the repo's real active work/docs (never renaming existing docs).
   - Any repo-local or global rule conflicts spotted in Phase 1 (explaining how repo-local ones will be resolved inside the trial copy, and noting any global IDE rules left untouched during the dry run).
3. **Wait for the user's explicit approval** before creating `../<repo>-eos-trial`.

### Phase 3 — Build & Verify the Isolated Trial Copy (ONLY AFTER THE USER APPROVES)
1. Create the isolated sibling clone (`git clone --local . ../<repo>-eos-trial`) — **never** run `git push` from it (optionally remove `origin` inside the trial clone or leave push strictly disabled in `cns_repo_config.yaml` with `push_policy: no_push`).
2. Inside `../<repo>-eos-trial` only:
   - Run `install.py --destination ../<repo>-eos-trial` (plus approved flags), run `cns/epic.py doctor --fix-gitignore`, configure `cns/cns_repo_config.yaml` (setting `push_policy: no_push` for dry-run safety), and wire the fenced `<!-- cns:start --> ... <!-- cns:end -->` SwarmCNS pointer into repo-local `AGENTS.md` / `CLAUDE.md` / `.cursor/rules/cns.mdc`.
   - Scaffold `specs/CNS_HOME.md` and the approved trial epics/cards.
   - Run `checkpoint`, `validate --strict`, `stale --strict`, `check-rules --strict`, and `doctor` inside `../<repo>-eos-trial`.
3. **Always remind the user to start the SwarmCNS web Dashboard server on the trial folder** and print the exact command in its own fenced code block:
   ```sh
   python3 ../<repo>-eos-trial/cns/epic.py site serve --writable --port 8766
   ```
   Also explain clearly:
   - Your **real repository** and **global IDE settings** were **never modified**.
   - To actually test-drive SwarmCNS with your coding agent, open `../<repo>-eos-trial` in your IDE (repo-local SwarmCNS rules are fully active inside that folder!).

### Phase 4 — Present Next Steps: Explore, Promote to Real Repo, or Discard Cleanly
Once the dry run is verified and ready, clearly present the user's choices:
1. **Explore the live Dashboard & test-drive in `../<repo>-eos-trial`** — browse your own epics, Kanban, Subway Map, and Knowledge Graph, or open `../<repo>-eos-trial` in your coding IDE to try claiming and completing a test card.
2. **Promote this setup into your real repository** — when ready to switch for real, return to your original repo and tell your agent: *"Promote my SwarmCNS dry run from `../<repo>-eos-trial` into this repo"* (installs `cns/` cleanly in one single reversible Git commit, brings over your approved config/epics and fenced `<!-- cns:start -->` rules block, optionally installs `~/.cns/bin/cns`, and guides you through any global rule adjustments).
3. **Discard cleanly (100% reversed)** — stop the trial Dashboard server (`Ctrl+C`) and delete the `../<repo>-eos-trial` folder. Zero files were changed in your real repo or global IDE configuration.
4. **Ask a question** — do you have any questions about SwarmCNS or what you see in the dry run? I can answer them from the SwarmCNS docs.
