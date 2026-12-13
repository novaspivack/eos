# SwarmCNS™ + Cognition Devin Integration Guide

Connect **Cognition Devin** (**Devin Cloud**, **Devin Bots**, **Devin Desktop**, **Devin CLI**, and **Devin Outposts**) to **SwarmCNS** so Devin collaborates safely alongside **Antigravity**, **Claude Code**, **Codex**, and **Grok Build / Cursor** on the same repository — with atomic file-scope locks, per-card spend caps, SHA-256 verification receipts, and zero network dependencies in SwarmCNS core.

## Table of Contents

1. [16 KiB-Safe AGENTS.md and Skills Wiring](#16-kib-safe-agentsmd-and-skills-wiring)
2. [Repeatable Devin Playbook](#repeatable-devin-playbook)
3. [Devin Lifecycle Hooks (Pre-Tool and Pre-Push)](#devin-lifecycle-hooks-pre-tool-and-pre-push)
4. [Native Devin MCP Setup (`--client devin`)](#native-devin-mcp-setup---client-devin)
5. [Bidirectional External Automation (Devin API and MCP)](#bidirectional-external-automation-devin-api-and-mcp)
6. [Honest Concurrency and Sandbox Semantics](#honest-concurrency-and-sandbox-semantics)
7. [Side-by-Side Devin Cloud + Claude Code / Antigravity Demo](#side-by-side-devin-cloud--claude-code--antigravity-demo)

---

## 16 KiB-Safe `AGENTS.md` and Skills Wiring

Devin reads the first **16 KiB** of `AGENTS.md` at session boot and loads skills on demand from `.agents/skills/<name>/SKILL.md`. Keep your root `AGENTS.md` lean by placing a compact SwarmCNS pointer block near the top and delegating full execution details to [`.agents/skills/cns-workflow/SKILL.md`](../../.agents/skills/cns-workflow/SKILL.md).

```markdown
## SwarmCNS Coordination Contract (Required)

- **State & Pause Check:** Run `python3 eos/epic.py board status` and read `specs/CNS_HOME.md` before editing.
- **Atomic Claim Before Editing:** Claim one ready card with explicit `--owns-paths` before touching code (`python3 eos/epic.py claim <CARD> --agent devin-cloud-1 --epic <EPIC_DIR> --owns-paths <paths...>`).
- **Refusals Are Hard Stops:** If `claim` refuses (`CardClaimedError`, `QueuePrecedenceError`, `SandboxRequiredError`), stop or pick a disjoint card / `--worktree`. Never force-release another agent's card.
- **Verification Receipts:** Run tests through `python3 eos/epic.py verify <CARD> --epic <EPIC_DIR> -- <cmd>` before `release --status done`.
- **Full Workflow Skill:** Follow `.agents/skills/cns-workflow/SKILL.md` and `eos/CNS_AGENT_RULES.md`.
```

For external or `multi_user` repositories, replace `python3 eos/epic.py` with the out-of-repo Global Trusted CLI (`~/.eos/bin/eos --repo /path/to/repo`) after verifying the checkout:

```sh
# 1. Verify repository manifest and check for IDE/MCP traps
~/.eos/bin/eos verify-repo --strict --repo /path/to/repo

# 2. Inspect board pause state and unread directives
~/.eos/bin/eos board status --repo /path/to/repo
```

[↑ Back to Top](#table-of-contents)

---

## Repeatable Devin Playbook

Save this repeatable **Devin Playbook** in your Devin workspace so every Devin Cloud or Devin Desktop run follows the same atomic claim, verification, and release loop.

### Playbook Steps

1. **Check board pause and ready queue:** Inspect pause state and pick the highest-priority unlocked card matching local capacity.
2. **Claim atomically with `owns_paths`:** Lock the card and its target files on the primary checkout (or pass `--worktree` and `--branch` for isolated edits).
3. **Respect budgets and circuit breakers:** Log token/cost spend with `eos usage record` and halt cleanly if `CardBudgetExceededError` or `reclaim.retry_loop_threshold` triggers.
4. **Capture a SHA-256 verification receipt:** Execute the real test suite via `epic.py verify` so SwarmCNS binds the receipt hash on completion.
5. **Validate and release cleanly:** Run `epic.py stale --strict`, release the card with `--status done`, and sync your user board shard across VMs.

```sh
# 1. Inspect board pause state and ready cards
python3 eos/epic.py board status
python3 eos/epic.py ready --epic specs/EPIC_001_APP --fit-local --json

# 2. Claim the card atomically with explicit file ownership
python3 eos/epic.py claim S1-01 --agent devin-cloud-1 --session-tool devin --epic specs/EPIC_001_APP --owns-paths app/billing.py tests/test_billing.py

# 3. Record token and USD spend against the active card budget
python3 eos/epic.py usage record --tokens 18500 --cost-usd 0.12 --card S1-01 --epic specs/EPIC_001_APP

# 4. Run real tests through epic.py verify to generate a SHA-256 receipt
python3 eos/epic.py verify S1-01 --epic specs/EPIC_001_APP --agent devin-cloud-1 -- pytest -q tests/test_billing.py

# 5. Confirm zero stale evidence and release cleanly
python3 eos/epic.py stale --strict
python3 eos/epic.py release S1-01 --agent devin-cloud-1 --status done --note "Verified tests and SHA-256 receipt" --epic specs/EPIC_001_APP

# 6. Sync cross-VM board shard (multi-user / multi-VM deployments)
python3 eos/epic.py board sync
```

### Per-Card Spend Budgets and Retry-Loop Circuit Breakers

Add optional per-card `budget:` ceilings inside card YAML front matter so Devin Cloud sessions stop automatically before runaway spend or wall-clock drift:

```yaml
budget:
  max_tokens: 120000
  max_cost_usd: 1.50
  max_wall_minutes: 45
```

SwarmCNS also enforces a local **retry-loop stall circuit breaker** (`reclaim.retry_loop_threshold`, default `5` in `eos/cns_repo_config.yaml`). When a session repeats the same failing command or tool call across bounded transcript tails, `epic.py reclaim --check-stalls` flags the stalled claim so a coordinator or watchdog can safely quarantine it (`stalled_dirty` -> `blocked`).

| Safeguard | Config Surface | Default / Behavior |
| :--- | :--- | :--- |
| **Per-card token/cost/wall cap** | Card `budget:` + `.eos-local/device_profile.json` | Fails closed with `CardBudgetExceededError` |
| **Rolling 24h node cap** | `.eos-local/device_profile.json` (`max_cards_per_day`, `max_daily_cost_usd`) | Fails closed with `QuotaExceededError` |
| **Retry-loop stall detector** | `reclaim.retry_loop_threshold` in `eos/cns_repo_config.yaml` | Default `5`; surfaces thrashing loops in `reclaim --check-stalls` |
| **Stale claim fencing** | Monotonic `claim_epoch` checked on `claim` / `release` | Fails closed with `StaleClaimEpochError` |

[↑ Back to Top](#table-of-contents)

---

## Devin Lifecycle Hooks (Pre-Tool and Pre-Push)

Configure **Devin Pre-Tool** and **Pre-Push** shell hooks so Devin Cloud or Devin CLI automatically pauses when the human sets an emergency pause, surfaces unread `.eos-board/` directives, and blocks pushes with unverified or stale evidence.

### Pre-Tool Hook Template (`devin-pre-tool-eos.sh`)

```sh
#!/usr/bin/env sh
set -eu

AGENT_ID="${CNS_AGENT:-devin-cloud-1}"

# 1. Abort tool execution if an emergency Metaswarm pause is active
PAUSE_JSON="$(python3 eos/epic.py board status --json)"
if python3 -c "import json,sys; d=json.loads(sys.argv[1]); sys.exit(0 if not d.get('paused') else 1)" "$PAUSE_JSON"; then
  :
else
  echo "BLOCKED: SwarmCNS board is PAUSED (check pause_epoch via epic.py board status)." >&2
  exit 2
fi

# 2. Surface unread directives targeted at this Devin session
python3 eos/epic.py board read --for "$AGENT_ID" --unread
```

### Pre-Push Hook Template (`devin-pre-push-eos.sh`)

```sh
#!/usr/bin/env sh
set -eu

AGENT_ID="${CNS_AGENT:-devin-cloud-1}"

# 1. Check for last-minute directives before pushing
python3 eos/epic.py board read --for "$AGENT_ID" --unread

# 2. Enforce tamper-evident receipts and strict epic validation
python3 eos/epic.py stale --strict
python3 eos/epic.py validate --strict --epic specs/EPIC_001_APP
```

*(In external or `multi_user` repos, substitute `~/.eos/bin/eos --repo "$REPO_ROOT"` in place of `python3 eos/epic.py`.)*

[↑ Back to Top](#table-of-contents)

---

## Native Devin MCP Setup (`--client devin`)

SwarmCNS provides a dedicated `--client devin` preset in `eos mcp config` that outputs a clean `stdio` JSON block (`mcpServers.eos` with `"type": "stdio"`) pointing at `~/.eos/bin/eos` when installed (or `python3 framework/epic.py` locally). It **never** writes a repo-local `.mcp.json` file, keeping supply-chain checks green.

```sh
# Generate Devin MCP config (Chief of Staff profile)
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client devin --agent devin-cos

# Generate read-only observer config for triage bots
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile readonly --client devin --agent devin-readonly

# Generate full execution config for an authorized Devin Cloud coding session
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile full --client devin --agent devin-cloud-1
```

Example JSON emitted by `--client devin`:

```json
{
  "mcpServers": {
    "eos": {
      "type": "stdio",
      "command": "~/.eos/bin/eos",
      "args": [
        "--repo",
        "/path/to/your-repo",
        "mcp",
        "serve",
        "--profile",
        "cos",
        "--agent",
        "devin-cos"
      ]
    }
  }
}
```

### Where to Paste the Config Across Devin Surfaces

| Devin Surface | Configuration Location | Recommended Profile |
| :--- | :--- | :--- |
| **Devin Desktop** | App Settings -> MCP Servers (user-level JSON) | `cos` or `full` |
| **Devin CLI** | User MCP config (`~/.config/devin/mcp.json` or CLI `mcp add`) | `full` |
| **Devin Outposts** | Outpost runner user/environment MCP config | `cos` or `full` |
| **In-VM Devin Cloud** | Session / Workspace MCP setup script (outside tracked repo files) | `full` (inside container) |

Root human-only escapes (`trust approve`, `trust allow-unsandboxed`, `--override-quota`, `team kick`, `sandbox shell/run`) remain blocked across **all** MCP profiles (`deny_human_only`). See the [Chief of Staff & MCP Integration Handbook](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) for the complete tool matrix.

[↑ Back to Top](#table-of-contents)

---

## Bidirectional External Automation (Devin API and MCP)

SwarmCNS core (`framework/`) stays **100% zero-network and zero-credential**. To automate bidirectional dispatch between your SwarmCNS ready queue and Cognition's cloud platform, run a thin external orchestrator script outside `framework/` (for example in CI or an operator runner) using Devin's REST API (`https://api.devin.ai/v3`) or hosted MCP endpoint (`https://mcp.devin.ai/mcp`).

### Step 1: Export Ready Cards From SwarmCNS

```sh
# Pull machine-readable ready cards (filter locally before dispatching)
python3 eos/epic.py ready --epic specs/EPIC_001_APP --json
```

### Step 2: Dispatch a Card to Devin Cloud (`api.devin.ai/v3`)

Pass `${DEVIN_API_KEY}` from your CI secret store or shell environment (never commit API keys to Git or `.eos-local/`):

```sh
# External dispatch example (runs outside SwarmCNS framework/)
curl -sS --fail -X POST "https://api.devin.ai/v3/sessions" \
  -H "Authorization: Bearer ${DEVIN_API_KEY}" \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Read specs/EPIC_001_APP/_eos/work/S1-01.md, claim S1-01 via epic.py claim --agent devin-cloud-1 --owns-paths app/billing.py, implement the change, run epic.py verify S1-01 --epic specs/EPIC_001_APP -- pytest -q, and open a PR."
  }'
```

*(You can also connect an orchestrator directly to Cognition's hosted MCP server at `https://mcp.devin.ai/mcp` alongside SwarmCNS's local `stdio` MCP server to create sessions, inspect status, and retrieve PR URLs.)*

### Step 3: Validate the Returned PR With `epic.py verify` and Skeptic QA

Before merging a Devin-authored PR, verify the receipt and run SwarmCNS's independent **Skeptic QA** audit on the completed card:

```sh
# 1. Verify evidence receipts and hashes on the PR branch
python3 eos/epic.py stale --strict --require-hashes

# 2. Run independent Skeptic QA audit on done cards
python3 eos/epic.py orchestrator skeptic --epic specs/EPIC_001_APP --solo --json

# 3. Run full strict epic validation
python3 eos/epic.py validate --strict --epic specs/EPIC_001_APP
```

[↑ Back to Top](#table-of-contents)

---

## Honest Concurrency and Sandbox Semantics

SwarmCNS gives first-class visibility for **Devin Cloud** containers without weakening bare-metal security boundaries.

### `devin-cloud` Sandbox Hints vs. Kernel Anti-Spoofing

`framework/cns_sandbox.py` inspects `DEVIN_SESSION_ID`, `DEVIN_WORKSPACE`, `DEVIN_ENV`, and `COGNITION_DEVIN` to surface `"devin-cloud"` in `cloud_agent_hints` when running inside a verified container:

```sh
# Inspect OS/kernel sandbox verification and cloud_agent_hints
python3 eos/epic.py sandbox status --json
```

Setting `DEVIN_SESSION_ID=1` on bare metal **never** bypasses `SandboxRequiredError`. `cns_trust.detect_sandbox_environment()` checks only root-owned OS and kernel containment markers (`/.eos-sandbox-verified`, `/.dockerenv`, `/run/.containerenv`, `/proc/1/cgroup`, `/proc/self/mountinfo`), so `cloud_agent_hints` stays strictly informational (`[]` on bare metal). See the [Cloud Workers, Elastic Nodes & Hardened Sandboxes Handbook](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) for details.

### Single-Host POSIX `flock` vs. Multi-VM Git-Ref Board Sync

| Deployment Topology | Locking & Sync Mechanism | What It Guarantees |
| :--- | :--- | :--- |
| **Single host** (Devin Desktop, Devin CLI, or worktrees on one VM) | Advisory POSIX `flock` on `_eos/.eos.lock` + `git rev-parse --git-common-dir` | Linearizable atomic `claim`, `release`, `owns_paths` overlap refusal, and monotonic `claim_epoch` across all local processes and worktrees. |
| **Separate Devin Cloud VMs** (isolated remote containers + laptops) | Isolated per-user orphan Git refs (`refs/eos/users/<handle>`) synced via `epic.py board sync` + Git PR merge | Zero cross-user board merge conflicts (`messages.jsonl` / `presence.json` shards), cross-VM pause propagation (`refs/eos/control`), and PR-time Git conflict detection across separate VMs. |

Always run `board sync` when entering or leaving a remote Devin Cloud VM so cross-VM presence, pause state, and directives stay current:

```sh
# Pull latest team board shards and control pause state
python3 eos/epic.py board sync --pull-only

# Push this VM's local board shard (refs/eos/users/<handle>)
python3 eos/epic.py board sync --push-only
```

[↑ Back to Top](#table-of-contents)

---

## Side-by-Side Devin Cloud + Claude Code / Antigravity Demo

Run the offline zero-collision demo in [`examples/collision-lab/devin_cross_agent_demo.py`](../collision-lab/devin_cross_agent_demo.py) to watch **Devin Cloud (`devin-cloud-1`)**, **Claude Code (`claude-code-1`)**, and **Antigravity (`antigravity-coord`)** collaborate in a disposable temporary Git repository with zero API keys:

```sh
# Run the offline cross-agent zero-collision demo and print JSON verification summary
python3 examples/collision-lab/devin_cross_agent_demo.py --json
```

The demo verifies six guarantees end to end:

1. **`devin-cloud` hint detection:** Surfacing `"devin-cloud"` inside verified containers while returning `[]` on bare metal.
2. **Disjoint parallel claims:** `antigravity-coord` (`S1-01` -> `app/api.py`), `claude-code-1` (`S1-02` -> `app/auth.py`), and `devin-cloud-1` (`S1-03` -> `app/billing.py`) claim concurrently with distinct `session_tool` presence entries.
3. **Mechanical `owns_paths` overlap refusal:** `devin-cloud-1` is hard-refused (`CardClaimedError`) when attempting to claim `S2-01` touching `app/auth.py` while `claude-code-1` holds `S1-02`.
4. **Monotonic `claim_epoch` fencing:** Releasing with a stale `expected_claim_epoch` fails closed with `StaleClaimEpochError`.
5. **Cross-VM Git-ref board sync:** Messages flow between the primary checkout (`alice`, `claude-dev`) and the isolated Devin Cloud VM (`devin-bot`) via `refs/eos/users/<handle>`.
6. **SHA-256 verification receipts:** All three cards execute real `unittest` checks via `run_card_verification()`, record 64-hex SHA-256 digests, release cleanly, and pass `epic.validate` with `0` stale evidence items.

See [`examples/collision-lab/README.md`](../collision-lab/README.md) for the full multi-IDE collision lab guide.

[↑ Back to Top](#table-of-contents)
