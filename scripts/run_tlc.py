#!/usr/bin/env python3
"""Auto-discover and run TLA+ TLC model checks under ``formal/tla/``.

Expects:
- ``*_Fixed.cfg`` configurations to PASS (TLC exit code 0, zero invariant violations).
- ``*_Buggy*.cfg`` configurations to FAIL (non-zero TLC exit code with an invariant violation).

Gracefully skips with clear installation instructions when ``java`` or
``tla2tools.jar`` is not installed locally, unless ``--require-tlc`` is passed
(used in CI to enforce machine-checked proofs).
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_TLA_DIR = REPO_ROOT / "formal" / "tla"
CFG_PATTERN = re.compile(r"^(?P<module>.+)_(?P<kind>Fixed|Buggy.*)\.cfg$")
KNOWN_TLA_MODULES: tuple[str, ...] = (
    "CnsClaimReorder",
    "CnsControlSync",
    "CnsCommunityApplicationFlow",
    "CnsPortfolioCsrfIsolation",
    "CnsWorktreeRewind",
    "CnsAutopilotKillSwitch",
    "CnsStaleLockRace",
    "CnsAutopilotSelfHealLoop",
    "CnsPolicyEpochDecisionBlock",
    "CnsRemoteCasLease",
    "CnsSwarmAutopilotBridge",
    "CnsAmbientConflictArbiter",
    "CnsChainFollowOnLifecycle",
)


def discover_configs(tla_dir: pathlib.Path = DEFAULT_TLA_DIR) -> list[dict[str, Any]]:
    """Discover ``*_Fixed.cfg`` and ``*_Buggy*.cfg`` configurations and their ``.tla`` modules."""
    if not tla_dir.is_dir():
        return []
    entries: list[dict[str, Any]] = []
    for cfg in sorted(tla_dir.glob("*.cfg")):
        m = CFG_PATTERN.match(cfg.name)
        if not m:
            continue
        mod_name = m.group("module")
        kind = m.group("kind")
        tla_path = tla_dir / f"{mod_name}.tla"
        entries.append(
            {
                "config": cfg,
                "config_rel": cfg.relative_to(REPO_ROOT).as_posix() if cfg.is_relative_to(REPO_ROOT) else str(cfg),
                "tla": tla_path,
                "tla_rel": tla_path.relative_to(REPO_ROOT).as_posix() if tla_path.is_relative_to(REPO_ROOT) else str(tla_path),
                "module": mod_name,
                "expected": "pass" if kind == "Fixed" else "fail",
            }
        )
    return entries


def find_java() -> str | None:
    """Return a working ``java`` executable path, ignoring macOS empty stubs."""
    candidates: list[str] = []
    java_home = os.environ.get("JAVA_HOME", "").strip()
    if java_home:
        candidates.append(str(pathlib.Path(java_home).expanduser() / "bin" / "java"))
    which_java = shutil.which("java")
    if which_java:
        candidates.append(which_java)
    candidates.extend(
        [
            "/opt/homebrew/opt/openjdk/bin/java",
            "/opt/homebrew/opt/openjdk@21/bin/java",
            "/opt/homebrew/opt/openjdk@17/bin/java",
            "/usr/local/opt/openjdk/bin/java",
            "/usr/local/opt/openjdk@21/bin/java",
        ]
    )
    seen: set[str] = set()
    for cand in candidates:
        if not cand or cand in seen:
            continue
        seen.add(cand)
        try:
            if not pathlib.Path(cand).is_file():
                continue
            proc = subprocess.run(
                [cand, "-version"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            continue
        if proc.returncode == 0:
            return cand
    return None


def find_tla2tools_jar(explicit_jar: str | None = None, repo_root: pathlib.Path = REPO_ROOT) -> pathlib.Path | None:
    """Locate ``tla2tools.jar`` from CLI flag, env var, or standard local paths."""
    if explicit_jar:
        cand = pathlib.Path(explicit_jar).expanduser()
        return cand.resolve() if cand.is_file() else None
    candidates: list[pathlib.Path] = []
    env_jar = os.environ.get("TLA2TOOLS_JAR", "").strip()
    if env_jar:
        candidates.append(pathlib.Path(env_jar).expanduser())
    candidates.extend(
        [
            repo_root / "formal" / "tla" / "tla2tools.jar",
            repo_root / ".tla" / "tla2tools.jar",
            pathlib.Path("/tmp/tla2tools.jar"),
            pathlib.Path.home() / ".local" / "share" / "tla" / "tla2tools.jar",
            pathlib.Path("/usr/local/lib/tla2tools.jar"),
            pathlib.Path("/opt/tla/tla2tools.jar"),
        ]
    )
    for cand in candidates:
        try:
            if cand.is_file():
                return cand.resolve()
        except OSError:
            continue
    return None


def run_single_config(
    entry: dict[str, Any],
    *,
    java_bin: str,
    jar_path: pathlib.Path,
    workers: str = "2",
    timeout_seconds: int = 120,
) -> dict[str, Any]:
    """Execute TLC on a single ``.cfg`` / ``.tla`` pair inside a disposable metadir."""
    cfg_path: pathlib.Path = entry["config"]
    tla_path: pathlib.Path = entry["tla"]
    expected: str = entry["expected"]
    if not tla_path.is_file():
        return {
            "config": entry["config_rel"],
            "expected": expected,
            "ok": False,
            "returncode": -1,
            "duration_s": 0.0,
            "reason": f"Missing TLA+ module {tla_path}",
            "violated_invariant": None,
        }

    t0 = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="cns_tlc_") as tmp_meta:
        tmp_dir = pathlib.Path(tmp_meta)
        tmp_tla = tmp_dir / tla_path.name
        tmp_cfg = tmp_dir / cfg_path.name
        shutil.copy2(tla_path, tmp_tla)
        shutil.copy2(cfg_path, tmp_cfg)
        cmd = [
            java_bin,
            "-XX:+UseParallelGC",
            "-cp",
            str(jar_path),
            "tlc2.TLC",
            "-deadlock",
            "-workers",
            str(workers),
            "-metadir",
            str(tmp_dir / "meta"),
            "-config",
            str(tmp_cfg),
            str(tmp_tla),
        ]
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(tmp_dir),
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                check=False,
            )
            elapsed = round(time.monotonic() - t0, 3)
            combined = f"{proc.stdout}\n{proc.stderr}"
            viol_match = re.search(r"Invariant\s+([A-Za-z0-9_]+)\s+is violated", combined)
            violated = viol_match.group(1) if viol_match else None
            distinct_matches = re.findall(r"(\d+)\s+distinct states found", combined)
            distinct_states = int(distinct_matches[-1]) if distinct_matches else None

            if expected == "pass":
                ok = proc.returncode == 0 and violated is None and "Error:" not in combined
                reason = "passed" if ok else (f"violated {violated}" if violated else f"TLC exited {proc.returncode}")
            else:
                ok = proc.returncode != 0 and violated is not None
                reason = f"triggered expected violation ({violated})" if ok else (
                    "unexpectedly passed (no invariant violated)" if proc.returncode == 0
                    else f"failed without invariant violation (rc={proc.returncode})"
                )
            return {
                "config": entry["config_rel"],
                "expected": expected,
                "ok": ok,
                "returncode": proc.returncode,
                "duration_s": elapsed,
                "distinct_states": distinct_states,
                "violated_invariant": violated,
                "reason": reason,
                "output_tail": "\n".join(combined.strip().splitlines()[-20:]) if not ok else "",
            }
        except subprocess.TimeoutExpired:
            return {
                "config": entry["config_rel"],
                "expected": expected,
                "ok": False,
                "returncode": -1,
                "duration_s": round(time.monotonic() - t0, 3),
                "distinct_states": None,
                "violated_invariant": None,
                "reason": f"TLC timed out after {timeout_seconds}s",
            }


def _install_hint() -> str:
    return (
        "Install a Java 11+ JRE and download tla2tools.jar from "
        "https://github.com/tlaplus/tlaplus/releases (e.g. to ~/.local/share/tla/tla2tools.jar "
        "or set TLA2TOOLS_JAR=/path/to/tla2tools.jar)."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run TLA+ TLC model checks for SwarmCNS formal specs.")
    parser.add_argument("--tla-dir", default=str(DEFAULT_TLA_DIR), help="Directory containing .tla and .cfg files")
    parser.add_argument("--jar", default=None, help="Explicit path to tla2tools.jar")
    parser.add_argument("--workers", default="2", help="TLC worker threads (default: 2)")
    parser.add_argument("--timeout", type=int, default=300, help="Timeout per config in seconds")
    parser.add_argument("--list", action="store_true", help="List discovered configs and expected outcomes, then exit")
    parser.add_argument(
        "--require-tlc",
        action="store_true",
        help="Fail non-zero if java or tla2tools.jar is missing (for CI enforcement)",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON summary")
    args = parser.parse_args(argv)

    tla_dir = pathlib.Path(args.tla_dir).expanduser().resolve()
    configs = discover_configs(tla_dir)

    if args.list:
        if args.json:
            print(json.dumps(
                {
                    "ok": True,
                    "configs": [
                        {"config": c["config_rel"], "tla": c["tla_rel"], "expected": c["expected"]}
                        for c in configs
                    ],
                },
                indent=2,
            ))
        else:
            for c in configs:
                print(f"{c['config_rel']} -> {c['tla_rel']} (expect: {c['expected'].upper()})")
        return 0

    if not configs:
        msg = f"No *_Fixed.cfg or *_Buggy*.cfg files found under {tla_dir}"
        if args.json:
            print(json.dumps({"ok": False, "error": msg}, indent=2))
        else:
            print(msg, file=sys.stderr)
        return 1

    java_bin = find_java()
    jar_path = find_tla2tools_jar(args.jar)

    if java_bin is None or jar_path is None:
        missing = []
        if java_bin is None:
            missing.append("java runtime")
        if jar_path is None:
            missing.append("tla2tools.jar")
        reason = f"TLC skipped: missing {', '.join(missing)}. {_install_hint()}"
        if args.require_tlc:
            if args.json:
                print(json.dumps({"ok": False, "skipped": False, "error": reason}, indent=2))
            else:
                print(f"ERROR: {reason}", file=sys.stderr)
            return 2
        if args.json:
            print(json.dumps({"ok": True, "skipped": True, "reason": reason, "results": []}, indent=2))
        else:
            print(reason)
        return 0

    results = [
        run_single_config(
            entry,
            java_bin=java_bin,
            jar_path=jar_path,
            workers=str(args.workers),
            timeout_seconds=args.timeout,
        )
        for entry in configs
    ]
    all_ok = all(r["ok"] for r in results)

    if args.json:
        print(json.dumps({"ok": all_ok, "skipped": False, "jar": str(jar_path), "results": results}, indent=2))
    else:
        print(f"TLC runner using {jar_path} ({len(results)} configs):")
        for r in results:
            tag = "PASS" if r["ok"] else "FAIL"
            states = f", {r['distinct_states']} states" if r.get("distinct_states") is not None else ""
            print(f"  [{tag}] {r['config']} (expect={r['expected'].upper()}): {r['reason']} [{r['duration_s']}s{states}]")
            if not r["ok"] and r.get("output_tail"):
                print(r["output_tail"], file=sys.stderr)
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
