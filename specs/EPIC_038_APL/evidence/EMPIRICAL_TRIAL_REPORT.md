# EPIC_038_APL — Empirical Trial Report (`S2-01`)

- **Card:** `S2-01` (`EPIC_038_APL`)
- **Date:** `2026-12-13`
- **Scope:** Mode 1 (`$0.00`) deterministic 7+1 benchmark matrix, 20-agent & 50-agent chaos scale simulations, non-destructive built-in runner CLI & `scrub_forbidden_env()` probes, `--mode live` stopping-bound verification, and code-anchored defect triage (`P0`/`P1`/`P2`).

---

## Executive Verdict

- **Deterministic Core & Scale Infrastructure:** **PASS (`100%`)** — All **8/8** test-lab suites (`36/36` checks) completed at `$0.00` in **`50.760s`**, `pytest tests/test_advanced_test_lab.py -q` passed **`6/6`** in **`119.42s`**, and both **20-agent** (`17.383s`, `26.1 claim_ops/s`) and **50-agent** (`24.779s`, `34.0 claim_ops/s`) POSIX `flock` + `--chaos` scale simulations passed with **`0` double-claims, `0` corrupted cards, and `0` lost `.cns-board/` messages**.
- **Real-World Runner & Multi-Epic Readiness:** **FAIL / CONDITIONAL (`5 P1`, `4 P2`)** — Probing real CLI binaries (`codex`, `claude`, `agy`, `opencode`), bare stdlib Python without `PyYAML`, and cross-epic / multi-persona dispatch paths uncovered **5 P1 defects** (stdlib YAML fallback crash on `framework/cns_repo_config.yaml`, cross-epic worktree directory collision, silent `claim_card()` exception swallow, `L1_code` vs. `L3_spec_and_backlog` governance envelope mismatch for autonomous read-only personas, and non-interactive edit-permission gaps on built-in runners) plus **4 P2 rough edges**.

---

## 1. Mode 1 (`$0.00` Deterministic) Matrix — All 7+1 Suites

**Reproduction command (with PyYAML-enabled Python):**

```bash
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
```

**Observed summary:** `passed=true`, `suites_passed=8/8`, `total_cost_usd=$0.0000`, `total_wall_seconds=50.760s`.

| Suite ID | Bench | Lab Epic | Checks | Wall (s) | Why Stopped / Key Observed Metrics |
| :--- | :--- | :--- | :---: | ---: | :--- |
| `s1_engineering_selfheal` | `autopilot` | `EPIC_001_ENG` | **6/6** | `5.641` | `allow_dispatch` — `waves=2`, `self_heal_retries=1` (3A fixed seeded rate-limiter bug), `done_journal_entries=2` |
| `s2_research_breakthrough` | `autopilot` | `EPIC_002_RES` | **6/6** | `7.049` | `all_research_cards_verified` — `persona_write_scope_denied`, `deny_blocking_decision`, `counterexamples=0` across 200 trials, `3` personas exercised |
| `s3_autonomy_dials` | `autopilot` | `EPIC_003_AUT` | **5/5** | `8.085` | `all_autonomy_tiers_verified` — `5` tiers: `deny_profile_disallows_card`, `canary_wave1_limit`, multi-wave unlock, `shadow_observe_only` vs `deny_policy_rule`, `wait-human` (`rc=3`) + `deny_awaiting_human` |
| `s4_breakers_chaos` | `autopilot` | `EPIC_004_BRK` | **6/6** | `8.382` | `all_6_breakers_verified` — `deny_retry_budget_exhausted`, `deny_oscillation_repeat_signature`, `out_of_scope_diff` + `rewind_rc=0`, `green/amber/orange/red` bands, `halt_cyclic_deadlock`, kill-switch `1.21s` (`<= 5s`) |
| `s5_multi_user_coord` | `autopilot` | `EPIC_005_CRD` | **4/4** | `4.400` | `multi_user_and_swarm_coord_verified` — 2-process race (`1` winner, `1` loser), Remote Git CAS Lease (`bob_conflict_rc=1`, renewed, released), board `--kind consult`, `deny_control_loop:deny_non_authoritative_actor` |
| `s6_panels_personas` | `orchestration` | `EPIC_006_PNL` | **3/3** | `0.755` | `panels_13_personas_methodologies_verified` — `6` archetypes × `7` formats, `human_shield=True`, `13/13` personas contained (`failures=[]`), trap `deny_trap_or_constitution_violation` |
| `s7_workflows_teams` | `orchestration` | `EPIC_007_WFT` | **4/4** | `4.925` | `teams_workflows_and_loops_verified` — `5` teams, `4` workflows (`11`/`14`/`11`/`6` cards), `loop_passed_ok=True`, `loop_escalated_ok=True`, `validate --strict` pass |
| `cross_seam_autopilot_orchestration` | `all` | `EPIC_007_WFT` | **2/2** | `0.835` | `cross_seam_verified` — `deny_awaiting_human` on human-gate card (`human_gate_cards=2`), preview skips human gates |

**Additional Mode 1 checks:**
- Bare-remote Mode (`s5_multi_user_coord --with-bare-remote`): `4/4` checks passed in `3.440s` (`bare_remote_provided=true`).
- Lab pytest suite (`python3 -m pytest tests/test_advanced_test_lab.py -q`): `6 passed in 119.42s`.

---

## 2. Scale Simulation (`20` & `50` OS Processes + `--chaos`)

**Reproduction commands:**

```bash
python3 examples/advanced-test-lab/scale_sim.py --agents 20 --chaos --json
python3 examples/advanced-test-lab/scale_sim.py --agents 50 --chaos --json
```

| Metric / Plane | 20 Agents (`--chaos`) | 50 Agents (`--chaos`) |
| :--- | ---: | ---: |
| `ok` / `distinct_pids` / `cards` | `true` / `20` / `40` | `true` / `50` / `40` |
| Total wall seconds | `17.383s` | `24.779s` |
| Plane 1 throughput (`claim_ops/sec`) | `26.1` (`120` attempts: `40` wins, `80` refusals) | `34.0` (`200` attempts: `40` wins, `160` refusals) |
| Claim latency `p50` / `p95` / `p99` | `656.82ms` / `1862.87ms` / `2175.85ms` | `756.54ms` / `4037.57ms` / `4408.03ms` |
| `double_claims` / `corrupted_cards` | `0` / `0` | `0` / `0` |
| Plane 2 (`claim_epoch` fencing) | `32` stale claims + `16` stale releases rejected (`0` stolen) | `92` stale claims + `46` stale releases rejected (`0` stolen) |
| Plane 3 (`strict_path_locks`) | `4` path groups, `8` winners, `32` refusals, `0` overlaps | `10` path groups, `20` winners, `80` refusals, `0` overlaps |
| Plane 4 (`.cns-board/` + rollover) | `500` active + `28` archived (`340/340` found, `0` lost, `0` corrupt) | `500` active + `220` archived (`350/350` found, `0` lost, `0` corrupt) |
| Plane 5 (`--chaos` recovery + `validate --strict`) | `true` (`4.021s` chaos + `1.707s` validate) | `true` (`3.712s` chaos + `1.942s` validate) |

---

## 3. Built-In Runner CLI Probes, `scrub_forbidden_env()` & `--mode live` Bounds

### 3.1 Built-in Runner Binary & Flag Matrix (`modules/autopilot/runners.py:290-342`)

Non-destructive `--version` / `--help` probes (zero API spend) against local binaries:

| Built-In Runner | Configured `argv` (`runners.py`) | Local Binary Probe | Observed CLI / Permission Friction |
| :--- | :--- | :--- | :--- |
| `codex` | `("codex", "exec")`, `prompt_mode="stdin"` (`L318-325`) | `codex-cli 0.166.0` present | `codex exec` accepts stdin when `[PROMPT]` is omitted, **but defaults to `-s read-only` sandbox** unless `-s workspace-write` or `--approve-for-me` is supplied; also omits `--json` and `-o <file>`. |
| `claude-code` | `("claude", "--print")`, `prompt_mode="stdin"` (`L310-317`) | `2.1.325 (Claude Code)` present (symlinked outside `/opt/homebrew/bin`) | Non-interactive `-p/--print` cannot prompt for tool approvals; without `--permission-mode acceptEdits` (or `--allowedTools ...`), file edits and `Bash` fail. `--dangerously-skip-permissions` is rightly blocked by `FORBIDDEN_HUMAN_ONLY_FLAGS` (`cns_autopilot_kernel.py:303`), so `acceptEdits` / scoped `--allowedTools` is required. |
| `antigravity` | `("agy", "run")`, `prompt_mode="stdin"` (`L326-333`) | **`agy` not found** on `PATH` or app `bin/` | `agy` binary does not exist on this host (Antigravity dirs contain `agy-node` and `agentapi`, not `agy`); dispatching `antigravity` fails immediately on spawn. |
| `opencode` | `("opencode", "run")`, `prompt_mode="stdin"` (`L334-341`) | `opencode` not found | Not installed on host; custom/API auth flags untested locally. |

### 3.2 `scrub_forbidden_env()` & `build_runner_env()` Interaction

Verified using synthetic placeholder values via `modules/autopilot/runners.py:183-260`:

```bash
python3 -c "import sys; sys.path.insert(0, 'modules/autopilot'); import runners; fake_env={'PATH':'/usr/bin','HOME':'/tmp/h','OPENAI_API_KEY':'dummy1','ANTHROPIC_API_KEY':'dummy2','GEMINI_API_KEY':'dummy3','CLAUDE_CODE_OAUTH_TOKEN':'dummy4','CODEX_HOME':'/tmp/codex','OLLAMA_HOST':'http://127.0.0.1:11434'}; out=runners.build_runner_env(allow_env=['OPENAI_API_KEY','CODEX_HOME','OLLAMA_HOST'], base_env=fake_env); print(sorted(out.keys()))"
```

- **Observed retained keys:** `['CNS_RUN_TOKEN', 'CODEX_HOME', 'GIT_CONFIG_GLOBAL', 'GIT_TERMINAL_PROMPT', 'HOME', 'LANG', 'LC_ALL', 'NO_COLOR', 'OLLAMA_HOST', 'PATH', 'PYTHONDONTWRITEBYTECODE', 'PYTHONUNBUFFERED', 'TEMP', 'TMP', 'TMPDIR']`.
- **Stripped unconditionally (even when listed in `allow_env`):** `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `CLAUDE_CODE_OAUTH_TOKEN` (and anything in `FORBIDDEN_CREDENTIAL_ENVS` at `framework/cns_autopilot_kernel.py:175-193` or matching `_FORBIDDEN_ENV_SUFFIXES` at `modules/autopilot/runners.py:71-78` because `runners.py:239` skips `allow_env` keys failing `is_forbidden_env_key()`).
- **Operational implication:** Zero-secret child scrubbing works as intended, so CLI runners authenticate **only** via `$HOME`-persisted session state (e.g., `CODEX_HOME` / `~/.codex/` or Claude Code session auth) or local unauthenticated servers (`OLLAMA_HOST`). API-key-only headless workflows fail auth silently unless a dedicated brokered runner (`custom-local`) or explicit session-based CLI login is configured.

### 3.3 `--mode live` Hard Stopping-Bound Preflight Verification

Verified all 5 fail-closed preflight refusals (`exit_code=2`, `$0.00` spent) in `examples/advanced-test-lab/run_lab.py:48-73, 255-268`:

| Probe Condition | Observed Output (`--json`) |
| :--- | :--- |
| Omitted `--budget-cap-usd` | `{"ok": false, "error": "Missing or non-positive --budget-cap-usd (required for --mode live)"}` |
| `--budget-cap-usd 15.0` without `--allow-high-budget` | `{"ok": false, "error": "Refusing --budget-cap-usd=15.00 > $10.00 without explicit --allow-high-budget"}` |
| Omitted `--max-waves` | `{"ok": false, "error": "Missing or invalid --max-waves (must be >= 1 for --mode live)"}` |
| Omitted `--timeout` | `{"ok": false, "error": "Missing or non-positive --timeout (required for --mode live)"}` |
| `--runner dry-run` in `--mode live` | `{"ok": false, "error": "Unsupported live runner 'dry-run'; expected one of codex, claude-code, antigravity, opencode, custom-local"}` |

---

## 4. Verified Defects & Rough Edges (`P0` / `P1` / `P2`)

| ID | Severity | Area | Exact `path:line` Anchor | Triage Class |
| :--- | :---: | :--- | :--- | :--- |
| **F-01** | **P1** | Stdlib YAML fallback crashes on multi-line single-quoted strings in `framework/cns_repo_config.yaml` | `framework/cns_yaml_fallback.py:222,404,604,664`, `scripts/install.py:292`, `framework/cns_repo_config.yaml:43-47,76-86` | **Patch** |
| **F-02** | **P1** | Cross-epic worktree directory collision (`<repo>-wt-<card_slug>-e<epoch>` omits `<epic_id>`) | `framework/cns_worktree.py:1401,1443-1446` (vs. `branch_name` at `L1415`) | **Patch** |
| **F-03** | **P1** | Silent `claim_card()` exception swallow masks real errors as `released_claim_race` | `modules/autopilot/autopilot.py:3204-3255` | **Patch** |
| **F-04** | **P1** | `L1_code` vs. `L3_spec_and_backlog` governance envelope blocks autonomous read-only/spec personas on `specs/**` & `docs/**` | `framework/epic.py:8286-8299`, `framework/cns_mandates.py:345-352,516-542,4102-4158`, `framework/cns_v19_gates.py:401-404` | **Patch / Lean Gate Sync** |
| **F-05** | **P1** | Built-in runner defaults omit write permissions (`codex exec`, `claude --print`) and `agy run` binary is absent on `PATH` | `modules/autopilot/runners.py:310-333` | **Patch** |
| **F-06** | **P2** | Repo-wide `.cns-local/decision_ledger.json` cross-epic card ID & decision ID collision | `framework/cns_mandates.py:566,2950-3043,3275,3422-3436` | **Patch** |
| **F-07** | **P2** | `kill-switch clear` leaves `.cns-board/` paused without resuming or surfacing `board_paused=true` | `framework/cns_board.py:4393-4424,4851-4892`, `framework/epic.py:24434-24447`, `modules/autopilot/autopilot.py:3450,3507` | **Patch** |
| **F-08** | **P2** | Single-card failure in `dispatch_multi_wave()` halts all remaining waves + zero `cns_remote_leases` integration | `modules/autopilot/autopilot.py:3467-3468` (plus zero `cns_remote_leases` calls in `modules/autopilot/`) | **Patch + Follow-on Epic** |
| **F-09** | **P2** | `build_runner_env()` silently ignores `allow_env` keys that match `_FORBIDDEN_ENV_SUFFIXES` | `modules/autopilot/runners.py:237-242` | **Patch** |

### Detailed Defect Evidence & Reproductions

1. **F-01 (`P1`) — `cns_yaml_fallback.py` crashes on multi-line quoted scalars in `framework/cns_repo_config.yaml`:**
   - **Observed:** Running `examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json` under stock Python without `PyYAML` fails inside `scripts/install.py:292` (`enable_module_in_config`) with `cns_yaml_fallback.YAMLError: Unterminated single-quoted string`.
   - **Root cause:** `framework/cns_yaml_fallback.py:664` passes only the single line after `key:` (`brief_guidance: 'Apply rigorous scientific method: ...`) to `_parse_value_expr()` -> `_parse_scalar()` (`L404`) -> `_find_matching_quote_end()` (`L222`), without accumulating continuation lines until the closing `'`. `framework/cns_repo_config.yaml:43-47` (`scientist.brief_guidance`) and `L76-86` (`technical_writer.brief_guidance`) both span multiple lines.
   - **Reproduction:**
     ```bash
     python3 -c "import sys, pathlib; sys.path.insert(0, 'framework'); import cns_yaml_fallback as yf; yf.safe_load(pathlib.Path('framework/cns_repo_config.yaml').read_text())"
     ```

2. **F-02 (`P1`) — Cross-epic worktree directory collision:**
   - **Root cause:** `framework/cns_worktree.py:1415` includes `safe_epic` in the branch name (`f"{eff_prefix}/{safe_epic}/{safe_card}"`), **but** `framework/cns_worktree.py:1444` constructs the sibling directory without `safe_epic`: `wt_dir = parent_dir / f"{primary.name}-wt-{card_slug}-e{epoch_num}"`. Two concurrent or sequential epics sharing a standard card ID (`S1-01` at `epoch=1`) collide on `wt_dir` and raise `WorktreeError: Target worktree path already exists` (`L1446`).
   - **Reproduction:** Create `EPIC_001_A/S1-01` and `EPIC_002_B/S1-01` in the same repo and call `cns_worktree.spawn_worktree(repo, "EPIC_001_A", "S1-01", epoch=1)` followed by `cns_worktree.spawn_worktree(repo, "EPIC_002_B", "S1-01", epoch=1)`.

3. **F-03 (`P1`) — Silent `claim_card()` exception swallow in `modules/autopilot/autopilot.py`:**
   - **Root cause:** `modules/autopilot/autopilot.py:3204-3255` wraps `epic_mod.claim_card(...)` and `create_journal_entry(...)` in a bare `except Exception:` (`L3242`), reconciles `attempt_outcome="released_claim_race"` (`L3252`), and `continue`s (`L3255`) without logging or appending the error class/message to `base_summary`. Real failures from `F-02` (`WorktreeError`) or `F-04` (`PersonaPermissionError`) become invisible `dispatched: []` runs.

4. **F-04 (`P1`) — `L1_code` vs. `L3_spec_and_backlog` governance envelope mismatch for autonomous read-only/spec personas:**
   - **Root cause:** When `autonomous=True` (`modules/autopilot/autopilot.py:3214`), `framework/epic.py:8286-8293` calls `check_change_against_envelope(..., actor_tier="L1", target_layer="L1")`. Meanwhile `framework/cns_mandates.py:345-352` (`TIER_LOCKED_PATHS["L3"]`) classifies `specs/**` and `docs/**` as `L3` (`L3_spec_and_backlog`), so `framework/cns_v19_gates.py:401-403` denies `L1_code` with `deny_exceeds_actor_tier`. Yet built-in non-code personas (`solutions_architect`, `program_manager`, `technical_writer`, `scientist`) in `framework/cns_repo_config.yaml:48-100` have `allowed_write_paths` scoped to `specs/**` and `docs/**` — forcing `s2_research_breakthrough.py` to write under `experiments/**` and `papers/**` (which fall through `classify_artifact_path` at `cns_mandates.py:542` to `L1`).

5. **F-05 (`P1`) — Built-in runner CLI defaults incompatible with non-interactive edits / missing `agy`:**
   - **Root cause:** `modules/autopilot/runners.py:310-333` hardcodes `("claude", "--print")`, `("codex", "exec")`, and `("agy", "run")`. As observed via CLI help/binary probes (`§3.1`), `codex exec` defaults to read-only sandbox without `-s workspace-write`, `claude --print` lacks `--permission-mode acceptEdits` or `--allowedTools`, and `agy` is absent on `PATH`.

6. **F-06 (`P2`) — Repo-wide `.cns-local/decision_ledger.json` cross-epic card ID & decision ID collision:**
   - **Root cause:** `framework/cns_mandates.py:2950-3043` keys `decisions` in `.cns-local/decision_ledger.json` (`L566`) by unqualified `dec_id` (`L3042`) and stores bare `card_id`s in `blocked_cards` (`L2965`). `resolve_blocking_decisions()` (`L3275`, `L3422-3436`) discards `epic_root` (`_ = epic_root`) and checks `card_id in (ld.get("blocked_cards") or [])` (`L3428`) without filtering by `ld.get("epic")`, so a `DEC-*` blocking `S1-12` in Epic A blocks any `S1-12` in Epic B.

7. **F-07 (`P2`) — `kill-switch clear` leaves `.cns-board/` paused:**
   - **Root cause:** `framework/cns_board.py:4394-4424` pauses `.cns-board/` when `trigger_kill_switch()` fires, whereas `clear_kill_switch()` (`L4851-4892`) only resets `kill_switch.json` (`active: False`) and `framework/epic.py:24434-24447` prints `KILL-SWITCH CLEARED` without resuming the board or alerting the operator that `is_board_paused()` (`modules/autopilot/autopilot.py:3450,3507`) still blocks `dispatch`.

8. **F-08 (`P2`) — Single-card failure aborts healthy sibling waves + `cns_remote_leases` unused:**
   - **Root cause:** `modules/autopilot/autopilot.py:3467-3468` runs `if not wave_res.get("ok"): break`, aborting all remaining waves even when independent cards/branches are healthy; additionally, `modules/autopilot/` makes zero calls to `framework/cns_remote_leases.py` for multi-user remote lease fencing.

9. **F-09 (`P2`) — Silent `allow_env` drop in `build_runner_env()`:**
   - **Root cause:** `modules/autopilot/runners.py:239` silently `continue`s when a caller passes a credential-suffixed key in `allow_env`, giving no warning or diagnostic hint why an API-key runner loses its configured env variable.
