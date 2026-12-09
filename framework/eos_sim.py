#!/usr/bin/env python3
"""Wheel-packaged $0 real-process Digital-Twin Sim-Lab for EOS (v1.7.0).

Pure Python 3.9+/3.10+ stdlib + PyYAML + sibling EOS ``framework/`` modules
(zero network imports, zero ``shell=True``, zero third-party LLM SDKs, zero
``framework/ -> modules/`` imports, zero nested locks). Works seamlessly both
from a source checkout (``framework/``) and from a ``pip``/``uvx`` wheel install
(``eos_pkg/_framework/``).

Executes 6 real-process end-to-end scenarios inside an isolated temporary Git
repository in ``< 15 s`` with ``$0.00`` AI token cost:
1. ``claim_contention`` — two concurrent OS subprocesses race to claim the same
   card under POSIX ``flock`` + ``claim_epoch`` enforcement.
2. ``rewind_negative_memory`` — simulated retry-loop stall in a real worktree
   -> ``eos rewind`` ``0o600`` archive-before-reset, clean restore, and
   ``## Prior Attempt Summary (Do Not Repeat)`` Negative Memory injection.
3. ``board_pause_and_budget`` — ``.eos-board/`` ``board pause`` claim blocking
   + ``eos_device.evaluate_card_budget()`` warning/exceeded thresholds.
4. ``pr_proof_scope_creep`` — ``eos_proof.run_pr_proof_check()`` catches
   out-of-scope ``owns_paths`` / ``protected_paths`` drift on a real Git diff
   and passes once scoped & verified.
5. ``recall_triggers_and_bakeoff`` — ``eos_recall`` dual-table FTS5
   anchor+bridge query (zero private leak), ``eos_triggers`` read-only
   ``wake_on:`` firing (``date`` + ``sentinel_ready``), and ``eos_bakeoff``
   2-stack comparison + privacy-scrubbed ``1200x630`` SVG scorecard.
6. ``autopilot_safety_cycle`` — ``eos_autopilot_kernel`` capability/protected-path
   clamping & Green->Amber->Orange->Red budget pacing, ``eos_reflex`` ``$0``
   ``addressed|failed|approval`` triage + hop-limit storm termination,
   ``eos_skills`` Layer-1 immutability rejection + SHA-256 admission, and
   real ``start_new_session=True`` child PGID ``<= 5s`` kill-switch termination.
"""

from __future__ import annotations

import argparse
from datetime import date
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import time
from typing import Any

_THIS_DIR = str(Path(__file__).resolve().parent)
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

try:
    import epic as epic_mod
    import eos_autopilot_kernel
    import eos_bakeoff
    import eos_board
    import eos_config
    import eos_device
    import eos_proof
    import eos_recall
    import eos_reflex
    import eos_rewind
    import eos_sentinel
    import eos_skills
    import eos_triggers
    import eos_worktree
except ImportError:  # pragma: no cover - package-relative fallback
    from . import (
        epic as epic_mod,
        eos_autopilot_kernel,
        eos_bakeoff,
        eos_board,
        eos_config,
        eos_device,
        eos_proof,
        eos_recall,
        eos_reflex,
        eos_rewind,
        eos_sentinel,
        eos_skills,
        eos_triggers,
        eos_worktree,
    )


class SimLabError(ValueError):
    """Raised when Sim-Lab configuration or template emission fails validation."""


_TEMPLATE_RUN_SIM_PY = '''#!/usr/bin/env python3
"""Portable $0 Real-Process EOS Sim-Lab runner for consuming repository CI."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def _find_eos_sim_module():
    here = Path(__file__).resolve()
    candidates = [
        Path.cwd() / "eos" / "eos_sim.py",
        Path.cwd() / "framework" / "eos_sim.py",
    ]
    if len(here.parents) > 2:
        candidates = [
            here.parents[2] / "eos" / "eos_sim.py",
            here.parents[2] / "framework" / "eos_sim.py",
            *candidates,
        ]
    for cand in candidates:
        if cand.is_file() and not cand.is_symlink():
            fw_dir = str(cand.parent)
            if fw_dir not in sys.path:
                sys.path.insert(0, fw_dir)
            import eos_sim  # type: ignore[import-not-found]
            return eos_sim
    try:
        import eos_pkg  # type: ignore[import-not-found]

        fw_dir = str(eos_pkg.resolve_framework_dir())
        if fw_dir not in sys.path:
            sys.path.insert(0, fw_dir)
        import eos_sim  # type: ignore[import-not-found]
        return eos_sim
    except ImportError:
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the portable $0 EOS real-process Digital-Twin Sim-Lab."
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON summary.")
    parser.add_argument(
        "--keep-temp",
        action="store_true",
        help="Preserve the temporary simulation repository for inspection.",
    )
    args = parser.parse_args(argv)

    eos_sim = _find_eos_sim_module()
    if eos_sim is not None:
        cli_args: list[str] = []
        if args.json:
            cli_args.append("--json")
        if args.keep_temp:
            cli_args.append("--keep-temp")
        return int(eos_sim.main(cli_args))

    eos_bin = shutil.which("eos")
    if eos_bin:
        cmd = [eos_bin, "sim-lab"]
        if args.json:
            cmd.append("--json")
        if args.keep_temp:
            cmd.append("--keep-temp")
        proc = subprocess.run(cmd, check=False)
        return int(proc.returncode)

    print(
        "ERROR: Unable to locate eos_sim (eos/eos_sim.py, framework/eos_sim.py, or eos_pkg).",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
'''

_TEMPLATE_README_MD = """# EOS `$0` Real-Process Sim-Lab

A zero-token (`$0.00`), sub-15-second Digital-Twin Software Factory simulation
for verifying EOS coordination, recovery, budget guards, PR proof gates,
hybrid recall, `wake_on:` triggers, and role-stack bake-offs using real Git
repositories, real `eos_worktree` worktrees, real OS subprocesses, and real
POSIX `flock` locks.

## Quick Run

```sh
python3 run_sim.py
```

Machine-readable JSON output (ideal for CI):

```sh
python3 run_sim.py --json
```

If you installed EOS via `pip` or `uvx`, you can also run directly:

```sh
eos sim-lab --json
```

## Covered Scenarios

1. **`claim_contention`** — Two concurrent OS processes race to claim one card (`flock` + `claim_epoch` enforcement).
2. **`rewind_negative_memory`** — Retry-loop stall in a linked worktree -> `eos rewind` `0o600` archive-before-reset & Negative Memory injection.
3. **`board_pause_and_budget`** — `.eos-board/` emergency pause claim blocking + `eos_device.evaluate_card_budget()` warning/halt bands.
4. **`pr_proof_scope_creep`** — `eos_proof.run_pr_proof_check()` catches out-of-scope / protected-path edits and passes once scoped & verified.
5. **`recall_triggers_and_bakeoff`** — `eos_recall` FTS5 anchor+bridge zero-leak query, `eos_triggers` read-only `wake_on:` firing, and `eos_bakeoff` `1200x630` SVG scorecard generation.
6. **`autopilot_safety_cycle`** — Capability/protected-path clamping, `green->amber->orange->red` budget pacing, `$0` reflex triage + hop-limit storm halt, Layer-1 skill rejection + SHA-256 admission, and real-process `<= 5s` kill-switch termination.
"""


def _reset_runtime_caches() -> None:
    eos_config._CONFIG = None
    eos_board.clear_caches()


def _git(
    cwd: Path,
    *args: str,
    check: bool = True,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    run_env = dict(os.environ if env is None else env)
    run_env["GIT_TERMINAL_PROMPT"] = "0"
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=check,
        env=run_env,
        timeout=30,
    )


def _setup_sim_repo(tmp_root: Path, sim_home: Path) -> tuple[Path, Path, str]:
    """Create a clean isolated Git repo + EOS epic without relying on repo-only scripts."""
    repo_dir = tmp_root / "sim_repo"
    repo_dir.mkdir(parents=True, exist_ok=True)
    git_env = dict(os.environ)
    git_env["HOME"] = str(sim_home)

    _git(repo_dir, "init", "-b", "main", env=git_env)
    _git(repo_dir, "config", "user.name", "Sim Operator", env=git_env)
    _git(repo_dir, "config", "user.email", "sim@example.com", env=git_env)
    _git(repo_dir, "config", "commit.gpgsign", "false", env=git_env)

    eos_dir = repo_dir / "eos"
    eos_dir.mkdir(parents=True, exist_ok=True)
    cfg_text = "\n".join(
        [
            "repo_id: eos-sim-lab",
            "approval_authority: Sim Owner",
            "epic_id:",
            "  pattern: ^EPIC_(?P<num>\\d+)_(?P<suffix>[A-Z0-9]{3})$",
            "  allow_lowercase_folder: false",
            "  logical_id_map: {}",
            "push_policy: no_push",
            "strict_path_locks: true",
            "worktree:",
            "  enabled: true",
            "  branch_prefix: eos",
            "  auto_cleanup: false",
            "pr_proof:",
            "  strict_scope: true",
            "  require_cross_model: false",
            "  require_head_match: true",
            "security:",
            "  protected_paths:",
            '    - "eos/**"',
            '    - "security/**"',
            "streams:",
            "  - id: epics",
            "    title: Sim Epics",
            "    kind: epics_dir",
            "    path: specs",
            "    category: epics",
            "",
        ]
    )
    (eos_dir / "eos_repo_config.yaml").write_text(cfg_text, encoding="utf-8")
    local_streams_text = "\n".join(
        [
            "streams:",
            "  - id: private_sim",
            "    title: Private Sim Epics",
            "    kind: epics_dir",
            "    path: .eos-local/streams/private_sim",
            "    category: private",
            "    private: true",
            "",
        ]
    )
    (eos_dir / "eos_local_streams.yaml").write_text(local_streams_text, encoding="utf-8")
    (repo_dir / ".gitignore").write_text(
        ".eos-board/\n.eos-local/\n.eos-site/\n.eos-chat/\n**/.eos.lock\neos/eos_local_streams.yaml\n",
        encoding="utf-8",
    )

    (repo_dir / "app").mkdir(parents=True, exist_ok=True)
    (repo_dir / "app" / "__init__.py").write_text("", encoding="utf-8")
    (repo_dir / "app" / "feature_a.py").write_text("VALUE_A = 1\n", encoding="utf-8")
    (repo_dir / "app" / "feature_b.py").write_text("VALUE_B = 1\n", encoding="utf-8")
    (repo_dir / "app" / "feature_c.py").write_text("VALUE_C = 1\n", encoding="utf-8")
    (repo_dir / "app" / "feature_d.py").write_text("VALUE_D = 1\n", encoding="utf-8")
    (repo_dir / "app" / "feature_e.py").write_text("VALUE_E = 1\n", encoding="utf-8")
    (repo_dir / "security").mkdir(parents=True, exist_ok=True)
    (repo_dir / "security" / "policy.txt").write_text("policy=strict\n", encoding="utf-8")

    ep_dir = repo_dir / "specs" / "EPIC_001_SIM"
    epic_mod.init_epic(ep_dir, "EPIC_001_SIM", "Sim-Lab Validation Epic", light=False, scope="Digital-twin simulation.")
    ep = epic_mod.load_epic(ep_dir)

    epic_mod.new_card(
        ep,
        "S1-01",
        "Concurrent claim contention card simlab_bridge_target",
        "S1",
        scope="Verify concurrent OS claim contention and clean release. simlab_bridge_target.",
        status="todo",
        owns_paths=["app/feature_a.py"],
    )
    epic_mod.new_card(
        ep,
        "S1-02",
        "Worktree rewind and negative memory card",
        "S1",
        scope="Verify archive-before-reset rewind and Negative Memory injection.",
        status="todo",
        owns_paths=["app/feature_b.py"],
    )
    epic_mod.new_card(
        ep,
        "S1-03",
        "Board pause and card budget guard card",
        "S1",
        scope="Verify board pause enforcement and budget warning/exceeded transitions.",
        status="todo",
        owns_paths=["app/feature_c.py"],
        extra_meta={
            "budget": {
                "max_tokens": 1000,
                "max_cost_usd": 1.0,
                "max_wall_minutes": 10.0,
                "on_exceed": "pause_and_escalate",
            }
        },
    )
    epic_mod.new_card(
        ep,
        "S1-04",
        "PR proof scope-creep gate card",
        "S1",
        scope="Verify protected/unowned scope-creep detection and verified pass.",
        status="todo",
        owns_paths=["app/feature_d.py"],
    )
    epic_mod.new_card(
        ep,
        "S1-05",
        "Hybrid recall anchor simlab_public_anchor and bakeoff card",
        "S1",
        scope="Anchor card referencing simlab_public_anchor for recall and bake-off.",
        status="todo",
        depends_on=["S1-01"],
        owns_paths=["app/feature_e.py"],
    )
    epic_mod.new_card(
        ep,
        "S1-08",
        "Conditional wake_on trigger card",
        "S1",
        scope="Deferred card woken read-only by date + sentinel_ready.",
        status="deferred",
        owns_paths=["app/wake_target.py"],
    )

    priv_ep_dir = repo_dir / ".eos-local" / "streams" / "private_sim" / "EPIC_002_PRV"
    epic_mod.init_epic(priv_ep_dir, "EPIC_002_PRV", "Private Sim Epic", light=False, scope="Private recall isolation test.")
    priv_ep = epic_mod.load_epic(priv_ep_dir)
    epic_mod.new_card(
        priv_ep,
        "S1-06",
        "Private canary card",
        "S1",
        scope="Confidential payload secret_private_canary_xyz must never leak in public recall.",
        status="todo",
        visibility="private",
        owns_paths=["app/private_only.py"],
    )
    epic_mod.run_checkpoint(priv_ep)
    s8_path = ep.work / "S1-08.md"
    s8_txt = s8_path.read_text(encoding="utf-8")
    s8_txt = s8_txt.replace(
        "status: deferred\n",
        'status: deferred\nwake_on:\n  mode: all\n  date: "2020-01-01"\n  sentinel_ready: "simlab-ready"\n',
        1,
    )
    s8_path.write_text(s8_txt, encoding="utf-8")

    epic_mod.run_checkpoint(ep)
    _git(repo_dir, "add", ".", env=git_env)
    _git(repo_dir, "commit", "-m", "chore: seed sim-lab digital twin repo", env=git_env)
    base_sha = _git(repo_dir, "rev-parse", "HEAD", env=git_env).stdout.strip()
    return repo_dir, ep_dir, base_sha


def _scenario_claim_contention(
    tmp_root: Path,
    repo_dir: Path,
    ep_dir: Path,
    *,
    py_exe: str,
    sim_home: Path,
) -> tuple[bool, str]:
    """Scenario 1: 2 concurrent OS subprocesses race to claim S1-01."""
    barrier = tmp_root / "claim_barrier.go"
    agents = ("sim-alpha", "sim-beta")
    procs: list[tuple[str, subprocess.Popen[str], Path, Path]] = []
    sim_script = str(Path(__file__).resolve())

    inherited_paths = [p for p in sys.path if p]
    for agent in agents:
        ready_p = tmp_root / f"ready_{agent}.flag"
        out_p = tmp_root / f"out_{agent}.json"
        agent_home = sim_home / agent
        agent_home.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ)
        env["HOME"] = str(agent_home)
        env["PYTHONPATH"] = os.pathsep.join([_THIS_DIR, *inherited_paths])
        env["EOS_AGENT"] = agent
        proc = subprocess.Popen(
            [
                py_exe,
                sim_script,
                "--_worker-claim",
                "--repo",
                str(repo_dir),
                "--epic",
                str(ep_dir),
                "--card",
                "S1-01",
                "--agent",
                agent,
                "--expected-epoch",
                "0",
                "--barrier",
                str(barrier),
                "--ready",
                str(ready_p),
                "--out",
                str(out_p),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
        )
        procs.append((agent, proc, ready_p, out_p))

    ready_deadline = time.monotonic() + 8.0
    while time.monotonic() < ready_deadline:
        if all(rp.is_file() for _, _, rp, _ in procs):
            break
        if any(p.poll() is not None and not rp.is_file() for _, p, rp, _ in procs):
            break
        time.sleep(0.01)

    barrier.write_text("go\n", encoding="utf-8")

    results: list[dict[str, Any]] = []
    for agent, proc, _, out_p in procs:
        stdout_txt, stderr_txt = proc.communicate(timeout=15)
        if out_p.is_file():
            data = json.loads(out_p.read_text(encoding="utf-8"))
        else:
            data = {
                "agent": agent,
                "ok": False,
                "error_type": "MissingOutput",
                "error": f"rc={proc.returncode} stdout={stdout_txt!r} stderr={stderr_txt!r}",
            }
        data["returncode"] = proc.returncode
        results.append(data)

    winners = [r for r in results if r.get("ok") is True]
    losers = [r for r in results if r.get("ok") is False]
    if len(winners) != 1 or len(losers) != 1:
        return False, f"expected 1 winner + 1 loser, got {results!r}"

    winner_agent = str(winners[0]["agent"])
    ep = epic_mod.load_epic(ep_dir)
    card = epic_mod.parse_card(ep.work / "S1-01.md")
    epoch_after_claim = epic_mod.card_claim_epoch(card)
    if epoch_after_claim != 1 or epic_mod.claimed_by(card) != winner_agent:
        return False, f"unexpected card state after claim: holder={epic_mod.claimed_by(card)!r} epoch={epoch_after_claim}"

    # Verify stale claim_epoch rejection
    stale_blocked = False
    try:
        epic_mod.release_card(
            ep,
            "S1-01",
            status="done",
            agent=winner_agent,
            expected_claim_epoch=999,
            skip_skeptic=True,
            skip_cross_model=True,
            session_id=f"sim-{winner_agent}",
        )
    except epic_mod.StaleClaimEpochError:
        stale_blocked = True
    if not stale_blocked:
        return False, "expected StaleClaimEpochError on mismatched expected_claim_epoch=999"

    epic_mod.release_card(
        ep,
        "S1-01",
        status="done",
        agent=winner_agent,
        expected_claim_epoch=1,
        skip_skeptic=True,
        skip_cross_model=True,
        session_id=f"sim-{winner_agent}",
        note="Clean release after flock contention win",
    )
    done_card = epic_mod.parse_card(ep.work / "S1-01.md")
    if done_card.status != "done" or epic_mod.claimed_by(done_card) is not None:
        return False, f"clean release failed: status={done_card.status!r} holder={epic_mod.claimed_by(done_card)!r}"

    return True, f"winner={winner_agent}, loser={losers[0]['agent']} ({losers[0].get('error_type')}), claim_epoch=1 verified & released"


def _scenario_rewind_negative_memory(
    repo_dir: Path,
    ep_dir: Path,
    *,
    py_exe: str,
) -> tuple[bool, str]:
    """Scenario 2: dirty worktree retry-loop -> eos rewind archive-before-reset & Negative Memory."""
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.claim_card(
        ep,
        "S1-02",
        agent="sim-rewinder",
        worktree="auto",
        session_id="sim-rewind-sess",
        note="Claim S1-02 with sibling worktree",
    )
    card = epic_mod.parse_card(ep.work / "S1-02.md")
    wt_raw = card.opt("worktree")
    if not wt_raw:
        return False, "claim_card --worktree auto did not attach a worktree path"
    wt_path = Path(wt_raw)
    if not wt_path.is_dir():
        return False, f"spawned worktree directory missing: {wt_path}"

    # Simulate dirty tracked edit, post-claim untracked file, and failing verify log
    (wt_path / "app" / "feature_b.py").write_text("VALUE_B = 'broken_retry'\n", encoding="utf-8")
    untracked_file = wt_path / "scratch_debug_retry.txt"
    untracked_file.write_text("debug trace\n", encoding="utf-8")

    verify_res = epic_mod.run_card_verification(
        ep,
        "S1-02",
        [py_exe, "-c", "import sys; print('AssertionError: retry loop stall'); sys.exit(1)"],
        agent="sim-rewinder",
    )
    if verify_res.get("exit_code") == 0:
        return False, "expected simulated failing verification command to exit non-zero"

    rw_res = epic_mod.rewind_card(
        ep,
        "S1-02",
        reason="Simulated retry loop on AssertionError",
        failure_category="retry_loop",
        actor="sim-rewinder",
        keep_worktree=False,
    )
    if not (rw_res.get("ok") and rw_res.get("archived") and rw_res.get("reset")):
        return False, f"rewind_card did not archive & reset cleanly: {rw_res!r}"

    attempt_json = repo_dir / ".eos-local" / "attempts" / "EPIC_001_SIM" / "S1-02" / "epoch_1.json"
    attempt_patch = repo_dir / ".eos-local" / "attempts" / "EPIC_001_SIM" / "S1-02" / "epoch_1.patch"
    if not attempt_json.is_file() or not attempt_patch.is_file():
        return False, "missing .eos-local/attempts archive files after rewind"

    json_mode = stat.S_IMODE(attempt_json.stat().st_mode)
    patch_mode = stat.S_IMODE(attempt_patch.stat().st_mode)
    if json_mode != 0o600 or patch_mode != 0o600:
        return False, f"expected 0o600 archive permissions, got json={oct(json_mode)} patch={oct(patch_mode)}"

    dirty_after = _git(wt_path, "status", "--porcelain").stdout.strip()
    if dirty_after or untracked_file.exists():
        return False, f"worktree not cleanly restored after rewind: status={dirty_after!r}"

    rewound_card_text = (ep.work / "S1-02.md").read_text(encoding="utf-8")
    rewound_card = epic_mod.parse_card(ep.work / "S1-02.md")
    if (
        rewound_card.status != "todo"
        or epic_mod.card_claim_epoch(rewound_card) != 2
        or eos_rewind.NEGATIVE_MEMORY_HEADING not in rewound_card_text
    ):
        return False, f"card missing Negative Memory or epoch bump: status={rewound_card.status} epoch={epic_mod.card_claim_epoch(rewound_card)}"

    return True, "0o600 archive created, dirty worktree cleanly reset, Negative Memory injected, claim_epoch 1->2"


def _scenario_board_pause_and_budget(
    repo_dir: Path,
    ep_dir: Path,
) -> tuple[bool, str]:
    """Scenario 3: .eos-board/ board pause enforcement + eos_device budget warning/halt bands."""
    ep = epic_mod.load_epic(ep_dir)
    pause_res = eos_board.pause_board(repo_dir, message="Sim emergency pause", by="owner")
    if not bool((pause_res.get("control") or {}).get("paused")):
        return False, "pause_board did not set paused=True"

    paused_blocked = False
    try:
        epic_mod.claim_card(
            ep,
            "S1-03",
            agent="sim-budget-agent",
            session_id="sim-budget-sess",
            note="Should be blocked by board pause",
        )
    except epic_mod.EosError as exc:
        if "paused" in str(exc).lower():
            paused_blocked = True
    if not paused_blocked:
        return False, "claim_card succeeded or raised wrong error while board was paused"

    eos_board.resume_board(repo_dir, message="Resume sim", by="owner")
    epic_mod.claim_card(
        ep,
        "S1-03",
        agent="sim-budget-agent",
        session_id="sim-budget-sess",
        note="Claim S1-03 after resume",
    )

    card = epic_mod.parse_card(ep.work / "S1-03.md")
    card_budget = card.meta.get("budget")
    clean_profile = {"max_tier": "unrestricted"}

    ev_ok = eos_device.evaluate_card_budget(
        repo_dir,
        "EPIC_001_SIM/S1-03",
        card_budget=card_budget,
        profile=clean_profile,
        card_id="S1-03",
        yaml_tokens=200,
        yaml_cost_usd=0.20,
    )
    if ev_ok.get("status") != "ok" or ev_ok.get("should_block") is not False:
        return False, f"expected ok budget band, got {ev_ok!r}"

    eos_device.record_usage_event(
        repo_dir,
        actor="sim-budget-agent",
        card_uid="EPIC_001_SIM/S1-03",
        tokens=850,
        input_tokens=550,
        output_tokens=300,
        cost_usd=0.85,
        tool="sim",
    )
    ev_warn = eos_device.evaluate_card_budget(
        repo_dir,
        "EPIC_001_SIM/S1-03",
        card_budget=card_budget,
        profile=clean_profile,
        card_id="S1-03",
    )
    if ev_warn.get("status") != "warning" or ev_warn.get("should_block") is not False:
        return False, f"expected warning budget band at 85%, got {ev_warn!r}"

    eos_device.record_usage_event(
        repo_dir,
        actor="sim-budget-agent",
        card_uid="EPIC_001_SIM/S1-03",
        tokens=300,
        input_tokens=200,
        output_tokens=100,
        cost_usd=0.30,
        tool="sim",
    )
    ev_halt = eos_device.evaluate_card_budget(
        repo_dir,
        "EPIC_001_SIM/S1-03",
        card_budget=card_budget,
        profile=clean_profile,
        card_id="S1-03",
    )
    if ev_halt.get("status") != "exceeded" or not (ev_halt.get("should_block") and ev_halt.get("should_escalate")):
        return False, f"expected exceeded/halt budget band, got {ev_halt!r}"

    epic_mod.release_card(
        ep,
        "S1-03",
        status="done",
        agent="sim-budget-agent",
        skip_skeptic=True,
        skip_cross_model=True,
        session_id="sim-budget-sess",
        note="Completed board pause + budget bands check",
    )
    return True, "board pause blocked claim, resume unblocked, budget crossed ok -> warning -> exceeded/escalate"


def _scenario_pr_proof_scope_creep(
    repo_dir: Path,
    ep_dir: Path,
    *,
    py_exe: str,
) -> tuple[bool, str]:
    """Scenario 4: eos_proof catches protected/unowned scope creep and passes when scoped & verified."""
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.claim_card(
        ep,
        "S1-04",
        agent="sim-proof-agent",
        session_id="sim-proof-sess",
        note="Claim S1-04 for PR proof gate check",
    )

    # First test a branch touching protected path security/policy.txt + unowned file
    _git(repo_dir, "checkout", "-b", "feat/s1-04-creep", "main")
    (repo_dir / "app" / "feature_d.py").write_text("VALUE_D = 2\n", encoding="utf-8")
    (repo_dir / "security" / "policy.txt").write_text("policy=bypassed\n", encoding="utf-8")
    (repo_dir / "app" / "unowned_extra.py").write_text("EXTRA = True\n", encoding="utf-8")
    _git(repo_dir, "add", "app/feature_d.py", "security/policy.txt", "app/unowned_extra.py")
    _git(repo_dir, "commit", "-m", "feat(S1-04): simulate scope creep")

    fail_res = eos_proof.run_pr_proof_check(
        repo_dir,
        epic_path=ep_dir,
        card_ids=["S1-04"],
        base="main",
        head="feat/s1-04-creep",
        strict=True,
        strict_scope=True,
    )
    if fail_res.get("verdict") != "fail_protected_scope_creep" or fail_res.get("passed") is not False:
        _git(repo_dir, "checkout", "main", check=False)
        return False, f"expected fail_protected_scope_creep, got {fail_res.get('verdict')!r}"

    # Switch to clean scoped branch touching ONLY app/feature_d.py
    _git(repo_dir, "checkout", "main")
    _git(repo_dir, "checkout", "-b", "feat/s1-04-clean", "main")
    (repo_dir / "app" / "feature_d.py").write_text("VALUE_D = 2\n", encoding="utf-8")
    _git(repo_dir, "add", "app/feature_d.py")
    _git(repo_dir, "commit", "-m", "feat(S1-04): scoped feature_d update")

    # Verify & mark done on working tree without mutating PR commit diff
    verify_res = epic_mod.run_card_verification(
        ep,
        "S1-04",
        [py_exe, "-c", "print('S1-04 scoped verify ok')"],
        agent="sim-proof-agent",
    )
    if verify_res.get("exit_code") != 0:
        _git(repo_dir, "checkout", "main", check=False)
        return False, f"expected S1-04 verification to pass, got {verify_res!r}"

    epic_mod.release_card(
        ep,
        "S1-04",
        status="done",
        agent="sim-proof-agent",
        skip_skeptic=True,
        skip_cross_model=True,
        session_id="sim-proof-sess",
        note="Scoped PR verified cleanly",
    )

    pass_res = eos_proof.run_pr_proof_check(
        repo_dir,
        epic_path=ep_dir,
        card_ids=["S1-04"],
        base="main",
        head="feat/s1-04-clean",
        strict=True,
        strict_scope=True,
    )
    _git(repo_dir, "checkout", "main")

    if pass_res.get("verdict") != "pass_verified" or pass_res.get("passed") is not True:
        return False, f"expected pass_verified on clean scoped PR, got {pass_res.get('verdict')!r} (remediation={pass_res.get('remediation')!r})"

    return True, "caught fail_protected_scope_creep on creep diff; passed pass_verified on scoped & verified diff"


def _scenario_recall_triggers_and_bakeoff(
    repo_dir: Path,
    ep_dir: Path,
    *,
    base_sha: str,
) -> tuple[bool, str]:
    """Scenario 5: eos_recall dual-table FTS5 + eos_triggers wake_on + eos_bakeoff SVG scorecard."""
    # 5a. Hybrid recall (public anchor + bridge, zero private leak)
    idx_res = eos_recall.build_or_refresh_recall_index(repo_dir, force=True)
    if int(idx_res.get("total_docs") or 0) < 5 or int(idx_res.get("private_docs") or 0) < 1:
        return False, f"recall index indexed unexpectedly few docs: {idx_res!r}"

    pub_q = eos_recall.query_recall(repo_dir, "simlab_public_anchor", exclude_private=True)
    anchor_ids = {str(a.get("doc_id") or "") for a in (pub_q.get("anchors") or [])}
    bridges = list(pub_q.get("bridges") or [])
    if "card:EPIC_001_SIM/S1-05" not in anchor_ids:
        return False, f"recall missing public anchor S1-05: {sorted(anchor_ids)!r}"
    if not bridges:
        return False, "recall missing expected bridge edge from S1-05 -> S1-01"
    if "secret_private_canary_xyz" in json.dumps(pub_q):
        return False, "private canary leaked into public recall response"

    priv_q = eos_recall.query_recall(repo_dir, "secret_private_canary_xyz", exclude_private=True)
    if priv_q.get("anchors") or priv_q.get("bridges"):
        return False, f"private query returned hits under exclude_private=True: {priv_q!r}"

    # 5b. wake_on: date + sentinel_ready with read-only sovereignty
    eos_sentinel.set_sentinel(
        repo_dir,
        "simlab-ready",
        status="READY",
        head_sha=base_sha,
        ci_verified_green=True,
        notes="Sim-Lab sentinel ready",
    )
    trig_res = eos_triggers.scan_repo_wake_triggers(
        repo_dir,
        today=date(2026, 12, 9),
    )
    woken = list(trig_res.get("woken_candidates") or [])
    woken_ids = {str(item.get("card_id") or "") for item in woken}
    if "S1-08" not in woken_ids:
        return False, f"expected S1-08 in woken_candidates, got {trig_res!r}"
    s8_after = epic_mod.parse_card(ep_dir / "_eos" / "work" / "S1-08.md")
    if s8_after.status != "deferred":
        return False, f"wake_on violated read-only sovereignty: status became {s8_after.status!r}"

    # 5c. eos_bakeoff 2-stack comparison + 1200x630 privacy-scrubbed SVG scorecard
    wt_a_info = eos_worktree.spawn_worktree(
        repo_dir,
        "EPIC_001_SIM",
        "S1-05",
        epoch=10,
        base_ref=base_sha,
        branch_prefix="bakeoff-a",
        card_uid="EPIC_001_SIM/S1-05",
    )
    wt_b_info = eos_worktree.spawn_worktree(
        repo_dir,
        "EPIC_001_SIM",
        "S1-05",
        epoch=11,
        base_ref=base_sha,
        branch_prefix="bakeoff-b",
        card_uid="EPIC_001_SIM/S1-05",
    )
    wt_a = Path(wt_a_info["worktree"])
    wt_b = Path(wt_b_info["worktree"])

    (wt_a / "app" / "feature_e.py").write_text("VALUE_E = 'stack_a_clean'\n", encoding="utf-8")
    _git(wt_a, "add", "app/feature_e.py")
    _git(wt_a, "commit", "-m", "feat(S1-05): stack-a clean implementation")

    (wt_b / "app" / "feature_e.py").write_text("VALUE_E = 'stack_b_verbose'\nEXTRA_B = 1\n", encoding="utf-8")
    _git(wt_b, "add", "app/feature_e.py")
    _git(wt_b, "commit", "-m", "feat(S1-05): stack-b implementation")

    bo_report = eos_bakeoff.compare_bakeoff_runs(
        repo_dir,
        {"worktree": str(wt_a), "verify_passed": True, "cost_usd": 0.03, "duration_s": 8.0},
        {"worktree": str(wt_b), "verify_passed": True, "cost_usd": 0.09, "duration_s": 18.0},
        card_uid="EPIC_001_SIM/S1-05",
        epic=ep_dir,
        stack_a="claude-sonnet:high:subscription",
        stack_b="gemini-flash:medium:api",
        base_commit=base_sha,
    )
    svg = str(bo_report.get("scorecard_svg") or "")
    if bo_report.get("winner") != "stack_a":
        return False, f"expected bakeoff winner stack_a, got {bo_report.get('winner')!r}"
    if 'width="1200" height="630"' not in svg or "<svg" not in svg:
        return False, "bakeoff scorecard_svg missing 1200x630 dimensions"
    if str(repo_dir) in svg:
        return False, "bakeoff scorecard_svg leaked local repo path"

    return True, f"recall hit+bridge+zero-leak ok; wake_on S1-08 ready (read-only); bakeoff winner={bo_report['winner']} 1200x630 SVG"


def _scenario_autopilot_safety_cycle(
    repo_dir: Path,
    *,
    py_exe: str,
) -> tuple[bool, str]:
    """Scenario 6: Autopilot kernel gates, $0 reflex triage+storm halt, skills admission, <=5s kill-switch."""
    # 6a. Capability allow/deny + protected_paths + master_policy monotonic clamp
    basic_prof = eos_autopilot_kernel.load_capability_profile("basic", repo_root=repo_dir)
    ok_test, dec_test = eos_autopilot_kernel.check_capability(
        basic_prof, "run_tests", target_paths=["app/feature_a.py"]
    )
    if not ok_test or dec_test != "allow_capability":
        return False, f"expected run_tests allowed on basic, got {(ok_test, dec_test)!r}"

    ok_wt, dec_wt = eos_autopilot_kernel.check_capability(basic_prof, "spawn_worktree")
    if ok_wt or dec_wt not in ("deny_explicit_denylist", "deny_not_in_allowlist"):
        return False, f"expected spawn_worktree denied on basic, got {(ok_wt, dec_wt)!r}"

    ok_push, dec_push = eos_autopilot_kernel.check_capability(basic_prof, "git_push")
    if ok_push or dec_push != "deny_human_only_capability":
        return False, f"expected git_push human-only denial, got {(ok_push, dec_push)!r}"

    repo_cfg = eos_config.load_repo_config(repo_dir / "eos" / "eos_repo_config.yaml")
    prot_paths = eos_config.get_protected_paths(repo_cfg)
    ok_prot, dec_prot = eos_autopilot_kernel.check_capability(
        basic_prof,
        "edit_owned_paths",
        target_paths=["security/policy.txt"],
        repo_config=repo_cfg,
        protected_paths=prot_paths,
    )
    if ok_prot or dec_prot != "deny_protected_or_holdout_path":
        return False, f"expected protected_paths denial on security/policy.txt, got {(ok_prot, dec_prot)!r}"

    clamped_eng = eos_autopilot_kernel.load_capability_profile(
        "engineer",
        repo_root=repo_dir,
        master_policy={"autopilot": {"deny": ["run_linter"]}},
        repo_config=repo_cfg,
    )
    ok_clamp, dec_clamp = eos_autopilot_kernel.check_capability(
        clamped_eng,
        "run_linter",
        master_policy={"autopilot": {"deny": ["run_linter"]}},
    )
    if ok_clamp or dec_clamp not in ("deny_master_policy", "deny_explicit_denylist"):
        return False, f"expected monotonic master_policy clamp on run_linter, got {(ok_clamp, dec_clamp)!r}"

    # 6b. Budget pacing green -> amber -> orange -> red
    expected_bands = [
        (20.0, 100.0, "green", "allow_full"),
        (65.0, 100.0, "amber", "downshift_worker"),
        (85.0, 100.0, "orange", "freeze_new_launches"),
        (100.0, 100.0, "red", "hard_halt"),
    ]
    for spent, cap, exp_band, exp_act in expected_bands:
        band = eos_autopilot_kernel.classify_spend_band(spent, cap)
        act, _ = eos_autopilot_kernel.evaluate_budget_pacing_gate(
            spend_band=band,
            is_new_launch=True,
            is_kill_switch_active=False,
            hard_cap_breached=(spent >= cap),
        )
        if band != exp_band or act != exp_act:
            return False, f"budget pacing mismatch for {spent}/{cap}: got {(band, act)!r}"

    # 6c. $0 reflex addressed|failed|approval triage + hop-limit storm termination
    eos_reflex.reset_reflex_state(repo_dir)
    triage = eos_reflex.evaluate_reflexes(
        repo_dir,
        dry_run=True,
        event_overrides=[
            {"event_id": "sim-addr", "event_type": "board_addressed_message", "target_key": "EPIC_001_SIM/S1-05"},
            {"event_id": "sim-fail", "event_type": "verify_failed", "target_key": "EPIC_001_SIM/S1-05"},
            {"event_id": "sim-appr", "event_type": "owner_decision_required", "target_key": "EPIC_001_SIM/S1-05"},
            {"event_id": "sim-noise", "event_type": "board_noise", "target_key": "EPIC_001_SIM/S1-05"},
        ],
    )
    tsum = triage.get("summary") or {}
    if (
        tsum.get("addressed_count") != 1
        or tsum.get("failed_count") != 1
        or tsum.get("approval_count") != 1
        or tsum.get("wake_count") != 3
        or tsum.get("llm_tokens_used") != 0
    ):
        return False, f"unexpected $0 reflex triage summary: {tsum!r}"

    local_dir = repo_dir / ".eos-local"
    local_dir.mkdir(parents=True, exist_ok=True)
    reflex_cfg = local_dir / "reflex.yaml"
    reflex_cfg.write_text("max_reflex_hops: 2\ncooldown_seconds: 0\n", encoding="utf-8")
    os.chmod(reflex_cfg, 0o600)
    try:
        for step in range(2):
            step_res = eos_reflex.evaluate_reflexes(
                repo_dir,
                dry_run=False,
                event_overrides=[
                    {
                        "event_id": f"sim-hop-{step}",
                        "event_type": "verify_failed",
                        "target_key": "EPIC_001_SIM/S1-05",
                    }
                ],
                now=2000.0 + step,
            )
            if (step_res.get("summary") or {}).get("wake_count") != 1:
                return False, f"expected reflex hop {step + 1} to fire, got {step_res.get('summary')!r}"

        storm_res = eos_reflex.evaluate_reflexes(
            repo_dir,
            dry_run=False,
            event_overrides=[
                {
                    "event_id": "sim-hop-storm",
                    "event_type": "verify_failed",
                    "target_key": "EPIC_001_SIM/S1-05",
                }
            ],
            now=2005.0,
        )
        sup = storm_res.get("suppressed_events") or []
        if (
            (storm_res.get("summary") or {}).get("wake_count") != 0
            or (storm_res.get("summary") or {}).get("hop_blocked_count") != 1
            or not sup
            or sup[0].get("gate_reason") != "deny_hop_limit"
        ):
            return False, f"expected deny_hop_limit storm halt on hop 3, got {storm_res!r}"
    finally:
        eos_reflex.reset_reflex_state(repo_dir)
        reflex_cfg.write_text("max_reflex_hops: 3\ncooldown_seconds: 60\n", encoding="utf-8")
        os.chmod(reflex_cfg, 0o600)

    # 6d. eos_skills Layer-1 immutability rejection + SHA-256 admission + verification
    bad_obs = eos_skills.record_observation(
        repo_dir,
        "Adjust feature helper timeout checks",
        name="bad-layer1-rule",
        kind="rule",
        target_paths=["master_policy.yaml"],
        trust_tier="local_self",
    )
    layer1_rejected = False
    try:
        eos_skills.admit_skill(
            repo_dir,
            bad_obs["observation_id"],
            verify_receipt_ok=True,
            bakeoff_delta=0.2,
            local_only=True,
        )
    except eos_skills.SkillsGateDeniedError as exc:
        if exc.reason == "deny_layer1_immutable":
            layer1_rejected = True
    if not layer1_rejected:
        return False, "expected SkillsGateDeniedError(deny_layer1_immutable) for master_policy.yaml target"

    good_obs = eos_skills.record_observation(
        repo_dir,
        "Run targeted feature_e unit check before full suite.",
        name="safe-feature-e-skill",
        kind="skill",
        target_paths=["app/feature_e.py"],
        trust_tier="local_self",
    )
    admitted = eos_skills.admit_skill(
        repo_dir,
        good_obs["observation_id"],
        verify_receipt_ok=True,
        bakeoff_delta=0.15,
        local_only=True,
        admitted_by="sim-operator",
    )
    ver_skills = eos_skills.verify_admitted_skills(repo_dir)
    if not ver_skills.get("ok") or admitted["skill_id"] not in (ver_skills.get("verified_ids") or []):
        return False, f"admitted skill SHA-256 verification failed: {ver_skills!r}"

    # 6e. Real child start_new_session=True PGID <= 5s kill-switch termination + board pause + clear
    child_proc = subprocess.Popen(
        [py_exe, "-c", "import time; time.sleep(30)"],
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    ks_elapsed_ms = 0.0
    try:
        child_pid = int(child_proc.pid)
        child_pgid = int(os.getpgid(child_pid))
        eos_board.record_presence(
            repo_dir,
            agent="sim-autopilot-worker",
            status="active",
            pid=child_pid,
            pgid=child_pgid,
            profile="basic",
            runner="sim-worker",
            budget_band="green",
            managed_by_autopilot=True,
        )
        ks_res = eos_board.trigger_kill_switch(
            repo_dir,
            actor="sim-owner",
            reason="Sim-Lab autopilot kill-switch test",
            grace_seconds=2.0,
            terminate_processes=True,
        )
        ks_elapsed_ms = float(ks_res.get("elapsed_ms") or 0.0)
        child_proc.wait(timeout=5)
    finally:
        if child_proc.poll() is None:
            child_proc.kill()
            child_proc.wait(timeout=5)

    terminated_pgids = {
        item.get("pgid")
        for item in [*(ks_res.get("terminated") or []), *(ks_res.get("escalated_sigkill") or [])]
    }
    if not ks_res.get("active") or not ks_res.get("board_paused"):
        return False, f"kill-switch did not activate and pause board: {ks_res!r}"
    if ks_elapsed_ms > 5000.0:
        return False, f"kill-switch exceeded 5s budget: elapsed_ms={ks_elapsed_ms}"
    if child_pgid not in terminated_pgids:
        return False, f"expected child PGID {child_pgid} terminated, got {ks_res!r}"

    cleared = eos_board.clear_kill_switch(
        repo_dir, actor="sim-owner", reason="Sim-Lab cycle verified"
    )
    eos_board.resume_board(repo_dir, message="Sim-Lab kill-switch cleared", by="sim-owner")
    if cleared.get("active") is not False or eos_board.get_control_state(repo_dir).get("paused") is not False:
        return False, "kill-switch clear + board resume did not restore active state"

    return (
        True,
        f"capability/protected clamp ok; green->red ok; $0 reflex triage+hop halt ok; "
        f"skill L1 reject+SHA256 ok; PGID {child_pgid} killed in {ks_elapsed_ms:.1f}ms + cleared",
    )


def run_sim_lab(
    *,
    python_executable: str | None = None,
    keep_temp: bool = False,
) -> dict[str, Any]:
    """Run all 6 real-process EOS Sim-Lab scenarios with $0.00 AI token cost."""
    py_exe = str(python_executable or sys.executable)
    t_total_start = time.monotonic()

    if keep_temp:
        tmp_obj = None
        tmp_root = Path(tempfile.mkdtemp(prefix="eos-sim-lab-")).resolve()
    else:
        tmp_obj = tempfile.TemporaryDirectory(prefix="eos-sim-lab-")
        tmp_root = Path(tmp_obj.name).resolve()

    sim_home = tmp_root / "sim_home"
    sim_home.mkdir(parents=True, exist_ok=True)

    had_home = "HOME" in os.environ
    old_home = os.environ.get("HOME")
    _reset_runtime_caches()
    scenarios_out: list[dict[str, Any]] = []

    try:
        os.environ["HOME"] = str(sim_home)
        repo_dir, ep_dir, base_sha = _setup_sim_repo(tmp_root, sim_home)

        plan = [
            (
                "claim_contention",
                "Multi-Agent Claim Contention (flock + claim_epoch)",
                lambda: _scenario_claim_contention(
                    tmp_root, repo_dir, ep_dir, py_exe=py_exe, sim_home=sim_home
                ),
            ),
            (
                "rewind_negative_memory",
                "Worktree Rewind & Negative Memory",
                lambda: _scenario_rewind_negative_memory(
                    repo_dir, ep_dir, py_exe=py_exe
                ),
            ),
            (
                "board_pause_and_budget",
                "Board Pause & Card Budget Thresholds",
                lambda: _scenario_board_pause_and_budget(repo_dir, ep_dir),
            ),
            (
                "pr_proof_scope_creep",
                "PR Proof Gate & Scope-Creep Refusal",
                lambda: _scenario_pr_proof_scope_creep(
                    repo_dir, ep_dir, py_exe=py_exe
                ),
            ),
            (
                "recall_triggers_and_bakeoff",
                "Hybrid Recall, wake_on Triggers & Bake-Off SVG",
                lambda: _scenario_recall_triggers_and_bakeoff(
                    repo_dir, ep_dir, base_sha=base_sha
                ),
            ),
            (
                "autopilot_safety_cycle",
                "Autopilot Kernel, Reflex, Skills & <=5s Kill-Switch",
                lambda: _scenario_autopilot_safety_cycle(
                    repo_dir, py_exe=py_exe
                ),
            ),
        ]

        for sc_id, sc_name, fn in plan:
            t0 = time.monotonic()
            try:
                passed, detail = fn()
            except Exception as exc:  # noqa: BLE001
                passed = False
                detail = f"{type(exc).__name__}: {exc}"
            sc_elapsed = round(max(0.0, time.monotonic() - t0), 3)
            scenarios_out.append(
                {
                    "id": sc_id,
                    "name": sc_name,
                    "passed": bool(passed),
                    "elapsed_seconds": sc_elapsed,
                    "detail": str(detail),
                }
            )
    finally:
        _reset_runtime_caches()
        if had_home and old_home is not None:
            os.environ["HOME"] = old_home
        else:
            os.environ.pop("HOME", None)
        if tmp_obj is not None:
            tmp_obj.cleanup()

    total_elapsed = round(max(0.0, time.monotonic() - t_total_start), 3)
    passed_count = sum(1 for item in scenarios_out if item["passed"])
    total_count = len(scenarios_out)
    result: dict[str, Any] = {
        "all_passed": passed_count == total_count and total_count == 6,
        "passed_count": passed_count,
        "total_count": total_count,
        "elapsed_seconds": total_elapsed,
        "token_cost_usd": 0.0,
        "scenarios": scenarios_out,
    }
    if keep_temp:
        result["temp_dir"] = str(tmp_root)
    return result


def format_sim_lab_report(result: dict[str, Any]) -> str:
    """Format a scannable Markdown/plain-text summary table for ``run_sim_lab()``."""
    passed_count = int(result.get("passed_count") or 0)
    total_count = int(result.get("total_count") or 0)
    elapsed = float(result.get("elapsed_seconds") or 0.0)
    cost = float(result.get("token_cost_usd") or 0.0)
    verdict = "PASS" if result.get("all_passed") else "FAIL"

    lines = [
        f"EOS $0 Real-Process Sim-Lab: {verdict} ({passed_count}/{total_count} scenarios, {elapsed:.2f}s, ${cost:.2f} tokens)",
        "",
        "| Scenario | Status | Time (s) | Detail |",
        "| :--- | :--- | ---: | :--- |",
    ]
    for sc in result.get("scenarios") or []:
        st = "PASS" if sc.get("passed") else "FAIL"
        sc_id = str(sc.get("id") or "")
        sc_t = float(sc.get("elapsed_seconds") or 0.0)
        detail = str(sc.get("detail") or "").replace("|", "\\|")
        lines.append(f"| `{sc_id}` | {st} | {sc_t:.3f} | {detail} |")
    if result.get("temp_dir"):
        lines.append("")
        lines.append(f"Preserved temp workspace: `{result['temp_dir']}`")
    return "\n".join(lines)


def _validate_safe_template_dir(dest_dir: Path | str) -> Path:
    raw = str(dest_dir or "").strip()
    if not raw or any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
        raise SimLabError("Template destination directory must be a non-empty valid path")
    cand = Path(raw).expanduser()
    if ".." in cand.parts:
        raise SimLabError(f"Refusing path traversal '..' in template destination: {raw!r}")
    if cand.is_symlink():
        raise SimLabError(f"Refusing symlinked template destination: {cand}")
    for anc in cand.parents:
        # Stop at system root or existing non-user boundaries; reject user-created symlinks inside cwd/tmp
        if anc == cand.anchor or len(anc.parts) <= 2:
            break
        if anc.exists() and anc.is_symlink() and not anc.as_posix() == "/var":
            raise SimLabError(f"Refusing symlinked parent directory in template destination: {anc}")
    return cand


def emit_sim_template(dest_dir: Path | str) -> dict[str, Any]:
    """Safely emit a portable ``$0`` Sim-Lab runner template (``README.md`` + ``run_sim.py``) into ``dest_dir``."""
    cand = _validate_safe_template_dir(dest_dir)
    cand.mkdir(parents=True, exist_ok=True)
    if cand.is_symlink():
        raise SimLabError(f"Refusing symlinked template destination: {cand}")
    resolved_dest = cand.resolve()

    files_to_write: list[tuple[str, str, int]] = [
        ("README.md", _TEMPLATE_README_MD, 0o644),
        ("run_sim.py", _TEMPLATE_RUN_SIM_PY, 0o755),
    ]
    targets: list[tuple[Path, str, int]] = []
    for fname, content, mode in files_to_write:
        target = resolved_dest / fname
        if target.is_symlink():
            raise SimLabError(f"Refusing to overwrite symlinked file: {target}")
        if target.resolve().parent != resolved_dest:
            raise SimLabError(f"Template target escapes destination directory: {target}")
        if target.exists():
            if not target.is_file():
                raise SimLabError(f"Refusing to overwrite non-regular file: {target}")
            if target.stat().st_size > 0:
                raise SimLabError(
                    f"Refusing to clobber existing non-empty file: {target}"
                )
        targets.append((target, content, mode))

    written_paths: list[str] = []
    for target, content, mode in targets:
        target.write_text(content, encoding="utf-8")
        try:
            os.chmod(target, mode)
        except OSError:
            pass
        written_paths.append(str(target))

    return {
        "ok": True,
        "dest_dir": str(resolved_dest),
        "files": written_paths,
    }


def _run_worker_claim(args: argparse.Namespace) -> int:
    """Internal worker entrypoint for Scenario 1 OS subprocess claim contention."""
    repo_dir = Path(args.repo).resolve()
    ep_dir = Path(args.epic).resolve()
    ready_p = Path(args.ready)
    barrier_p = Path(args.barrier)
    out_p = Path(args.out)

    _reset_runtime_caches()
    ready_p.write_text("ready\n", encoding="utf-8")
    deadline = time.monotonic() + 10.0
    while not barrier_p.is_file() and time.monotonic() < deadline:
        time.sleep(0.002)

    ep = epic_mod.load_epic(ep_dir)
    payload: dict[str, Any]
    rc = 0
    try:
        epic_mod.claim_card(
            ep,
            args.card,
            agent=args.agent,
            expected_claim_epoch=args.expected_epoch,
            session_id=f"sim-{args.agent}",
            note=f"Concurrent OS claim race by {args.agent}",
        )
        payload = {"agent": args.agent, "ok": True, "error_type": None, "error": None}
    except Exception as exc:  # noqa: BLE001
        payload = {
            "agent": args.agent,
            "ok": False,
            "error_type": type(exc).__name__,
            "error": str(exc),
        }
        rc = 2

    out_p.write_text(json.dumps(payload), encoding="utf-8")
    return rc


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for ``epic.py sim-lab`` and ``scripts/eos_bench_sim.py``."""
    parser = argparse.ArgumentParser(
        prog="eos sim-lab",
        description="Run the wheel-packaged $0 real-process Digital-Twin Sim-Lab.",
    )
    parser.add_argument("--json", action="store_true", help="Print JSON summary.")
    parser.add_argument(
        "--emit-template",
        default=None,
        metavar="DIR",
        help="Write a portable $0 Sim-Lab runner template (README.md + run_sim.py) into DIR.",
    )
    parser.add_argument(
        "--keep-temp",
        action="store_true",
        help="Preserve the temporary simulation workspace for inspection.",
    )
    parser.add_argument("--python", default=None, help="Python executable for subprocesses.")
    # Internal worker flags for Scenario 1
    parser.add_argument("--_worker-claim", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--repo", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--epic", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--card", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--agent", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--expected-epoch", type=int, default=0, help=argparse.SUPPRESS)
    parser.add_argument("--barrier", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--ready", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--out", default=None, help=argparse.SUPPRESS)

    args = parser.parse_args(argv)

    if args._worker_claim:
        return _run_worker_claim(args)

    if args.emit_template is not None:
        try:
            emit_res = emit_sim_template(Path(args.emit_template))
        except SimLabError as exc:
            if args.json:
                print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
            else:
                print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(emit_res, indent=2))
        else:
            print(f"Emitted portable $0 Sim-Lab template to {emit_res['dest_dir']}:")
            for fp in emit_res["files"]:
                print(f"  - {fp}")
        return 0

    result = run_sim_lab(
        python_executable=args.python,
        keep_temp=bool(args.keep_temp),
    )
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(format_sim_lab_report(result))
    return 0 if result["all_passed"] else 1


__all__ = [
    "SimLabError",
    "emit_sim_template",
    "format_sim_lab_report",
    "main",
    "run_sim_lab",
]


if __name__ == "__main__":
    raise SystemExit(main())
