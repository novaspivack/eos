#!/usr/bin/env python3
"""Create a disposable Git repository for stress-testing SwarmCNS multi-agent coordination.

Installs SwarmCNS from this repository via ``scripts/install.py``, seeds a small Python
package with pytest tests, initializes ``specs/EPIC_001_LAB`` with cards covering
same-card races, ``owns_paths`` file-scope overlap guards, isolated worktrees, and
DAG serialization, and bundles an automated 4-process race harness.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

CNS_ROOT = Path(__file__).resolve().parents[2]


GITIGNORE = """.eos-site/
.eos-chat/
.eos-board/
**/.eos.lock
cns/cns_local_streams.yaml
eos/cns_local_streams.yaml
__pycache__/
*.py[cod]
.pytest_cache/
.DS_Store
"""

SCORING_PY = '''"""Scoring utilities for the SwarmCNS multi-agent collision lab."""

from __future__ import annotations


def compute_score(values: list[float], weight: float = 1.0) -> float:
    """Return the weighted mean of non-empty numeric values."""
    if not values:
        return 0.0
    return (sum(values) / len(values)) * weight


def normalize_scores(values: list[float]) -> list[float]:
    """Scale non-negative scores into [0.0, 1.0] relative to the maximum."""
    if not values:
        return []
    peak = max(values)
    if peak == 0:
        return [0.0 for _ in values]
    return [v / peak for v in values]
'''

FORMATTER_PY = '''"""Report formatter consuming app.scoring."""

from __future__ import annotations

from app.scoring import compute_score, normalize_scores


def format_report(title: str, values: list[float], weight: float = 1.0) -> str:
    """Render a compact single-line summary report."""
    score = compute_score(values, weight=weight)
    norm = normalize_scores(values)
    top = max(norm) if norm else 0.0
    return f"{title}: score={score:.2f}, peak_norm={top:.2f}"
'''

TEST_SCORING_PY = '''"""Unit tests for the SwarmCNS multi-agent collision lab."""

from __future__ import annotations

from app.formatter import format_report
from app.scoring import compute_score, normalize_scores


def test_compute_score_basic() -> None:
    assert compute_score([10.0, 20.0, 30.0]) == 20.0
    assert compute_score([10.0, 20.0], weight=0.5) == 7.5
    assert compute_score([]) == 0.0


def test_normalize_scores_basic() -> None:
    assert normalize_scores([2.0, 4.0, 8.0]) == [0.25, 0.5, 1.0]
    assert normalize_scores([0.0, 0.0]) == [0.0, 0.0]
    assert normalize_scores([]) == []


def test_format_report() -> None:
    assert format_report("Demo", [10.0, 30.0]) == "Demo: score=20.00, peak_norm=1.00"
'''

STRESS_RACE_PY = '''#!/usr/bin/env python3
"""Automated 4-process simultaneous EOS claim race & owns_paths overlap harness."""

from __future__ import annotations

import concurrent.futures
import subprocess
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
EPIC = "specs/EPIC_001_LAB"
AGENTS = ("antigravity-1", "claude-code-1", "codex-1", "cursor-1")


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [PY, "cns/epic.py", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def main() -> int:
    card = sys.argv[1] if len(sys.argv) > 1 else "S1-01"
    barrier = threading.Barrier(len(AGENTS))

    def try_claim(agent: str) -> tuple[str, int, str]:
        barrier.wait()
        proc = _run("claim", card, "--agent", agent, "--epic", EPIC)
        return agent, proc.returncode, (proc.stdout or proc.stderr).strip()

    print(f"=== 1. 4-Process Simultaneous Claim Race on {card} ===")
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(AGENTS)) as pool:
        results = list(pool.map(try_claim, AGENTS))

    winners = [r for r in results if r[1] == 0]
    losers = [r for r in results if r[1] != 0]
    for agent, rc, msg in results:
        tag = "WINNER" if rc == 0 else "REFUSED"
        print(f"  [{tag:7s}] {agent:14s} -> rc={rc} | {msg}")

    assert len(winners) == 1, f"Expected 1 winner, got {len(winners)}"
    assert len(losers) == len(AGENTS) - 1

    winner_agent = winners[0][0]
    loser_agent = losers[0][0]

    print(f"\\n=== 2. Cross-Agent Release Hijack Refusal ({loser_agent} -> {winner_agent}) ===")
    hijack = _run("release", card, "--agent", loser_agent, "--status", "done", "--note", "hijack", "--epic", EPIC)
    print(f"  rc={hijack.returncode} | {(hijack.stdout or hijack.stderr).strip()}")
    assert hijack.returncode != 0

    # Release the Step-1 winner cleanly before testing S2-01 vs S2-02 path overlap
    assert _run("release", card, "--agent", winner_agent, "--status", "todo", "--note", "Reset after race test", "--epic", EPIC).returncode == 0

    print("\\n=== 3. Shared-Tree owns_paths Overlap Refusal (S2-01 vs S2-02 on app/scoring.py) ===")
    c1 = _run("claim", "S2-01", "--agent", "claude-code-1", "--epic", EPIC)
    assert c1.returncode == 0, c1.stderr
    c2 = _run("claim", "S2-02", "--agent", "codex-1", "--epic", EPIC)
    print(f"  S2-01 (claude-code-1): rc={c1.returncode} | {(c1.stdout or c1.stderr).strip()}")
    print(f"  S2-02 (codex-1):       rc={c2.returncode} | {(c2.stdout or c2.stderr).strip()}")
    assert c2.returncode != 0, "Expected shared-tree owns_paths overlap refusal!"

    # Cleanly release back to todo so the lab stays ready for interactive multi-IDE runs
    assert _run("release", "S2-01", "--agent", "claude-code-1", "--status", "todo", "--note", "Reset after harness", "--epic", EPIC).returncode == 0

    val = _run("validate", "--epic", EPIC)
    assert val.returncode == 0, val.stdout + val.stderr
    print("\\nPASS: 1 winner, 3 hard refusals, hijack refused, owns_paths overlap refused, schema valid.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''


def _run(cmd: list[str], cwd: Path) -> None:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(cmd)}\n{proc.stdout}\n{proc.stderr}")


def create_lab(destination: Path, *, python_bin: str = sys.executable) -> Path:
    dest = destination.expanduser().resolve()
    if dest.exists() and any(dest.iterdir()):
        raise FileExistsError(f"Destination {dest} already exists and is not empty")
    (dest / "app").mkdir(parents=True, exist_ok=True)
    (dest / "tests").mkdir(parents=True, exist_ok=True)
    (dest / "scripts").mkdir(parents=True, exist_ok=True)
    (dest / "specs").mkdir(parents=True, exist_ok=True)

    _run(["git", "init", "-b", "main"], cwd=dest)
    _run(["git", "config", "user.email", "lab@example.com"], cwd=dest)
    _run(["git", "config", "user.name", "SwarmCNS Collision Lab"], cwd=dest)

    _run([python_bin, str(CNS_ROOT / "scripts" / "install.py"), "--destination", str(dest)], cwd=dest)

    (dest / ".gitignore").write_text(GITIGNORE, encoding="utf-8")
    (dest / "app" / "__init__.py").write_text('"""SwarmCNS collision lab package."""\n', encoding="utf-8")
    (dest / "app" / "scoring.py").write_text(SCORING_PY, encoding="utf-8")
    (dest / "app" / "formatter.py").write_text(FORMATTER_PY, encoding="utf-8")
    (dest / "tests" / "test_scoring.py").write_text(TEST_SCORING_PY, encoding="utf-8")
    (dest / "scripts" / "stress_race.py").write_text(STRESS_RACE_PY, encoding="utf-8")

    # Configure repo config with push_policy: no_push and streams
    (dest / "cns" / "cns_repo_config.yaml").write_text(
        "\n".join([
            "repo_id: cns-collision-lab",
            "approval_authority: Lab Owner",
            "epic_id:",
            "  pattern: ^EPIC_(?P<num>\\d+)_(?P<suffix>[A-Z0-9]{3})$",
            "  allow_lowercase_folder: false",
            "  logical_id_map: {}",
            "push_policy: no_push",
            "strict_path_locks: false",
            "worktree:",
            "  enabled: false",
            "validate:",
            "  worktree_check: false",
            "  plugins: []",
            "render:",
            "  plugins: []",
            "brief:",
            "  footer_template: portable",
            "tool_path: cns/epic.py",
            "streams:",
            "  - id: epics",
            "    title: Collision Lab Epics",
            "    kind: epics_dir",
            "    path: specs",
            "    category: epics",
            "",
        ]),
        encoding="utf-8",
    )

    # Wire standard shipped AGENTS.eos.example.md -> AGENTS.md + CLAUDE.md
    example_agents = (dest / "AGENTS.cns.example.md").read_text(encoding="utf-8")
    header = (
        "# Repository Configuration\n\n"
        f"- **Python:** `{python_bin}`\n"
        "- **SwarmCNS directory:** `cns/` (follow `cns/CNS_AGENT_RULES.md`)\n"
        "- **Specs root:** `specs/` (start at `specs/CNS_HOME.md`)\n\n"
        "---\n\n"
    )
    (dest / "AGENTS.md").write_text(header + example_agents, encoding="utf-8")
    (dest / "CLAUDE.md").write_text("@AGENTS.md\n", encoding="utf-8")

    (dest / "specs" / "CNS_HOME.md").write_text(
        "# CNS_HOME — Multi-Agent Collision Lab\n\n"
        "- **Active epic:** `specs/EPIC_001_LAB`\n"
        f"- **Python:** `{python_bin}`\n"
        "- **Next authorized action:** Complete ready cards in `specs/EPIC_001_LAB`.\n",
        encoding="utf-8",
    )

    epic_py = str(dest / "cns" / "epic.py")
    epic_dir = "specs/EPIC_001_LAB"
    _run([python_bin, epic_py, "init", "--epic", epic_dir, "--id", "EPIC_001_LAB", "--title", "Multi-Agent Coordination Lab"], cwd=dest)
    _run([python_bin, epic_py, "new", "S1-01", "--epic", epic_dir, "--stage", "S1", "--title", "Rename compute_score to calculate_score across app/ and tests/", "--owns-paths", "app/scoring.py", "app/formatter.py", "tests/test_scoring.py"], cwd=dest)
    _run([python_bin, epic_py, "new", "S1-02", "--epic", epic_dir, "--stage", "S1", "--title", "Add median_score helper in app/stats.py with unit tests", "--owns-paths", "app/stats.py", "tests/test_stats.py"], cwd=dest)
    _run([python_bin, epic_py, "new", "S1-03", "--epic", epic_dir, "--stage", "S1", "--title", "Add CLI summary helper in app/cli.py with unit tests", "--owns-paths", "app/cli.py", "tests/test_cli.py"], cwd=dest)
    _run([python_bin, epic_py, "new", "S2-01", "--epic", epic_dir, "--stage", "S2", "--title", "Rename normalize_scores to rescale_scores (worktree A)", "--owns-paths", "app/scoring.py", "app/formatter.py", "tests/test_scoring.py"], cwd=dest)
    _run([python_bin, epic_py, "new", "S2-02", "--epic", epic_dir, "--stage", "S2", "--title", "Rename normalize_scores to standardize_scores (worktree B)", "--owns-paths", "app/scoring.py", "app/formatter.py", "tests/test_scoring.py"], cwd=dest)
    _run([python_bin, epic_py, "new", "S3-01", "--epic", epic_dir, "--stage", "S3", "--title", "Add min_max_range helper in app/scoring.py", "--owns-paths", "app/scoring.py", "tests/test_scoring.py"], cwd=dest)
    _run([python_bin, epic_py, "new", "S3-02", "--epic", epic_dir, "--stage", "S3", "--title", "Consume min_max_range in app/formatter.py", "--depends-on", "S3-01", "--owns-paths", "app/formatter.py", "tests/test_scoring.py"], cwd=dest)
    _run([python_bin, epic_py, "checkpoint", "--epic", epic_dir], cwd=dest)

    _run(["git", "add", "."], cwd=dest)
    _run(["git", "commit", "-m", "chore: initialize disposable SwarmCNS multi-agent collision lab"], cwd=dest)
    return dest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create a disposable SwarmCNS multi-agent collision stress-test lab.")
    parser.add_argument("--output", required=True, type=Path, help="Target directory for the new disposable Git repository")
    args = parser.parse_args(argv)
    created = create_lab(args.output)
    print(f"Created SwarmCNS collision lab at {created}")
    print(f"Run automated race test:  {sys.executable} {created / 'scripts' / 'stress_race.py'}")
    print(f"Launch live dashboard:    {sys.executable} {created / 'cns' / 'epic.py'} site serve --repo {created} --writable --port 8769")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
