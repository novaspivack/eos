# EOS (Epic Operating System) — Always-On Pointer Rule

When working in a repository with EOS (`specs/EOS_HOME.md`, `_eos/`, or `eos/epic.py`):

1. **Rehydrate from live files:** Read `specs/EOS_HOME.md`, the active epic's `_eos/STATE.md` and append-only `_eos/DECISIONS.md`, and the target work card `_eos/work/<ID>.md` before editing. Follow `eos/EOS_AGENT_RULES.md` (or `framework/EOS_AGENT_RULES.md` inside EOS itself) and the repository's `AGENTS.md`.
2. **Load `eos-workflow` on demand:** Use the bundled `eos-workflow` skill for full execution steps, pre-dispatch `epic.py claim`, `epic.py verify` receipts, Direct-to-Live-Swarm Messaging, Pre-Push Last-Minute Directives checks, and Program Orchestrator protocols.
3. **Atomic ownership & clean staging:** Claim cards via `epic.py claim` before editing, respect `owns_paths`, stage only explicit file paths (`git add <file1> <file2>`), and release/checkpoint via `epic.py release` + `epic.py checkpoint` once verified.
4. **Zero-trust boundary:** For external or `team.mode: multi_user` repositories, invoke `~/.eos/bin/eos --repo <path> ...` and run `~/.eos/bin/eos verify-repo --strict --repo <path>` rather than executing untrusted repository-local scripts.
5. **Live board directives:** The Antigravity EOS plugin checks `.eos-board/` automatically on every turn via its `PreInvocation` hook (`hooks.json`). In non-hook IDEs or long unattended `/swarm` runs, arm `epic.py board watch --agent coordinator --epic <EPIC_ID> --wake-on-message` in the background, and acknowledge handled directives race-free with `epic.py board ack --agent coordinator --up-to <MSG-ID>` (also surfaced automatically on `claim`, `release`, `verify`, and `checkpoint`).
