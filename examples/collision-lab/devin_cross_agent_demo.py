#!/usr/bin/env python3
"""Reproducible Devin Cloud + Claude Code + Antigravity zero-collision EOS demo.

Runs completely offline in a disposable temporary Git repository (with a bare
remote + two cloned checkouts) using only the Python 3.9+ standard library,
PyYAML, and EOS's ``framework/`` modules — zero API keys or network required.

Demonstrates:
1. ``devin-cloud`` sandbox hint detection (informational only; bare-metal
   ``detect_sandbox_environment()`` stays non-bypassable).
2. Disjoint parallel card claims across ``antigravity-coord``,
   ``claude-code-1``, and ``devin-cloud-1`` with distinct ``session_tool`` and
   ``owns_paths`` scopes.
3. Mechanical ``owns_paths`` overlap refusal when ``devin-cloud-1`` attempts to
   claim a card touching a file already owned by ``claude-code-1``.
4. Monotonic ``claim_epoch`` fencing (stale-epoch release refused fail-closed).
5. Cross-session board messages, presence visibility, and multi-VM Git-ref
   board sync (``refs/eos/users/<handle>``) between the primary checkout and an
   isolated Devin Cloud VM clone.
6. Tamper-evident SHA-256 ``epic.py verify`` receipts, clean release,
   checkpoint, and ``scan_repo_stale_evidence`` validation.

Usage:
    python3 examples/collision-lab/devin_cross_agent_demo.py --json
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
SCRIPTS_DIR = REPO_ROOT / "scripts"
for _p in (FRAMEWORK_DIR, SCRIPTS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_sandbox  # noqa: E402
import cns_trust  # noqa: E402
import epic  # noqa: E402
import install as install_mod  # noqa: E402
import streams  # noqa: E402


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


def _reset_caches() -> None:
    cns_config._CONFIG = None
    cns_board.clear_caches()
    epic.clear_path_caches()


def _setup_demo_topology(tmp_root: Path) -> tuple[Path, Path, Path]:
    """Create a bare remote, primary repo checkout, and isolated Devin VM clone."""
    bare = tmp_root / "remote.git"
    bare.mkdir(parents=True, exist_ok=True)
    _git(bare, "init", "--bare", "-b", "main")

    primary = tmp_root / "primary_checkout"
    _git(tmp_root, "clone", str(bare), str(primary))
    _git(primary, "config", "user.name", "Alice Coordinator")
    _git(primary, "config", "user.email", "alice@example.com")

    install_mod.install(primary)

    (primary / "app").mkdir(parents=True, exist_ok=True)
    (primary / "tests").mkdir(parents=True, exist_ok=True)
    (primary / "app" / "__init__.py").write_text("", encoding="utf-8")
    (primary / "app" / "api.py").write_text(
        "def health_status() -> dict[str, str]:\n    return {'status': 'ok'}\n",
        encoding="utf-8",
    )
    (primary / "app" / "auth.py").write_text(
        "def is_token_valid(ttl_seconds: int) -> bool:\n    return ttl_seconds > 0\n",
        encoding="utf-8",
    )
    (primary / "app" / "billing.py").write_text(
        "def round_cents(amount: float) -> int:\n    return int(round(amount * 100))\n",
        encoding="utf-8",
    )
    (primary / "tests" / "test_demo_app.py").write_text(
        "import unittest\n"
        "from app.api import health_status\n"
        "from app.auth import is_token_valid\n"
        "from app.billing import round_cents\n\n"
        "class DemoAppTests(unittest.TestCase):\n"
        "    def test_health(self):\n"
        "        self.assertEqual(health_status()['status'], 'ok')\n"
        "    def test_auth(self):\n"
        "        self.assertTrue(is_token_valid(30))\n"
        "        self.assertFalse(is_token_valid(0))\n"
        "    def test_billing(self):\n"
        "        self.assertEqual(round_cents(12.34), 1234)\n\n"
        "if __name__ == '__main__':\n"
        "    unittest.main()\n",
        encoding="utf-8",
    )

    cfg_text = "\n".join([
        "repo_id: devin-cross-agent-demo",
        "approval_authority: Alice Coordinator",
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
        "team:",
        "  mode: multi_user",
        "  leader: alice",
        "  messaging_policy: all_authorized",
        "  require_signed_board: false",
        "  members:",
        "    - uid: u-alice",
        "      handle: alice",
        "      role: leader",
        "      git_emails: [alice@example.com]",
        "    - uid: u-claude",
        "      handle: claude-dev",
        "      role: member",
        "      git_emails: [claude@example.com]",
        "    - uid: u-devin",
        "      handle: devin-bot",
        "      role: member",
        "      git_emails: [devin@example.com]",
        "streams:",
        "  - id: epics",
        "    title: Demo Epics",
        "    kind: epics_dir",
        "    path: specs",
        "    category: epics",
        "",
    ])
    (primary / "cns" / "cns_repo_config.yaml").write_text(cfg_text, encoding="utf-8")
    (primary / ".gitignore").write_text(
        ".cns-board/\n.cns-local/\n.cns-site/\n.cns-chat/\n**/.cns.lock\ncns/cns_local_streams.yaml\n.eos-board/\n.eos-local/\n.eos-site/\n.eos-chat/\n**/.eos.lock\neos/cns_local_streams.yaml\n",
        encoding="utf-8",
    )

    ep_dir = primary / "specs" / "EPIC_001_DEV"
    epic.init_epic(ep_dir, "EPIC_001_DEV", "Devin + Claude + Antigravity Demo", light=False, scope="Cross-agent coordination demo.")
    ep = epic.load_epic(ep_dir)

    cards_spec = [
        ("S1-01", "Harden /health endpoint response", "S1", ["app/api.py"], 1000),
        ("S1-02", "Validate JWT expiry edge cases", "S1", ["app/auth.py"], 2000),
        ("S1-03", "Add invoice rounding helper", "S1", ["app/billing.py"], 3000),
        ("S2-01", "Refactor auth session cache (overlaps S1-02)", "S2", ["app/auth.py"], 4000),
    ]
    for cid, title, stage, owns, prio in cards_spec:
        epic.new_card(
            ep,
            cid,
            title,
            stage,
            scope=f"Demo task {cid}: {title}.",
            status="todo",
            owns_paths=owns,
            created_by="alice",
        )
        epic.set_card_priority(ep, cid, prio)
    epic.run_checkpoint(ep)

    _git(primary, "add", ".")
    _git(primary, "commit", "-m", "chore: seed Devin cross-agent demo repo")
    _git(primary, "push", "-u", "origin", "main")

    devin_vm = tmp_root / "devin_cloud_vm"
    _git(tmp_root, "clone", str(bare), str(devin_vm))
    _git(devin_vm, "config", "user.name", "Devin Cloud")
    _git(devin_vm, "config", "user.email", "devin@example.com")

    return bare, primary, devin_vm


def run_demo() -> dict[str, Any]:
    """Execute the end-to-end Devin Cloud + Claude Code + Antigravity demo."""
    t_start = time.monotonic()
    violations: list[str] = []

    with tempfile.TemporaryDirectory(prefix="cns_devin_demo_") as td:
        tmp_root = Path(td)
        old_home = os.environ.get("HOME")
        old_devin_sid = os.environ.get("DEVIN_SESSION_ID")
        old_devin_env = os.environ.get("DEVIN_ENV")
        demo_home = tmp_root / "_demo_home"
        demo_home.mkdir(parents=True, exist_ok=True)
        os.environ["HOME"] = str(demo_home)
        os.environ["DEVIN_SESSION_ID"] = "devin-sess-demo-001"
        os.environ["DEVIN_ENV"] = "cloud"

        try:
            _reset_caches()
            bare, primary, devin_vm = _setup_demo_topology(tmp_root)
            ep_primary = epic.load_epic(primary / "specs" / "EPIC_001_DEV")

            # 1. Verify devin-cloud hint behavior & non-bypassable bare-metal anti-spoofing
            container_hints = cns_sandbox._detect_cloud_agent_hints(True)
            bare_metal_hints = cns_sandbox._detect_cloud_agent_hints(False)
            if "devin-cloud" not in container_hints:
                violations.append(f"Expected 'devin-cloud' in container hints, got {container_hints}")
            if bare_metal_hints:
                violations.append(f"Expected empty bare-metal hints when unsandboxed, got {bare_metal_hints}")

            # Ensure leader local trust policy allows running offline in this temp repo
            cns_trust.update_local_trust_policy(primary, joined_multi_user=False, require_sandbox=False)
            cns_trust.update_local_trust_policy(devin_vm, joined_multi_user=False, require_sandbox=False)

            # 2. Disjoint parallel claims across Antigravity, Claude Code, and Devin Cloud
            claims_plan = [
                ("S1-01", "antigravity-coord", "antigravity", "agy-sess-001", ["app/api.py"]),
                ("S1-02", "claude-code-1", "claude-code", "claude-sess-001", ["app/auth.py"]),
                ("S1-03", "devin-cloud-1", "devin", "devin-sess-demo-001", ["app/billing.py"]),
            ]
            claimed_epochs: dict[str, int] = {}
            for cid, agent, tool, sid, owns in claims_plan:
                epic.claim_card(
                    ep_primary,
                    cid,
                    agent=agent,
                    session_tool=tool,
                    session_id=sid,
                    owns_paths=owns,
                    note=f"Claimed by {agent} ({tool})",
                    accept_remote_card=True,
                    ack_precedence="demo_parallel_wave",
                )
                cards_now, _ = epic.load_cards(ep_primary)
                epoch = epic.card_claim_epoch(cards_now[cid])
                claimed_epochs[cid] = epoch
                if epoch < 1:
                    violations.append(f"Expected claim_epoch >= 1 for {cid}, got {epoch}")

            # Verify presence shows all 3 active sessions and distinct tools
            presence_rows = cns_board.list_presence(primary)
            active_agents = {str(r.get("agent")): str(r.get("tool") or "") for r in presence_rows if r.get("status") == "active"}
            for _cid, agent, tool, _sid, _owns in claims_plan:
                if agent not in active_agents:
                    violations.append(f"Active agent {agent!r} missing from presence.json")
                elif active_agents[agent] != tool:
                    violations.append(f"Presence tool mismatch for {agent}: {active_agents[agent]!r} != {tool!r}")

            # 3. Mechanical owns_paths overlap refusal: Devin tries S2-01 (app/auth.py held by claude-code-1)
            overlap_refused = False
            overlap_reason = ""
            try:
                epic.claim_card(
                    ep_primary,
                    "S2-01",
                    agent="devin-cloud-1",
                    session_tool="devin",
                    session_id="devin-sess-demo-001",
                    owns_paths=["app/auth.py"],
                    note="Attempt overlapping claim",
                    accept_remote_card=True,
                    ack_precedence="demo_overlap_probe",
                )
                violations.append("Devin claim on overlapping S2-01 succeeded unexpectedly!")
            except epic.CardClaimedError as exc:
                overlap_refused = True
                overlap_reason = str(exc)

            # 4. Monotonic claim_epoch fencing: stale epoch release must fail closed
            stale_epoch_fenced = False
            try:
                epic.release_card(
                    ep_primary,
                    "S1-03",
                    status="done",
                    agent="devin-cloud-1",
                    note="Stale epoch attempt",
                    expected_claim_epoch=claimed_epochs["S1-03"] + 99,
                    session_id="devin-sess-demo-001",
                )
                violations.append("Stale claim_epoch release succeeded unexpectedly!")
            except epic.StaleClaimEpochError:
                stale_epoch_fenced = True

            # 5. Cross-session board messages & multi-VM Git-ref sync (primary <-> devin_vm)
            _reset_caches()
            handoff_msg = cns_board.post_message(
                primary,
                from_agent="antigravity-coord",
                user="alice",
                to="@devin-cloud-1",
                kind="handoff",
                epic="EPIC_001_DEV",
                card="S1-01",
                paths=["app/api.py"],
                message="API health schema locked; proceed with billing rounding in S1-03.",
            )
            cns_board.post_message(
                primary,
                from_agent="claude-code-1",
                user="claude-dev",
                to="@all",
                kind="note",
                epic="EPIC_001_DEV",
                card="S1-02",
                paths=["app/auth.py"],
                message="Holding app/auth.py for token expiry validation.",
            )
            cns_board.sync_git_ref(primary, user_handle="alice", verify_signatures=False)
            _reset_caches()
            cns_board.sync_git_ref(primary, user_handle="claude-dev", verify_signatures=False)

            # Devin Cloud VM pulls board refs, verifies handoff receipt, replies, and pushes its shard
            _reset_caches()
            cns_board.sync_git_ref(devin_vm, user_handle="devin-bot", pull_only=True, verify_signatures=False)
            vm_msgs = cns_board.read_messages(devin_vm, limit=20)
            if not any(m.get("id") == handoff_msg.get("id") for m in vm_msgs):
                violations.append("Devin VM did not receive antigravity-coord handoff after refs/eos/users sync")

            reply_msg = cns_board.post_message(
                devin_vm,
                from_agent="devin-cloud-1",
                user="devin-bot",
                to="@antigravity-coord",
                kind="answer",
                reply_to=str(handoff_msg["id"]),
                epic="EPIC_001_DEV",
                card="S1-03",
                paths=["app/billing.py"],
                message="Acknowledged in Devin Cloud VM; implementing S1-03 on app/billing.py.",
            )
            cns_board.sync_git_ref(devin_vm, user_handle="devin-bot", verify_signatures=False)

            # Primary checkout syncs Devin's reply back
            _reset_caches()
            cns_board.sync_git_ref(primary, user_handle="alice", verify_signatures=False)
            primary_msgs = cns_board.read_messages(primary, limit=20)
            if not any(m.get("id") == reply_msg.get("id") for m in primary_msgs):
                violations.append("Primary checkout did not receive devin-cloud-1 reply after refs/eos/users sync")

            # Verify remote bare refs exist for all 3 users
            synced_refs: list[str] = []
            for handle in ("alice", "claude-dev", "devin-bot"):
                ref = f"refs/eos/users/{handle}"
                rev = _git(bare, "rev-parse", "--verify", ref, check=False)
                if rev.returncode != 0:
                    violations.append(f"Missing remote Git-ref shard {ref}")
                else:
                    synced_refs.append(ref)

            # 6. Tamper-evident SHA-256 verification receipts & clean release
            receipts: dict[str, dict[str, Any]] = {}
            for cid, agent, _tool, sid, _owns in claims_plan:
                vres = epic.run_card_verification(
                    ep_primary,
                    cid,
                    [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
                    agent=agent,
                )
                if vres.get("exit_code") != 0:
                    violations.append(f"Verification failed for {cid}: exit={vres.get('exit_code')}")
                sha = str(vres.get("sha256") or "")
                hex_part = sha.split(":", 1)[1] if sha.startswith("sha256:") else sha
                if len(hex_part) != 64 or any(c not in "0123456789abcdef" for c in hex_part.lower()):
                    violations.append(f"Invalid SHA-256 receipt digest for {cid}: {sha!r}")
                receipts[cid] = {
                    "agent": agent,
                    "receipt_path": vres.get("receipt_path"),
                    "sha256": sha,
                    "exit_code": vres.get("exit_code"),
                }
                epic.release_card(
                    ep_primary,
                    cid,
                    status="done",
                    agent=agent,
                    note=f"Verified by {agent} ({hex_part[:12]})",
                    expected_claim_epoch=claimed_epochs[cid],
                    session_id=sid,
                )

            cp_rc, _cp_lines = epic.run_checkpoint(ep_primary)
            if cp_rc != 0:
                violations.append(f"Checkpoint failed: rc={cp_rc}")
            val_rep = epic.validate(ep_primary)
            if val_rep.errors:
                violations.extend(f"Validation error: {e}" for e in val_rep.errors)

            stale_items = streams.scan_repo_stale_evidence(primary, epic_mod=epic)
            if stale_items:
                violations.append(f"Unexpected stale evidence items: {stale_items}")

            return {
                "ok": len(violations) == 0,
                "mode": "devin_cross_agent_demo",
                "agents": [
                    {"agent": agent, "tool": tool, "card": cid, "owns_paths": owns, "claim_epoch": claimed_epochs[cid]}
                    for cid, agent, tool, _sid, owns in claims_plan
                ],
                "devin_cloud_hints": {
                    "containerized": container_hints,
                    "bare_metal_unsandboxed": bare_metal_hints,
                },
                "overlap_refusal": {
                    "verified": overlap_refused,
                    "attempted_card": "S2-01",
                    "conflicting_path": "app/auth.py",
                    "reason": overlap_reason,
                },
                "claim_epoch_fencing": {
                    "verified": stale_epoch_fenced,
                    "held_epochs": claimed_epochs,
                },
                "presence_tools": active_agents,
                "synced_user_refs": synced_refs,
                "receipts": receipts,
                "stale_evidence_count": len(stale_items),
                "invariant_violations": violations,
                "elapsed_seconds": round(time.monotonic() - t_start, 3),
            }
        finally:
            if old_home is None:
                os.environ.pop("HOME", None)
            else:
                os.environ["HOME"] = old_home
            if old_devin_sid is None:
                os.environ.pop("DEVIN_SESSION_ID", None)
            else:
                os.environ["DEVIN_SESSION_ID"] = old_devin_sid
            if old_devin_env is None:
                os.environ.pop("DEVIN_ENV", None)
            else:
                os.environ["DEVIN_ENV"] = old_devin_env
            _reset_caches()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the offline Devin Cloud + Claude Code + Antigravity zero-collision EOS demo."
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON summary")
    args = parser.parse_args(argv)

    res = run_demo()
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(
            f"EOS Devin Cross-Agent Demo ({len(res['agents'])} agents, "
            f"{len(res['synced_user_refs'])} Git-ref shards, {res['elapsed_seconds']}s):"
        )
        print(f"  devin-cloud hints: container={res['devin_cloud_hints']['containerized']} | bare_metal={res['devin_cloud_hints']['bare_metal_unsandboxed']}")
        print(f"  overlap refusal:   {res['overlap_refusal']['verified']} ({res['overlap_refusal']['attempted_card']} on {res['overlap_refusal']['conflicting_path']})")
        print(f"  epoch fencing:     {res['claim_epoch_fencing']['verified']} ({res['claim_epoch_fencing']['held_epochs']})")
        print(f"  receipts verified: {len(res['receipts'])} SHA-256 logs, stale={res['stale_evidence_count']}")
        if res["invariant_violations"]:
            print("VIOLATIONS:", file=sys.stderr)
            for v in res["invariant_violations"]:
                print(f"  - {v}", file=sys.stderr)
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
