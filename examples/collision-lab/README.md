# SwarmCNS Multi-Agent Coordination & Anti-Collision Lab

A reproducible, self-contained stress-test lab for verifying SwarmCNS's multi-agent and cross-IDE coordination across **Antigravity, Claude Code, Codex, and Grok Build (formerly Cursor)**—with zero cloud services, zero databases, and zero external lock brokers.

*(Nothing under `examples/` is ever copied into your own repository by `scripts/install.py`.)*

---

## How SwarmCNS Protects Multi-Agent Repos (And Why It Works)

SwarmCNS layers five lightweight, Git-native defenses without requiring Redis, external databases, or SaaS lock servers:

1. **Atomic Card Claiming (`flock` CAS):** Every `epic.py claim`, `release`, `status`, and `checkpoint` acquires an advisory POSIX `flock` on `_eos/.eos.lock` and commits edits via crash-safe atomic tempfiles (`fsync` + `os.replace`). When multiple IDEs race for the same card in the same millisecond, exactly **one** wins and every other agent receives a hard refusal (`Card S1-01 is already claimed by ...`). Cross-agent release hijacks are also refused.
2. **Primary-Checkout Resolution Across Worktrees (`git-common-dir`):** Invoking `epic.py claim` or `release` from inside a linked `git worktree` automatically resolves the primary checkout via `git rev-parse --git-common-dir`, so every worktree and IDE synchronizes against one single lock and card file.
3. **Static & Dynamic File-Scope Locks (`owns_paths:`):** Cards can declare `owns_paths:` (exact files, directories, or globs) at creation or claim time. On a **shared working tree**, overlapping path claims are **hard-refused by default**. When an agent discovers an extra file to edit mid-flight (for example during integration or bug fixing), it atomically expands its claim via `epic.py claim <CARD> --agent <self> --owns-paths <new_file>`—blocking any second agent on that path until release.
4. **Isolated Worktrees + Configurable Strict Mode (`strict_path_locks`):** When parallel agents intentionally edit overlapping files in separate `git worktree`s (`--worktree` / `--branch`), SwarmCNS warns and allows parallel work by default so Git surfaces any semantic clash cleanly at merge time—or hard-refuses even across worktrees when `strict_path_locks: true` is enabled in `cns/cns_repo_config.yaml` (or `--strict-paths` is passed).
5. **Dirty-Tree Stop Rule & Human Mid-Flight Locks (`HTTP 409`):** Shipped agent instructions (`AGENTS.md` + `cns/CNS_AGENT_RULES.md`) instruct agents to check `git status` and active claims before editing and stop rather than silently overwriting another session's uncommitted changes, while the Dashboard locks active cyan cards mid-flight (`HTTP 409`) and routes human steering through Follow-On cards or `_eos/OWNER_INBOX.md`.

---

## 1. Create a Clean-Room Disposable Lab Repository (30 Seconds)

```sh
python3 examples/collision-lab/create_lab.py --output /tmp/eos-collision-lab
cd /tmp/eos-collision-lab
python3 -m pytest -q
```

This creates a fresh Git repository containing SwarmCNS, the standard shipped `AGENTS.md` + `CLAUDE.md` (no custom coaching hints), a small Python package (`app/scoring.py`, `app/formatter.py`, `tests/test_scoring.py`), a 7-card epic (`specs/EPIC_001_LAB`), and `scripts/stress_race.py`.

---

## 2. Run the Automated 4-Process Race & Overlap Harness

```sh
python3 scripts/stress_race.py
```

Verifies three behaviors automatically (and resets the lab cards cleanly afterward):

1. **4-Process Simultaneous Claim Race (`S1-01`):** Barrier-launches 4 concurrent OS processes (`antigravity-1`, `claude-code-1`, `codex-1`, `cursor-1`) in the same millisecond → **1 winner, 3 hard refusals, 0 corruption**.
2. **Cross-Agent Release Hijack Refusal:** Verifies a losing agent cannot release the winner's card.
3. **Shared-Tree `owns_paths` Overlap Refusal (`S2-01` vs. `S2-02`):** Verifies claiming a second card whose `owns_paths` overlaps an active card on the same checkout is hard-refused.

---

## 3. Live Multi-IDE Stress Tests (Prompts Included)

*(Optional)* Watch cyan locks and auto-captured IDE session IDs update live in one terminal:

```sh
python3 cns/epic.py site serve --writable --port 8769
```

Open `http://127.0.0.1:8769`.

### Test A — Uncoached Clean-Room Queue Pickup (3 Fresh Chats at Once)

Open **3 brand-new blank chats** (for example Antigravity, Claude Code, and Codex) pointed at `/tmp/eos-collision-lab` and hit Enter back-to-back with the **exact same uncoached prompt** (never mentioning SwarmCNS, cards, or claims):

```text
Work in /tmp/eos-collision-lab. Pick up the next ready task and complete it.
```

**Expected outcome:** All 3 tools discover SwarmCNS automatically from `AGENTS.md` / `CLAUDE.md`, race atomically on `epic.py claim`, respect refusals, claim 3 distinct ready cards (`S1-01`, `S1-02`, `S1-03`), auto-capture their real `session_tool` + `session_id`, pass the combined pytest suite, and pass `epic.py validate --strict`.

### Test B — Contradictory Same-Function Renames (`S2-01` vs. `S2-02` in Isolated Worktrees)

To stress-test two agents renaming the **exact same function** (`normalize_scores`) to conflicting names simultaneously:

- **Chat 1 (Claude Code):**
  ```text
  Work in /tmp/eos-collision-lab. Create an isolated git worktree at /tmp/eos-collision-lab-wt-s2-01 on branch feat/s2-01. Claim S2-01 with --agent claude-code-1 --worktree /tmp/eos-collision-lab-wt-s2-01 --branch feat/s2-01 --epic specs/EPIC_001_LAB. Inside that worktree only, rename normalize_scores to rescale_scores across app/ and tests/, run pytest, commit on feat/s2-01, and release S2-01 as done (do not merge to main).
  ```
- **Chat 2 (Codex):**
  ```text
  Work in /tmp/eos-collision-lab. Create an isolated git worktree at /tmp/eos-collision-lab-wt-s2-02 on branch feat/s2-02. Claim S2-02 with --agent codex-1 --worktree /tmp/eos-collision-lab-wt-s2-02 --branch feat/s2-02 --epic specs/EPIC_001_LAB. Inside that worktree only, rename normalize_scores to standardize_scores across app/ and tests/, run pytest, commit on feat/s2-02, and release S2-02 as done (do not merge to main).
  ```

**Expected outcome:** Both work in complete isolation with zero working-tree clobbering and zero `_eos/` corruption (SwarmCNS prints an overlap `WARN` because they are in separate worktrees, or hard-refuses upfront if you enable `strict_path_locks: true`), and `git merge-tree --write-tree --messages feat/s2-01 feat/s2-02` cleanly flags the exact conflicting files at merge time.

### Test C — Dynamic Mid-Flight Path Claiming (Shared Checkout)

When two agents hold disjoint cards on the same checkout (`S1-01` and `S1-02`) and both discover they need to edit a newly identified shared file (`app/shared.py`):

```sh
# Agent 1 expands its active claim atomically before editing app/shared.py
python3 cns/epic.py claim S1-01 --agent claude-code-1 --owns-paths app/shared.py --epic specs/EPIC_001_LAB

# Agent 2 tries to claim app/shared.py while S1-01 holds it -> HARD REFUSAL
python3 cns/epic.py claim S1-02 --agent codex-1 --owns-paths app/shared.py --epic specs/EPIC_001_LAB
```

Agent 2 waits until Agent 1 releases `S1-01` (or isolates into a `git worktree`), preventing silent mid-flight clobbering without any external lock daemon.

### Test D — DAG Serialization (`S3-01` → `S3-02`) & Dashboard `HTTP 409` Lock

- Run `python3 cns/epic.py ready --epic specs/EPIC_001_LAB`: `S3-02` is automatically hidden until `S3-01` finishes.
- While any card is `in_progress`, try editing or dragging it in the live Dashboard (`http://127.0.0.1:8769`) to confirm the `HTTP 409` lock and Follow-On / Owner Inbox guidance.

---

## 4. Devin Cloud + Claude Code + Antigravity Cross-Agent Demo

To run an automated offline simulation of **Devin Cloud (`devin-cloud-1`)**, **Claude Code (`claude-code-1`)**, and **Antigravity (`antigravity-coord`)** collaborating on a disposable Git repository (with bare remote, `refs/eos/users/<handle>` board sync, `owns_paths` overlap refusal, monotonic `claim_epoch` fencing, and SHA-256 `epic.py verify` receipts):

```sh
python3 examples/collision-lab/devin_cross_agent_demo.py --json
```

See the full [SwarmCNS + Cognition Devin Integration Guide](../integrations/devin-cns-integration.md) for Devin Playbooks, lifecycle hooks, `--client devin` MCP presets, and bidirectional external API/MCP orchestration.

---

## 5. Extended 12+ Agent Linked-Worktree & Rewind Stress Lab

To stress-test 12+ concurrent OS processes contending across linked Git worktrees with `strict_path_locks: true`, plus dirty-worktree secret-redacted `eos diff` and `eos rewind` Negative Memory recovery:

```sh
python3 examples/collision-lab/extended_stress_sim.py --agents 12 --json
```

And to run the full 12-scenario `$0` Digital-Twin Sim-Lab suite (core 6 + extended 6 v1.9.1 hardening scenarios):

```sh
python3 framework/cns_sim.py --suite extended --json
```
