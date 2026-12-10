#!/usr/bin/env python3
"""Extended 12+ Agent Linked-Worktree Collision & Rewind Stress Lab for EOS.

Exercises real OS subprocesses contending from linked Git worktrees against a
shared primary checkout (``git-common-dir`` resolution + ``flock`` +
``strict_path_locks`` + ``claim_epoch`` fencing + dirty-worktree reclaim +
secret-redacted ``eos diff`` + ``eos rewind`` Negative Memory).

Usage:
    python3 examples/collision-lab/extended_stress_sim.py --agents 12 --json
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
FRAMEWORK_DIR = REPO_ROOT / "framework"
if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))

import eos_config  # noqa: E402
import eos_diff  # noqa: E402
import eos_rewind  # noqa: E402
import epic as epic_mod  # noqa: E402


def _git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=check,
        env=env,
        timeout=30,
    )


_WORKER_CODE = """
import json, os, sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import epic as epic_mod

wt_dir = Path(sys.argv[2]).resolve()
ep_dir = Path(sys.argv[3]).resolve()
card_id = sys.argv[4]
agent = sys.argv[5]
ready_p = Path(sys.argv[6])
barrier_p = Path(sys.argv[7])
out_p = Path(sys.argv[8])

os.chdir(str(wt_dir))
ready_p.write_text("ready\\n", encoding="utf-8")
deadline = time.monotonic() + 15.0
while not barrier_p.is_file() and time.monotonic() < deadline:
    time.sleep(0.002)

ep = epic_mod.load_epic(ep_dir)
try:
    epic_mod.claim_card(
        ep,
        card_id,
        agent=agent,
        expected_claim_epoch=0,
        session_id=f"lab-{agent}",
        note=f"Linked-worktree stress race by {agent}",
    )
    payload = {"agent": agent, "card": card_id, "ok": True, "error_type": None, "error": None}
except Exception as exc:
    payload = {"agent": agent, "card": card_id, "ok": False, "error_type": type(exc).__name__, "error": str(exc)}
out_p.write_text(json.dumps(payload), encoding="utf-8")
"""


def run_extended_stress_lab(*, agents: int = 12, python_executable: str | None = None) -> dict[str, Any]:
    """Run an N-process linked-worktree contention + dirty reclaim/diff/rewind stress test."""
    if agents < 4 or agents % 2 != 0:
        raise ValueError("agents must be an even integer >= 4")
    py_exe = str(python_executable or sys.executable)
    t0 = time.monotonic()
    pairs = agents // 2

    with tempfile.TemporaryDirectory(prefix="eos-ext-collision-lab-") as tmp:
        tmp_root = Path(tmp).resolve()
        repo = tmp_root / "repo"
        repo.mkdir(parents=True, exist_ok=True)
        _git(repo, "init", "-b", "main")
        _git(repo, "config", "user.name", "Collision Lab")
        _git(repo, "config", "user.email", "lab@example.com")
        _git(repo, "config", "commit.gpgsign", "false")

        (repo / "eos").mkdir(parents=True, exist_ok=True)
        (repo / "eos" / "eos_repo_config.yaml").write_text(
            "\n".join(
                [
                    "repo_id: eos-extended-collision-lab",
                    "push_policy: no_push",
                    "strict_path_locks: true",
                    "worktree:",
                    "  enabled: true",
                    "  branch_prefix: eos",
                    "streams:",
                    "  - id: epics",
                    "    title: Lab Epics",
                    "    kind: epics_dir",
                    "    path: specs",
                    "",
                ]
            ),
            encoding="utf-8",
        )
        (repo / ".gitignore").write_text(".eos-board/\n.eos-local/\n**/.eos.lock\n", encoding="utf-8")
        (repo / "app").mkdir(parents=True, exist_ok=True)
        for idx in range(pairs):
            (repo / "app" / f"mod_{idx}.py").write_text(f"VAL_{idx} = 0\n", encoding="utf-8")
        (repo / "app" / "stall_target.py").write_text("STALL = 0\n", encoding="utf-8")

        ep_dir = repo / "specs" / "EPIC_001_EXT"
        epic_mod.init_epic(ep_dir, "EPIC_001_EXT", "Extended Collision Lab", light=False, scope="Stress test.")
        ep = epic_mod.load_epic(ep_dir)

        specs: list[tuple[str, str]] = []
        for idx in range(agents):
            cid = f"S1-{idx + 1:02d}"
            path = f"app/mod_{idx // 2}.py"
            specs.append((cid, path))
            epic_mod.new_card(ep, cid, f"Contend {cid}", "S1", owns_paths=[path], scope=f"Own {path}.")
        epic_mod.new_card(ep, "S2-01", "Stall reclaim & rewind target", "S2", owns_paths=["app/stall_target.py"], scope="Rewind test.")
        epic_mod.run_checkpoint(ep)
        _git(repo, "add", ".")
        _git(repo, "commit", "-m", "chore: seed extended collision lab")
        base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

        barrier = tmp_root / "go.flag"
        worker_script = tmp_root / "worker.py"
        worker_script.write_text(_WORKER_CODE, encoding="utf-8")

        procs: list[tuple[str, str, str, subprocess.Popen[str], Path]] = []
        for idx, (cid, path) in enumerate(specs):
            wt_dir = tmp_root / f"wt_{idx + 1:02d}"
            _git(repo, "worktree", "add", "-b", f"feat/lab-{idx + 1:02d}", str(wt_dir), base_sha)
            agent = f"lab-agent-{idx + 1:02d}"
            ready_p = tmp_root / f"ready_{idx:02d}.flag"
            out_p = tmp_root / f"out_{idx:02d}.json"
            env = dict(os.environ)
            env["HOME"] = str(tmp_root / f"home_{idx:02d}")
            Path(env["HOME"]).mkdir(parents=True, exist_ok=True)
            env["PYTHONPATH"] = os.pathsep.join([str(FRAMEWORK_DIR), *(p for p in sys.path if p)])
            env["EOS_AGENT"] = agent
            env[eos_config.CONFIG_ENV_VAR] = str(repo / "eos" / "eos_repo_config.yaml")
            proc = subprocess.Popen(
                [
                    py_exe,
                    str(worker_script),
                    str(FRAMEWORK_DIR),
                    str(wt_dir),
                    str(wt_dir / "specs" / "EPIC_001_EXT"),
                    cid,
                    agent,
                    str(ready_p),
                    str(barrier),
                    str(out_p),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=env,
            )
            procs.append((agent, cid, path, proc, ready_p))

        deadline = time.monotonic() + 15.0
        while time.monotonic() < deadline:
            if all(rp.is_file() for _, _, _, _, rp in procs):
                break
            time.sleep(0.01)

        barrier.write_text("go\n", encoding="utf-8")

        results: list[dict[str, Any]] = []
        for idx, (agent, cid, path, proc, _) in enumerate(procs):
            stdout_txt, stderr_txt = proc.communicate(timeout=25)
            out_p = tmp_root / f"out_{idx:02d}.json"
            data = json.loads(out_p.read_text(encoding="utf-8")) if out_p.is_file() else {
                "agent": agent,
                "card": cid,
                "ok": False,
                "error_type": "MissingOutput",
                "error": stdout_txt + stderr_txt,
            }
            data["owns_path"] = path
            results.append(data)

        winners = [r for r in results if r["ok"]]
        losers = [r for r in results if not r["ok"]]
        winner_paths = [r["owns_path"] for r in winners]
        zero_double_claims = len(winners) == pairs and len(losers) == pairs and len(set(winner_paths)) == pairs

        # Dirty-worktree stall reclaim -> redacted diff -> rewind -> clean re-claim
        epic_mod.claim_card(ep, "S2-01", agent="stalled-worker", worktree="auto", session_id="sess-stall-1")
        s2_card = epic_mod.parse_card(ep.work / "S2-01.md")
        s2_wt = Path(str(s2_card.opt("worktree")))
        secret_canary = "ghp_1234567890abcdefghijklmnop1234567890"
        (s2_wt / "app" / "stall_target.py").write_text(
            f"STALL = 1\nTOKEN = '{secret_canary}'\n",
            encoding="utf-8",
        )
        diff_res = eos_diff.collect_card_dirty_diff(
            repo,
            epic_id="EPIC_001_EXT",
            card_id="S2-01",
            card_meta=s2_card.meta,
        )
        diff_text = eos_diff.format_dirty_diff_text(diff_res)
        diff_redacted_ok = secret_canary not in diff_text and eos_diff.REDACTED_SECRET_MARKER in diff_text

        rw_res = epic_mod.rewind_card(
            ep,
            "S2-01",
            reason="Stalled dirty worker rewound",
            failure_category="stalled_worker",
            actor="owner",
            keep_worktree=False,
        )
        rewind_ok = bool(rw_res.get("ok") and rw_res.get("archived") and rw_res.get("reset"))
        s2_after = epic_mod.parse_card(ep.work / "S2-01.md")
        neg_mem_ok = eos_rewind.NEGATIVE_MEMORY_HEADING in (ep.work / "S2-01.md").read_text(encoding="utf-8")
        epic_mod.claim_card(ep, "S2-01", agent="fresh-worker", expected_claim_epoch=2, session_id="sess-fresh-2")
        reclaim_epoch_ok = epic_mod.card_claim_epoch(epic_mod.parse_card(ep.work / "S2-01.md")) == 3

        ok = bool(zero_double_claims and diff_redacted_ok and rewind_ok and neg_mem_ok and reclaim_epoch_ok and s2_after.status == "todo")
        return {
            "ok": ok,
            "agents": agents,
            "pairs": pairs,
            "winners": len(winners),
            "losers": len(losers),
            "sample_errors": [r.get("error") for r in losers[:3]],
            "zero_double_claims": zero_double_claims,
            "diff_redacted_ok": diff_redacted_ok,
            "rewind_ok": rewind_ok,
            "negative_memory_ok": neg_mem_ok,
            "reclaim_epoch_ok": reclaim_epoch_ok,
            "elapsed_seconds": round(time.monotonic() - t0, 3),
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run EOS 12+ agent linked-worktree & rewind stress lab.")
    parser.add_argument("--agents", type=int, default=12, help="Number of concurrent agent processes (even >= 4)")
    parser.add_argument("--json", dest="as_json", action="store_true", help="Emit JSON summary")
    args = parser.parse_args(argv)
    res = run_extended_stress_lab(agents=args.agents)
    if args.as_json:
        print(json.dumps(res, indent=2))
    else:
        print(
            f"Extended Collision Lab: {'PASS' if res['ok'] else 'FAIL'} "
            f"({res['agents']} processes, {res['winners']} disjoint winners, "
            f"{res['losers']} refusals, diff_redacted={res['diff_redacted_ok']}, "
            f"rewind={res['rewind_ok']}, {res['elapsed_seconds']}s)"
        )
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
