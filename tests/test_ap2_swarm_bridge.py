"""Tests for EPIC_045_AP2 S2-04: 1,600-State Control-Loop Authority Gate, TLA+ Bridge & Antigravity /swarm Wave Supervisor."""

from __future__ import annotations

import ast
import io
import itertools
import json
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
MODULES_AP = ROOT / "modules" / "autopilot"
SCRIPTS = ROOT / "scripts"
TLA_DIR = ROOT / "formal" / "tla"

for _p in (FRAMEWORK, MODULES_AP, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import autopilot as autopilot_mod  # noqa: E402
import cns_autopilot_kernel  # noqa: E402
import cns_board  # noqa: E402
import cns_control_loops as cl  # noqa: E402
import epic as epic_mod  # noqa: E402
import run_tlc  # noqa: E402
import swarm_bridge  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("CNS_MASTER_POLICY_PATH", str(tmp_path / "nonexistent_master_policy.yaml"))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "isolated_cns_home"))
    monkeypatch.delenv("ANTIGRAVITY_LS_ADDRESS", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CSRF_TOKEN", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CONVERSATION_ID", raising=False)


def _init_repo_with_epics(
    tmp_path: Path,
    epic_cards: dict[str, tuple[str, ...]] | None = None,
) -> tuple[Path, dict[str, epic_mod.Epic]]:
    repo = tmp_path / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo, check=True)
    (repo / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    (repo / ".gitignore").write_text(".cns-local/\n.eos-local/\n.cns-board/\n.eos-board/\n", encoding="utf-8")
    local_dir = repo / ".cns-local"
    local_dir.mkdir(parents=True, exist_ok=True)
    (local_dir / "autopilot_state.json").write_text(json.dumps({"enabled": True}), encoding="utf-8")
    (repo / "cns").mkdir(parents=True, exist_ok=True)
    (repo / "cns" / "cns_repo_config.yaml").write_text(
        "schema_version: 1\nmodules:\n  enabled:\n    - autopilot\nautopilot:\n  enabled: true\n  budget_cap_usd: 25.0\n",
        encoding="utf-8",
    )

    spec_map = epic_cards or {"EPIC_001_A": ("S1-01", "S1-02"), "EPIC_002_B": ("S1-01",)}
    epics_out: dict[str, epic_mod.Epic] = {}
    for ep_name, cids in spec_map.items():
        ep_dir = repo / "specs" / ep_name
        cns_dir = ep_dir / "_cns"
        (cns_dir / "work").mkdir(parents=True, exist_ok=True)
        (cns_dir / "EPIC.md").write_text(
            f"---\nid: {ep_name}\ntitle: {ep_name}\nstatus: active\n---\n",
            encoding="utf-8",
        )
        for idx, cid in enumerate(cids, start=1):
            (cns_dir / "work" / f"{cid}.md").write_text(
                (
                    f"---\nid: {cid}\ntitle: Card {cid}\nkind: task\nseverity: P1\n"
                    f"stage: S1\nstatus: todo\nowns_paths: [\"src/{ep_name.lower()}_{idx}.py\"]\n"
                    f"depends_on: []\ncreated: 2026-12-13\nupdated: 2026-12-13\n---\n\n"
                    f"# {cid}\n\n## History\n\n- 2026-12-13 — created.\n"
                ),
                encoding="utf-8",
            )
        epics_out[ep_name] = epic_mod.load_epic(ep_dir)

    cns_board.board_dir(repo)
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)
    return repo, epics_out


# ---------------------------------------------------------------------------
# 1. Exhaustive 1,600-State Control-Loop Authority Gate Tests
# ---------------------------------------------------------------------------


def test_control_loop_authority_gate_exhaustive_1600_states() -> None:
    states = list(
        itertools.product(
            cl.TOPOLOGIES,
            cl.CONTROL_ACTORS,
            (False, True),
            (False, True),
            (False, True),
            (False, True),
            (False, True),
            (False, True),
        )
    )
    assert len(states) == 1600

    seen_decisions: set[str] = set()
    for topo, actor, quarantined, post_verify, cyclic, watcher, target_has_swarm, ap_supervises in states:
        dec = cl.evaluate_control_loop_authority_gate(
            topo,
            actor,
            quarantined,
            post_verify,
            cyclic,
            watcher,
            target_has_active_swarm=target_has_swarm,
            autopilot_supervises_target=ap_supervises,
        )
        assert dec in cl.AUTHORITY_DECISIONS
        assert dec == cl.evaluate_control_loop_authority_gate(
            topo,
            actor,
            quarantined,
            post_verify,
            cyclic,
            watcher,
            target_has_swarm,
            ap_supervises,
        )
        seen_decisions.add(dec)

        # Invariant 1: unsupervised active swarm ALWAYS blocks autopilot across ALL topologies
        if actor == "autopilot" and target_has_swarm and not ap_supervises:
            assert dec not in ("allow_dispatch", "allow_human_override")
            if not cyclic and not quarantined:
                assert dec == "deny_non_authoritative_actor"

        # Invariant 2: multi_swarm + autopilot allows iff ap_supervises=True (when clear)
        if topo == "multi_swarm" and actor == "autopilot" and not cyclic and not quarantined:
            if not ap_supervises:
                assert dec == "deny_non_authoritative_actor"
            elif watcher and not post_verify:
                assert dec == "allow_dispatch"

    assert seen_decisions == set(cl.AUTHORITY_DECISIONS)


def test_single_owner_authority_per_scope_1600_states() -> None:
    non_human = [a for a in cl.CONTROL_ACTORS if a != "human"]
    for topo in cl.TOPOLOGIES:
        for target_has_swarm, ap_supervises in itertools.product((False, True), (False, True)):
            for q, pv, cyc, w in itertools.product((False, True), repeat=4):
                winners = [
                    actor
                    for actor in non_human
                    if cl.evaluate_control_loop_authority_gate(
                        topo,
                        actor,
                        q,
                        pv,
                        cyc,
                        w,
                        target_has_active_swarm=target_has_swarm,
                        autopilot_supervises_target=ap_supervises,
                    )
                    == "allow_dispatch"
                ]
                assert len(winners) <= 1, (topo, target_has_swarm, ap_supervises, winners)
            # In multi_swarm with ap_supervises=True, swarm_coordinator and autopilot cannot co-dispatch
            if topo == "multi_swarm" and ap_supervises:
                assert (
                    cl.evaluate_control_loop_authority_gate(
                        topo, "autopilot", False, False, False, True, target_has_swarm, True
                    )
                    == "allow_dispatch"
                )
                assert (
                    cl.evaluate_control_loop_authority_gate(
                        topo, "swarm_coordinator", False, False, False, True, target_has_swarm, True
                    )
                    == "deny_non_authoritative_actor"
                )


def test_autopilot_dispatch_gate_forwards_swarm_supervision_booleans() -> None:
    # 1-swarm autopilot_reflex with unsupervised swarm on target -> DENIED
    ok_blocked, reason_blocked = cns_autopilot_kernel.evaluate_autopilot_dispatch_gate(
        True,
        False,
        False,
        True,
        True,
        True,
        True,
        True,
        topology="autopilot_reflex",
        actor="autopilot",
        target_has_active_swarm=True,
        autopilot_supervises_target=False,
    )
    assert ok_blocked is False
    assert reason_blocked == "deny_control_loop:deny_non_authoritative_actor"

    # multi_swarm with autopilot_supervises_target=True -> ALLOWED
    ok_sup, reason_sup = cns_autopilot_kernel.evaluate_autopilot_dispatch_gate(
        True,
        False,
        False,
        True,
        True,
        True,
        True,
        True,
        topology="multi_swarm",
        actor="autopilot",
        target_has_active_swarm=True,
        autopilot_supervises_target=True,
    )
    assert ok_sup is True and reason_sup == "allow_dispatch"


# ---------------------------------------------------------------------------
# 2. Presence Probing & Epic-Scoped Swarm vs. Disjoint Epic Dispatch
# ---------------------------------------------------------------------------


def test_unsupervised_1_swarm_blocks_same_epic_but_allows_disjoint_epic(tmp_path: Path) -> None:
    repo, epics = _init_repo_with_epics(tmp_path, {"EPIC_001_A": ("S1-01",), "EPIC_002_B": ("S1-01",)})

    # Single manual /swarm on EPIC_001_A (swarm_count == 1 -> topology == autopilot_reflex)
    cns_board.record_presence(
        repo,
        agent="manual-coord-a",
        role="coordinator",
        epic="EPIC_001_A",
        status="active",
        session_id="manual-sess-a",
    )

    topo_a = cl.detect_active_topology(repo, autopilot_enabled=True, target_epic="EPIC_001_A")
    assert topo_a["topology"] == "autopilot_reflex"
    assert topo_a["swarm_count"] == 1
    assert topo_a["target_has_active_swarm"] is True
    assert topo_a["autopilot_supervises_target"] is False

    # Same epic MUST be blocked even when swarm_count == 1!
    blocked_a = autopilot_mod.dispatch_epic(repo, epic_path=epics["EPIC_001_A"].root, dry_run=True)
    assert blocked_a["ok"] is False
    assert blocked_a["gate_allowed"] is False
    assert blocked_a["gate_reason"] == "deny_control_loop:deny_non_authoritative_actor"

    # Disjoint EPIC_002_B MUST succeed!
    ok_b = autopilot_mod.dispatch_epic(repo, epic_path=epics["EPIC_002_B"].root, dry_run=True)
    assert ok_b["ok"] is True
    assert ok_b["gate_allowed"] is True
    assert ok_b["dispatched"][0]["epic_id"] == "EPIC_002_B"

    # Add a second manual /swarm on EPIC_003_C -> topology flips to multi_swarm, disjoint EPIC_002_B STILL succeeds!
    cns_board.record_presence(
        repo,
        agent="manual-coord-c",
        role="coordinator",
        epic="EPIC_003_C",
        status="active",
        session_id="manual-sess-c",
    )
    ok_b_multi = autopilot_mod.dispatch_epic(repo, epic_path=epics["EPIC_002_B"].root, dry_run=True)
    assert ok_b_multi["control_loop_topology"] == "multi_swarm"
    assert ok_b_multi["ok"] is True
    assert ok_b_multi["gate_allowed"] is True


def test_supervised_presence_allows_same_epic_while_spoofed_without_run_id_blocks(tmp_path: Path) -> None:
    repo, epics = _init_repo_with_epics(tmp_path, {"EPIC_001_A": ("S1-01",), "EPIC_003_C": ("S1-01",)})

    # Manual /swarm on EPIC_003_C + Autopilot-supervised /swarm on EPIC_001_A (multi_swarm!)
    cns_board.record_presence(
        repo,
        agent="manual-coord-c",
        role="coordinator",
        epic="EPIC_003_C",
        status="active",
        session_id="manual-sess-c",
    )
    swarm_bridge.register_supervised_swarm_presence(
        repo,
        supervisor_agent="ap-sup-a",
        supervisor_run_id="sup-run-001",
        epic_id="EPIC_001_A",
        wave_card_ids=("S1-01",),
        max_workers=2,
        status="active",
    )

    topo_a = cl.detect_active_topology(repo, autopilot_enabled=True, target_epic="EPIC_001_A")
    assert topo_a["topology"] == "multi_swarm"
    assert topo_a["target_has_active_swarm"] is True
    assert topo_a["autopilot_supervises_target"] is True

    ok_a = autopilot_mod.dispatch_epic(repo, epic_path=epics["EPIC_001_A"].root, dry_run=True)
    assert ok_a["ok"] is True
    assert ok_a["gate_allowed"] is True
    assert ok_a["autopilot_supervises_target"] is True

    # If a coordinator row claims managed_by_autopilot=True WITHOUT supervisor_run_id on EPIC_003_C,
    # it MUST fail closed as unsupervised!
    cns_board.record_presence(
        repo,
        agent="spoof-coord",
        role="coordinator",
        epic="EPIC_003_C",
        status="active",
        managed_by_autopilot=True,
        session_id="spoof-sess",
    )
    blocked_c = autopilot_mod.dispatch_epic(repo, epic_path=epics["EPIC_003_C"].root, dry_run=True)
    assert blocked_c["ok"] is False
    assert blocked_c["gate_allowed"] is False


# ---------------------------------------------------------------------------
# 3. Zero-Network AST Check & Loopback Validation
# ---------------------------------------------------------------------------


def test_zero_network_ast_and_no_legacy_eos_tokens() -> None:
    banned_net = {"urllib", "http", "socket", "requests", "httpx", "aiohttp", "subprocess"}
    for path in (MODULES_AP / "swarm_bridge.py", FRAMEWORK / "cns_control_loops.py"):
        src = path.read_text(encoding="utf-8")
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] not in banned_net, f"{path}:{node.lineno} imports {alias.name}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".")[0] not in banned_net, f"{path}:{node.lineno} imports {node.module}"
    assert "eos_" not in (MODULES_AP / "swarm_bridge.py").read_text(encoding="utf-8")


def test_antigravity_loopback_validation_and_real_http_probe(monkeypatch: pytest.MonkeyPatch) -> None:
    # Non-loopback host MUST be rejected fail-closed
    assert (
        cl.resolve_antigravity_ls_config(
            ls_address="evil.example.com:8080",
            csrf_token="tok",
            conversation_id="cid-1",
        )
        is None
    )
    assert (
        cl.resolve_antigravity_ls_config(
            ls_address="169.254.169.254:80",
            csrf_token="tok",
            conversation_id="cid-1",
        )
        is None
    )

    seen_requests: list[tuple[str, dict[str, str], dict[str, Any]]] = []

    class _FakeHttpResp:
        def __init__(self, body_bytes: bytes) -> None:
            self._bio = io.BytesIO(body_bytes)
            self.status = 200

        def read(self, n: int = -1) -> bytes:
            return self._bio.read(n)

        def __enter__(self) -> _FakeHttpResp:
            return self

        def __exit__(self, *args: Any) -> None:
            return None

    def _fake_urlopen(req: urllib.request.Request, timeout: int = 5) -> _FakeHttpResp:
        hdrs = {k.lower(): v for k, v in req.header_items()}
        body = json.loads((req.data or b"{}").decode("utf-8"))
        seen_requests.append((req.full_url, hdrs, body))
        payload = json.dumps({"ok": True, "results": [{"card_id": "S1-01", "ok": True}]}).encode("utf-8")
        return _FakeHttpResp(payload)

    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)
    probe = cl.probe_antigravity_conversation_service(
        ls_address="127.0.0.1:43123",
        csrf_token="csrf-secret-123",
        conversation_id="conv-abc",
    )
    assert probe["available"] is True
    assert probe["http_status"] == 200
    assert seen_requests[0][0] == "http://127.0.0.1:43123/product.v1.ConversationService/GetConversation"
    assert seen_requests[0][1].get("x-antigravity-csrf-token") == "csrf-secret-123"
    assert seen_requests[0][1].get("connect-protocol-version") == "1"
    assert seen_requests[0][2]["conversationId"] == "conv-abc"


# ---------------------------------------------------------------------------
# 4. AntigravitySwarmBridge Execution, Fallback, Kill-Switch & Post-Verify
# ---------------------------------------------------------------------------


def test_swarm_bridge_happy_path_presence_and_max_workers_cap(tmp_path: Path) -> None:
    repo, _epics = _init_repo_with_epics(tmp_path, {"EPIC_001_A": ("S1-01", "S1-02", "S1-03")})
    observed_presence_during_wave: list[dict[str, Any]] = []
    adapter_calls: list[dict[str, Any]] = []

    def _mock_adapter(req: dict[str, Any]) -> dict[str, Any]:
        adapter_calls.append(dict(req))
        if req.get("action") == "probe":
            return {"available": True, "reason": "mock_reachable"}
        if req.get("action") == "start_wave":
            observed_presence_during_wave.extend(cns_board.list_presence(repo, include_inactive=False))
            return {
                "ok": True,
                "results": [{"card_id": cid, "ok": True} for cid in req["card_ids"]],
            }
        return {"ok": True}

    jobs = [
        {"epic_id": "EPIC_001_A", "card_id": "S1-01", "owns_paths": ["src/a1.py"]},
        {"epic_id": "EPIC_001_A", "card_id": "S1-02", "owns_paths": ["src/a2.py"]},
        {"epic_id": "EPIC_001_A", "card_id": "S1-03", "owns_paths": ["src/a3.py"]},
    ]
    res = swarm_bridge.run_supervised_swarm_wave(
        repo,
        jobs,
        worker_fn=lambda j: {"card_id": j["card_id"], "ok": True},
        epic_id="EPIC_001_A",
        supervisor_run_id="sup-happy-01",
        max_workers=2,
        conversation_service_adapter=_mock_adapter,
    )
    assert res["ok"] is True
    assert res["bridge_mode"] == "antigravity_swarm"
    assert res["supervisor_run_id"] == "sup-happy-01"
    assert res["managed_by_autopilot"] is True
    assert res["supervised_by_autopilot"] is True
    assert res["wave_card_ids"] == ["S1-01", "S1-02"]  # Strictly capped at max_workers=2
    assert len(res["results"]) == 2

    # During wave execution, presence had role=autopilot + managed_by_autopilot + supervisor_run_id
    assert any(
        p.get("role") == "autopilot"
        and p.get("managed_by_autopilot") is True
        and p.get("supervisor_run_id") == "sup-happy-01"
        and p.get("supervised_by_autopilot") is True
        for p in observed_presence_during_wave
    )
    # After wave completion, presence is cleanly released
    assert cns_board.list_presence(repo, include_inactive=False) == []


def test_swarm_bridge_fallback_threadpool_when_conversation_service_unavailable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, epics = _init_repo_with_epics(tmp_path, {"EPIC_001_A": ("S1-01", "S1-02"), "EPIC_002_B": ("S1-01",)})
    executed: list[str] = []

    def _worker(job: dict[str, Any]) -> dict[str, Any]:
        executed.append(job["card_id"])
        return {"card_id": job["card_id"], "ok": True}

    res = swarm_bridge.run_supervised_swarm_wave(
        repo,
        [{"epic_id": "EPIC_001_A", "card_id": "S1-01"}, {"epic_id": "EPIC_001_A", "card_id": "S1-02"}],
        worker_fn=_worker,
        epic_id="EPIC_001_A",
        max_workers=2,
    )
    assert res["ok"] is True
    assert res["bridge_mode"] == "fallback_threadpool"
    assert res["fallback_reason"] == "antigravity_env_unavailable"
    assert sorted(executed) == ["S1-01", "S1-02"]

    # Also test end-to-end autopilot.dispatch_epic(runner_name="antigravity-swarm") dry-run
    res_ap = autopilot_mod.dispatch_epic(
        repo,
        epic_path=epics["EPIC_001_A"].root,
        runner_name="antigravity-swarm",
        dry_run=True,
    )
    assert res_ap["ok"] is True
    assert res_ap["gate_allowed"] is True

    # End-to-end non-dry-run dispatch_epic with use_antigravity_swarm=True + file-writing mock runner falls back cleanly to ThreadPoolExecutor
    import runners as runners_mod

    orig_resolve = runners_mod.resolve_runner

    def _resolve_with_writer(name: str, repo_root: Path | str | None = None) -> runners_mod.RunnerSpec:
        if name == "mock-writer":
            return runners_mod.RunnerSpec(
                name="mock",
                command=(
                    sys.executable,
                    "-c",
                    (
                        "from pathlib import Path; import sys; p = sys.stdin.read(); "
                        "Path('src').mkdir(exist_ok=True); "
                        "f = 'src/epic_001_a_1.py' if 'S1-01' in p else 'src/epic_001_a_2.py'; "
                        "Path(f).write_text('x = 1\\n'); print('ok')"
                    ),
                ),
                prompt_mode="stdin",
                timeout_seconds=30.0,
                source="builtin",
            )
        return orig_resolve(name, repo_root=repo_root)

    monkeypatch.setattr(runners_mod, "resolve_runner", _resolve_with_writer)
    res_exec = autopilot_mod.dispatch_epic(
        repo,
        epic_path=epics["EPIC_001_A"].root,
        runner_name="mock-writer",
        profile_name="engineer",
        max_workers=2,
        dry_run=False,
        use_worktree=True,
        use_antigravity_swarm=True,
        verify_cmd=[sys.executable, "-c", "print('verified')"],
        cross_model_verifier=lambda _ctx: {"passed": True, "reason": "ok"},
    )
    assert res_exec["ok"] is True
    assert res_exec["swarm_bridge"]["bridge_mode"] == "fallback_threadpool"
    assert res_exec["swarm_bridge"]["managed_by_autopilot"] is True
    assert res_exec["swarm_bridge"]["supervised_by_autopilot"] is True
    assert len(res_exec["dispatched"]) == 2

    # End-to-end dispatch_epic with runner_name="antigravity-swarm" and mocked ConversationService adapter
    def _ap_bridge_adapter(req: dict[str, Any]) -> dict[str, Any]:
        if req.get("action") == "probe":
            return {"available": True}
        if req.get("action") == "start_wave":
            return {"ok": True, "results": [{"card_id": cid, "ok": True} for cid in req["card_ids"]]}
        return {"ok": True}

    res_ag = autopilot_mod.dispatch_epic(
        repo,
        epic_path=epics["EPIC_002_B"].root,
        runner_name="antigravity-swarm",
        profile_name="engineer",
        dry_run=False,
        use_worktree=True,
        swarm_bridge_adapter=_ap_bridge_adapter,
    )
    assert res_ag["ok"] is True
    assert res_ag["swarm_bridge"]["bridge_mode"] == "antigravity_swarm"
    assert res_ag["swarm_bridge"]["wave_card_ids"] == ["S1-01"]


def test_swarm_bridge_kill_switch_and_post_verify_freeze_propagate_within_5s(tmp_path: Path) -> None:
    repo, _epics = _init_repo_with_epics(tmp_path, {"EPIC_001_A": ("S1-01", "S1-02")})

    # 1. Pre-flight post_verify freeze blocks wave before launch with queue_next_wave_hold
    cns_board.set_epic_phase(repo, "EPIC_001_A", phase="post_verify", post_verify=True, agent="verifier")
    pre_blocked = swarm_bridge.run_supervised_swarm_wave(
        repo,
        [{"epic_id": "EPIC_001_A", "card_id": "S1-01"}],
        worker_fn=lambda j: {"card_id": j["card_id"], "ok": True},
        epic_id="EPIC_001_A",
    )
    assert pre_blocked["ok"] is False
    assert pre_blocked["aborted"] is True
    assert pre_blocked["abort_reason"] == "queue_next_wave_hold"

    # Clear post_verify and test mid-wave kill-switch <= 5s abort in antigravity_swarm mode
    cns_board.set_epic_phase(repo, "EPIC_001_A", phase="active", post_verify=False, agent="verifier")
    aborts_seen: list[str] = []

    def _slow_swarm_adapter(req: dict[str, Any]) -> dict[str, Any]:
        if req.get("action") == "probe":
            return {"available": True}
        if req.get("action") == "start_wave":
            stop_ev: threading.Event = req["stop_event"]
            stop_ev.wait(timeout=10.0)
            return {"ok": False, "results": []}
        if req.get("action") == "abort_wave":
            aborts_seen.append(str(req.get("reason") or ""))
            return {"ok": True}
        return {"ok": True}

    def _trigger_ks_soon() -> None:
        time.sleep(0.15)
        cns_board.trigger_kill_switch(repo, actor="owner", reason="Emergency stop", terminate_processes=False)

    t_ks = threading.Thread(target=_trigger_ks_soon, daemon=True)
    t_ks.start()
    t0 = time.monotonic()
    ks_res = swarm_bridge.run_supervised_swarm_wave(
        repo,
        [{"epic_id": "EPIC_001_A", "card_id": "S1-01"}],
        worker_fn=lambda j: {"card_id": j["card_id"], "ok": True},
        epic_id="EPIC_001_A",
        poll_interval_seconds=0.05,
        abort_grace_seconds=2.0,
        conversation_service_adapter=_slow_swarm_adapter,
        on_abort=lambda r: aborts_seen.append(f"cb:{r}"),
    )
    elapsed = time.monotonic() - t0
    t_ks.join(timeout=2.0)
    assert ks_res["ok"] is False
    assert ks_res["aborted"] is True
    assert ks_res["abort_reason"] == "kill_switch_active"
    assert elapsed <= 5.0
    assert (ks_res["abort_elapsed_ms"] or 0.0) <= 5000.0
    assert "kill_switch_active" in aborts_seen
    assert "cb:kill_switch_active" in aborts_seen

    # 2. Clear kill-switch and test mid-wave post_verify freeze in fallback_threadpool mode
    cns_board.clear_kill_switch(repo, actor="owner", reason="Resume")
    cns_board.resume_board(repo, message="Resume", by="owner")

    worker_release = threading.Event()

    def _slow_worker(job: dict[str, Any]) -> dict[str, Any]:
        worker_release.wait(timeout=5.0)
        return {"card_id": job["card_id"], "ok": True}

    def _freeze_soon() -> None:
        time.sleep(0.15)
        cns_board.set_epic_phase(repo, "EPIC_001_A", phase="post_verify", post_verify=True, agent="verifier")

    t_pv = threading.Thread(target=_freeze_soon, daemon=True)
    t_pv.start()
    try:
        t1 = time.monotonic()
        pv_res = swarm_bridge.run_supervised_swarm_wave(
            repo,
            [{"epic_id": "EPIC_001_A", "card_id": "S1-01"}],
            worker_fn=_slow_worker,
            epic_id="EPIC_001_A",
            poll_interval_seconds=0.05,
            abort_grace_seconds=0.3,
        )
        pv_elapsed = time.monotonic() - t1
    finally:
        worker_release.set()
        t_pv.join(timeout=2.0)

    assert pv_res["ok"] is False
    assert pv_res["bridge_mode"] == "fallback_threadpool"
    assert pv_res["aborted"] is True
    assert pv_res["abort_reason"] == "queue_next_wave_hold"
    assert pv_elapsed <= 5.0


def test_tla_swarm_autopilot_bridge_registered_and_configured() -> None:
    assert "CnsSwarmAutopilotBridge" in run_tlc.KNOWN_TLA_MODULES
    assert (TLA_DIR / "CnsSwarmAutopilotBridge.tla").is_file()
    fixed_cfg = (TLA_DIR / "CnsSwarmAutopilotBridge_Fixed.cfg").read_text(encoding="utf-8")
    buggy_cfg = (TLA_DIR / "CnsSwarmAutopilotBridge_Buggy.cfg").read_text(encoding="utf-8")
    assert "AllowBuggyRace = FALSE" in fixed_cfg
    assert "AllowBuggyRace = TRUE" in buggy_cfg
    assert "InvSingleActiveOwnerPerEpic" in fixed_cfg
    assert "InvSupervisedSwarmObeysKillSwitch" in fixed_cfg


def test_swarm_bridge_adapter_ignoring_stop_event_aborts_within_5s_sla(tmp_path: Path) -> None:
    """P2-1 regression: stuck adapter ignoring stop_event must not block shutdown past <=5s SLA."""
    repo, _epics = _init_repo_with_epics(tmp_path, {"EPIC_001_A": ("S1-01",)})
    release_stuck = threading.Event()

    def _stuck_adapter(payload: dict[str, Any]) -> dict[str, Any]:
        if payload.get("action") == "probe":
            return {"available": True}
        if payload.get("action") == "abort_wave":
            return {"ok": True}
        # Deliberately ignore stop_event and sleep longer than the 5s SLA
        release_stuck.wait(timeout=8.0)
        return {"ok": True, "results": []}

    def _trigger_ks() -> None:
        time.sleep(0.1)
        cns_board.trigger_kill_switch(repo, actor="owner", reason="SLA abort test", terminate_processes=False)

    t_ks = threading.Thread(target=_trigger_ks, daemon=True)
    t_ks.start()
    try:
        t0 = time.monotonic()
        res = swarm_bridge.run_supervised_swarm_wave(
            repo,
            [{"epic_id": "EPIC_001_A", "card_id": "S1-01"}],
            worker_fn=lambda job: {"card_id": job["card_id"], "ok": True},
            epic_id="EPIC_001_A",
            conversation_service_adapter=_stuck_adapter,
            poll_interval_seconds=0.05,
            abort_grace_seconds=0.25,
        )
        wall_elapsed = time.monotonic() - t0
    finally:
        release_stuck.set()
        t_ks.join(timeout=2.0)

    assert res["ok"] is False
    assert res["bridge_mode"] == "antigravity_swarm"
    assert res["aborted"] is True
    assert res["abort_reason"] == "kill_switch_active"
    assert wall_elapsed < 2.5, f"Expected non-blocking shutdown well under 5s SLA, got {wall_elapsed:.2f}s"


def test_first_class_presence_fields_preserved_across_heartbeats_and_validated(tmp_path: Path) -> None:
    """v2.2.1: supervisor_run_id, supervised_by_autopilot, wave_card_ids, max_workers, and role=autopilot persist natively."""
    repo, _epics = _init_repo_with_epics(tmp_path, {"EPIC_001_A": ("S1-01", "S1-02")})
    assert "autopilot" in cns_board.VALID_PRESENCE_ROLES

    # 1. Single atomic registration via swarm_bridge sets all first-class fields natively
    initial = swarm_bridge.register_supervised_swarm_presence(
        repo,
        supervisor_agent="autopilot-swarm-supervisor",
        supervisor_run_id="ap-run-v221",
        epic_id="EPIC_001_A",
        wave_card_ids=("S1-01", "S1-02"),
        owns_paths=("src/a.py",),
        max_workers=3,
        status="active",
        phase="running",
    )
    assert initial["role"] == "autopilot"
    assert initial["managed_by_autopilot"] is True
    assert initial["supervisor_run_id"] == "ap-run-v221"
    assert initial["supervised_by_autopilot"] is True
    assert initial["wave_card_ids"] == ["S1-01", "S1-02"]
    assert initial["max_workers"] == 3

    # 2. Subsequent heartbeat omitting those optional kwargs preserves existing values
    hb = cns_board.record_presence(
        repo,
        agent="autopilot-swarm-supervisor",
        session_id="ap-run-v221",
        status="active",
        epic="EPIC_001_A",
        note="heartbeat tick",
    )
    assert hb["role"] == "autopilot"
    assert hb["managed_by_autopilot"] is True
    assert hb["supervisor_run_id"] == "ap-run-v221"
    assert hb["supervised_by_autopilot"] is True
    assert hb["wave_card_ids"] == ["S1-01", "S1-02"]
    assert hb["max_workers"] == 3

    # 3. Invalid bool/int types fail loudly, and None elements in wave_card_ids are dropped
    with pytest.raises(ValueError, match="supervised_by_autopilot"):
        cns_board.record_presence(repo, agent="bad", supervised_by_autopilot="yes")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="max_workers"):
        cns_board.record_presence(repo, agent="bad", max_workers=0)
    with pytest.raises(ValueError, match="max_workers"):
        cns_board.record_presence(repo, agent="bad", max_workers=True)  # type: ignore[arg-type]
    cleaned_wave = cns_board.record_presence(
        repo,
        agent="wave-clean",
        role="autopilot",
        wave_card_ids=[None, "S1-01", "  "],  # type: ignore[list-item]
    )
    assert cleaned_wave["wave_card_ids"] == ["S1-01"]

    # 4. CLI argparse accepts --role autopilot on board subcommands
    cli_res = subprocess.run(
        [
            sys.executable,
            str(FRAMEWORK / "epic.py"),
            "board",
            "heartbeat",
            "--agent",
            "ap-cli-test",
            "--role",
            "autopilot",
            "--epic",
            "EPIC_001_A",
            "--repo",
            str(repo),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert cli_res.returncode == 0, cli_res.stderr
    assert any(
        p.get("agent") == "ap-cli-test" and p.get("role") == "autopilot"
        for p in cns_board.list_presence(repo)
    )

    # 5. post_message with role="autopilot" on non-autopilot- handle classifies actor as autopilot
    captured_actors: list[str] = []
    import cns_control_loops as _cl

    orig_route = _cl.route_control_event

    def _spy_route(*args: Any, **kwargs: Any) -> dict[str, Any]:
        captured_actors.append(str(kwargs.get("actor") or ""))
        return orig_route(*args, **kwargs)

    cns_board.record_presence(repo, agent="manual-coord", role="coordinator", epic="EPIC_001_A")
    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(_cl, "route_control_event", _spy_route)
        try:
            cns_board.post_message(
                repo,
                from_agent="ap-sup-custom",
                role="autopilot",
                to_epic="EPIC_001_A",
                message="Status check",
            )
        except Exception:
            pass
    finally:
        mp.undo()
    assert captured_actors == ["autopilot"]
