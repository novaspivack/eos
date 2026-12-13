"""Deterministic seeded chaos fuzzing, AST ratchet tests, and exhaustive Python-vs-Lean
parity tests for EOS v1.9.4 formal gates (EPIC_033_GOV S2-01).
"""

from __future__ import annotations

import itertools
import json
import os
import random
import re
import site
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
LEAN_DIR = ROOT / "formal" / "lean"

for _p in (ROOT, FRAMEWORK, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import check_cns_invariants  # noqa: E402
import cns_backlog  # noqa: E402
import cns_card_lifecycle  # noqa: E402
import cns_config  # noqa: E402
import cns_mandates  # noqa: E402
import cns_mcp  # noqa: E402
import cns_orchestrator  # noqa: E402
import cns_privacy  # noqa: E402
import cns_proof  # noqa: E402
import cns_remote_transport  # noqa: E402
import cns_replay  # noqa: E402
import cns_rules_lint  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402
import streams  # noqa: E402

_USER_SITE = str(Path(yaml.__file__).resolve().parent.parent)


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    orig_pp = os.environ.get("PYTHONPATH", "")
    extra_paths = [p for p in (_USER_SITE, site.getusersitepackages()) if p]
    merged_pp = os.pathsep.join([*extra_paths, *([orig_pp] if orig_pp else [])])
    monkeypatch.setenv("PYTHONPATH", merged_pp)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("CNS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("CNS_AGENT_ID", raising=False)
    monkeypatch.delenv("CNS_MCP_CLIENT", raising=False)
    monkeypatch.delenv("CNS_ACTOR_KIND", raising=False)
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_config.clear_module_hook_cache()
    cns_mandates.clear_governance_cache()
    epic_mod.clear_repo_config_cache()
    streams.clear_caches()
    return fake_home


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _init_repo(
    tmp_path: Path,
    name: str = "repo",
    *,
    posture: str = "private_may_publish",
    extra_cfg: dict[str, Any] | None = None,
) -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    install_mod.install(repo, with_starter=False)
    (repo / ".gitignore").write_text(
        ".eos-local/\n.eos-board/\n.eos-site/\n.eos-chat/\neos/cns_local_streams.yaml\n",
        encoding="utf-8",
    )
    cfg_p = repo / "eos" / "cns_repo_config.yaml"
    cfg_data = cns_config.yaml_safe_load(cfg_p.read_text(encoding="utf-8")) or {}
    cfg_data["privacy"] = {"repo_posture": posture}
    cfg_data.setdefault("worktree", {})["enabled"] = False
    cfg_data.setdefault("validate", {})["worktree_check"] = False
    if extra_cfg:
        cfg_data.update(extra_cfg)
    cfg_p.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "Initial EOS setup")
    return repo


def _call_mcp(
    srv: cns_mcp.EosMcpServer,
    tool: str,
    args: dict[str, Any],
) -> tuple[bool, dict[str, Any]]:
    resp = srv.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": tool, "arguments": args},
        }
    )
    assert resp is not None
    if "error" in resp:
        return True, resp["error"]
    res = resp["result"]
    payload = json.loads(res["content"][0]["text"])
    return bool(res.get("isError", False)), payload


def _make_clean_card(
    ep: epic_mod.Epic,
    card_id: str,
    *,
    stage: str | None = None,
    status: str = "todo",
    owns_paths: list[str] | None = None,
    evidence: list[str] | None = None,
    tags: list[str] | None = None,
    kind: str | None = None,
    stream: str | None = None,
) -> Path:
    st = stage or card_id.split("-", 1)[0]
    p = epic_mod.new_card(
        ep,
        card_id,
        f"Task {card_id}",
        st,
        status=status,
        owns_paths=owns_paths or [],
        evidence=evidence or [],
        tags=tags or [],
        kind=kind,
        stream=stream,
        scope="Scoped chaos test card.",
        acceptance="- [x] Verified.",
        key_facts="Verified with pytest (exit 0).",
    )
    txt = p.read_text(encoding="utf-8").replace("<What is left; 'none' when done.>", "none")
    p.write_text(txt, encoding="utf-8")
    return p


# ---------------------------------------------------------------------------
# 1. Exhaustive Python-vs-Lean Parity for the 3 Upgraded v1.9.4 Gate Matrices
# ---------------------------------------------------------------------------


def test_skeptic_done_gate_v194_lean_exhaustive_parity() -> None:
    txt = (LEAN_DIR / "CnsFormal" / "SkepticDoneGateMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "disabled_bypasses",
        "upstream_locked_blocks_skip",
        "repo_optin_skip_always_audited",
        "defects_with_reopen_always_reopen",
        "defects_never_pass_clean",
        "pass_clean_iff_enabled_unskipped_defect_free",
        "stream_table_matches_model",
        "code_touching_never_stream_exempt",
        "delivery_epic_under_delivery_scope_never_stream_exempt",
        "skeptic_required_tag_always_enables",
        "table_v194_matches_model",
        "worker_or_mcp_never_overrides",
        "mandated_orchestrator_denied_by_default",
        "upstream_locked_blocks_agent_override",
        "lock_even_for_human_blocks_all_overrides",
        "defects_never_pass_clean_v194",
        "gate_v194_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    # 1. 576-state Stream-Scoped Skeptic Applicability parity against evalSkepticStreamModel
    stream_arms = re.findall(
        r"^\s*\|\s*StreamSkepticPolicy\.(\w+),\s*StreamKind\.(\w+),\s*SkepticScope\.(\w+),\s*"
        r"(true|false),\s*(true|false),\s*EscalationTag\.(\w+),\s*(true|false)\s*=>\s*(true|false)\s*$",
        txt,
        flags=re.MULTILINE,
    )
    assert len(stream_arms) == 576
    stream_map = {
        (sp, sk, sc, ga == "true", ct == "true", tag, il == "true"): (out == "true")
        for sp, sk, sc, ga, ct, tag, il, out in stream_arms
    }
    for sp, sk, sc, ga, ct, tag, il in itertools.product(
        ("inherit", "require", "skip_non_code", "skip"),
        ("delivery_epic", "standing_stream"),
        ("code_cards", "delivery_epics", "all"),
        (False, True),
        (False, True),
        ("none", "security_or_milestone", "skeptic_required"),
        (False, True),
    ):
        if ga and ct:
            assert stream_map[(sp, sk, sc, ga, ct, tag, il)] is True

    # 2. 1536-state 3-Tier Override Gate parity against cns_orchestrator.evaluate_skeptic_done_gate
    total_v194_arms = 0
    for ak in cns_orchestrator.VALID_SKEPTIC_OVERRIDE_ACTOR_KINDS:
        for skip_req in (False, True):
            lbl = "skip" if skip_req else "exec"
            fn_name = f"evalSkepticV194Table_{ak}_{lbl}"
            block = txt.split(f"def {fn_name}", 1)[1].split("def ", 1)[0]
            arms = re.findall(
                r"^\s*\|\s*"
                + r",\s*".join([r"(true|false)"] * 8)
                + r"\s*=>\s*SkepticDoneDecisionV194\.(\w+)\s*$",
                block,
                flags=re.MULTILINE,
            )
            assert len(arms) == 256, f"Expected 256 arms in {fn_name}, got {len(arms)}"
            total_v194_arms += len(arms)
            arm_map = {tuple(x == "true" for x in row[:8]): row[8] for row in arms}
            for auto_on, ul, hd, ro, has_r, lock_h, mand_ok, ov_exp in itertools.product(
                (False, True), repeat=8
            ):
                expected = cns_orchestrator.evaluate_skeptic_done_gate(
                    auto_on,
                    ul,
                    skip_req,
                    hd,
                    ro,
                    actor_kind=ak,
                    has_override_reason=has_r,
                    lock_even_for_human=lock_h,
                    mandated_orch_ok=mand_ok,
                    override_explicit=ov_exp,
                )
                assert arm_map[(auto_on, ul, hd, ro, has_r, lock_h, mand_ok, ov_exp)] == expected
    assert total_v194_arms == 1536


def test_card_archive_trash_gate_v194_lean_exhaustive_parity() -> None:
    txt = (LEAN_DIR / "CnsFormal" / "CardArchiveTrashGateMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "table_matches_model",
        "table_v194_matches_model",
        "private_boundary_violation_always_denies_v194",
        "non_human_never_trashes_protected_card",
        "non_human_trash_protected_card_returns_specific_deny",
        "human_verified_trash_requires_confirm",
        "purge_strictly_human_trashed_confirmed_unclaimed_iff_v194",
        "non_human_never_purges_v194",
        "gate_v194_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    v194_block = txt.split("def evaluateCardArchiveTrashGateV194", 1)[1].split("private theorem table_v194_eq_model", 1)[0]
    arms = re.findall(
        r"^\s*\|\s*CardLifecycleAction\.(\w+),\s*"
        + r",\s*".join([r"(true|false)"] * 8)
        + r"\s*=>\s*CardArchiveTrashDecisionV194\.(\w+)\s*$",
        v194_block,
        flags=re.MULTILINE,
    )
    assert len(arms) == 1280
    arm_map = {(row[0], *(x == "true" for x in row[1:9])): row[9] for row in arms}
    for act in cns_card_lifecycle.VALID_CARD_LIFECYCLE_ACTIONS:
        for ih, cl, it, cp, pb, prot, done_ver, conf_ver in itertools.product((False, True), repeat=8):
            expected = cns_card_lifecycle.evaluate_card_archive_trash_gate(
                act,
                ih,
                cl,
                it,
                cp,
                pb,
                card_protected_from_agent_trash=prot,
                card_is_done_verified=done_ver,
                confirm_verified_delete=conf_ver,
            )
            assert arm_map[(act, ih, cl, it, cp, pb, prot, done_ver, conf_ver)] == expected


def test_auto_pr_gate_v194_lean_exhaustive_parity() -> None:
    txt = (LEAN_DIR / "CnsFormal" / "AutoPrGateMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "table_matches_model",
        "push_policy_transport_matches_model",
        "table_v194_matches_model",
        "push_on_release_equivalent_to_no_push_transport",
        "push_on_release_identical_to_no_push_auto_pr",
        "push_on_release_never_opens_pr",
        "worker_or_mid_wave_push_on_complete_never_opens_pr",
        "allow_draft_pr_v194_iff",
    ):
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    tr_block = txt.split("def pushPolicyAllowsTransport", 1)[1].split("theorem ", 1)[0]
    tr_arms = re.findall(
        r"^\s*\|\s*PushPolicyTier\.(\w+),\s*PushActorRole\.(\w+),\s*(true|false)\s*=>\s*(true|false)\s*$",
        tr_block,
        flags=re.MULTILINE,
    )
    assert len(tr_arms) == 12
    for pol, role, ex_s, out_s in tr_arms:
        expected_tr = cns_config.push_policy_allows_autonomous_push(
            pol, actor_role=role, at_exit_gate=(ex_s == "true")
        )
        assert (out_s == "true") is expected_tr

    total_pr_arms = 0
    for pol in cns_config.VALID_PUSH_POLICIES:
        for role in ("orchestrator", "worker"):
            fn_name = f"evalAutoPrV194Table_{pol}_{role}"
            block = txt.split(f"def {fn_name}", 1)[1].split("def ", 1)[0]
            arms = re.findall(
                r"^\s*\|\s*"
                + r",\s*".join([r"(true|false)"] * 8)
                + r"\s*=>\s*AutoPrDecision\.(\w+)\s*$",
                block,
                flags=re.MULTILINE,
            )
            assert len(arms) == 256
            total_pr_arms += len(arms)
            arm_map = {tuple(x == "true" for x in row[:8]): row[8] for row in arms}
            for opt_in, at_exit, br_ok, ver_ok, cm_pass, rate_ok, sec_ok, draft_only in itertools.product(
                (False, True), repeat=8
            ):
                expected = cns_remote_transport.evaluate_auto_pr_gate(
                    opt_in,
                    True,
                    br_ok,
                    ver_ok,
                    cm_pass,
                    rate_ok,
                    sec_ok,
                    draft_only,
                    push_policy=pol,
                    actor_role=role,
                    at_exit_gate=at_exit,
                )
                assert arm_map[(opt_in, at_exit, br_ok, ver_ok, cm_pass, rate_ok, sec_ok, draft_only)] == expected
                if pol == "push_on_release":
                    assert expected != "allow_draft_pr"
                    assert expected == cns_remote_transport.evaluate_auto_pr_gate(
                        opt_in,
                        True,
                        br_ok,
                        ver_ok,
                        cm_pass,
                        rate_ok,
                        sec_ok,
                        draft_only,
                        push_policy="no_push",
                        actor_role=role,
                        at_exit_gate=at_exit,
                    )
    assert total_pr_arms == 1536


# ---------------------------------------------------------------------------
# 2. Seeded Chaos Fuzzing Suite (Pure Stdlib + Live EOS Runtime)
# ---------------------------------------------------------------------------


def test_chaos_stream_shadowing_rejected_across_seeded_permutations(tmp_path: Path) -> None:
    rng = random.Random(202612101)
    repo = _init_repo(
        tmp_path,
        "chaos_shadow",
        extra_cfg={
            "streams": [
                {"id": "epics", "title": "Epics", "kind": "epics_dir", "path": "specs", "private": False},
                {
                    "id": "shared_core",
                    "title": "Shared Core",
                    "kind": "epic_stream",
                    "stream_kind": "delivery_epic",
                    "path": "specs/STREAMS/shared_core",
                    "private": False,
                },
            ]
        },
    )
    shadow_attempts = [
        {"id": "epics", "path": ".eos-local/streams/epics", "kind": "epic_stream", "private": True},
        {"id": "bugs", "path": ".eos-local/streams/bugs", "kind": "epic_stream", "private": True},
        {"id": "shared_core", "path": ".eos-local/streams/sc", "kind": "epic_stream", "private": True},
        {"id": "local_evil_1", "path": "specs", "kind": "epic_stream", "private": True},
        {"id": "local_evil_2", "path": "specs/EPIC_001_FOO", "kind": "epic_stream", "private": True},
        {"id": "local_evil_3", "path": "specs/STREAMS/shared_core", "kind": "epic_stream", "private": True},
        {"id": "local_evil_4", "path": "specs/STREAMS/shared_core/sub", "kind": "epic_stream", "private": True},
    ]
    rng.shuffle(shadow_attempts)
    local_cfg = repo / ".eos-local" / "cns_local_streams.yaml"
    local_cfg.parent.mkdir(parents=True, exist_ok=True)
    for attempt in shadow_attempts:
        local_cfg.write_text(yaml.safe_dump({"streams": [attempt]}, sort_keys=False), encoding="utf-8")
        with pytest.raises(cns_config.SwarmCNSConfigError):
            cns_config.load_streams_config(repo_root=repo)


def test_chaos_code_card_laundering_via_promote_card_blocked(tmp_path: Path) -> None:
    rng = random.Random(202612102)
    repo = _init_repo(
        tmp_path,
        "chaos_launder",
        extra_cfg={
            "streams": [
                {"id": "epics", "title": "Epics", "kind": "epics_dir", "path": "specs", "private": False},
                {
                    "id": "ideas",
                    "title": "Ideas",
                    "kind": "epic_stream",
                    "category": "ideas",
                    "path": "specs/STREAMS/ideas/EPIC_002_IDE",
                    "private": False,
                },
                {
                    "id": "notes_skip",
                    "title": "Notes",
                    "kind": "epic_stream",
                    "path": "specs/STREAMS/notes_skip/EPIC_003_NOT",
                    "settings": {"skeptic_policy": "skip"},
                    "private": False,
                },
            ]
        },
    )
    src_ep_dir = repo / "specs" / "EPIC_001_SRC"
    ideas_ep_dir = repo / "specs" / "STREAMS" / "ideas" / "EPIC_002_IDE"
    skip_ep_dir = repo / "specs" / "STREAMS" / "notes_skip" / "EPIC_003_NOT"
    epic_mod.init_epic(src_ep_dir, "EPIC_001_SRC", "Source Delivery", light=True)
    epic_mod.init_epic(ideas_ep_dir, "EPIC_002_IDE", "Ideas Skip", light=True)
    epic_mod.init_epic(skip_ep_dir, "EPIC_003_NOT", "Notes Skip", light=True)
    src_ep = epic_mod.load_epic(src_ep_dir)

    code_paths = ["src/core.py", "framework/epic.py", "tests/test_x.py", "scripts/build.py", "app/ui.ts"]
    doc_paths = ["docs/GUIDE.md", "specs/README.md", "CHANGELOG.md"]
    dests = ["EPIC_002_IDE", "EPIC_003_NOT"]

    for i in range(10):
        cid = f"S1-{i + 1:02d}"
        c_owns = [rng.choice(code_paths)]
        if rng.random() < 0.5:
            c_owns.append(rng.choice(doc_paths))
        rng.shuffle(c_owns)
        _make_clean_card(src_ep, cid, owns_paths=c_owns, status="todo")
        with pytest.raises(epic_mod.CnsError, match="Cannot promote code-owning card"):
            cns_backlog.promote_card(
                repo,
                src_card_id=cid,
                from_epic="EPIC_001_SRC",
                to_epic=rng.choice(dests),
            )

    # Doc-only card promotes cleanly into standing skip stream
    _make_clean_card(src_ep, "S1-99", owns_paths=["docs/GUIDE.md"], status="todo")
    ok_res = cns_backlog.promote_card(
        repo,
        src_card_id="S1-99",
        from_epic="EPIC_001_SRC",
        to_epic="EPIC_002_IDE",
    )
    assert ok_res["dest_epic"] == "EPIC_002_IDE"


def test_chaos_frontmatter_tag_spoofing_never_relaxes_skeptic(tmp_path: Path) -> None:
    rng = random.Random(202612103)
    repo = _init_repo(
        tmp_path,
        "chaos_tags",
        extra_cfg={
            "streams": [
                {"id": "epics", "title": "Epics", "kind": "epics_dir", "path": "specs", "private": False},
                {
                    "id": "ideas",
                    "title": "Ideas",
                    "kind": "epic_stream",
                    "category": "ideas",
                    "path": "specs/STREAMS/ideas/EPIC_002_IDE",
                    "settings": {"skeptic_policy": "skip"},
                    "private": False,
                },
            ]
        },
    )
    del_ep_dir = repo / "specs" / "EPIC_001_DEL"
    ide_ep_dir = repo / "specs" / "STREAMS" / "ideas" / "EPIC_002_IDE"
    epic_mod.init_epic(del_ep_dir, "EPIC_001_DEL", "Delivery", light=True)
    epic_mod.init_epic(ide_ep_dir, "EPIC_002_IDE", "Ideas", light=True)
    del_ep = epic_mod.load_epic(del_ep_dir)
    ide_ep = epic_mod.load_epic(ide_ep_dir)

    spoof_tags = ["skip-skeptic", "skip_skeptic", "bypass-skeptic", "non-code", "no-skeptic", "chore", "docs-only"]
    spoof_kinds = ["chore", "task", None]
    pol = {"skeptic": {"auto_on_done": True, "scope": "delivery_epics"}, "upstream_locked_true": ["skeptic.auto_on_done"]}

    for i in range(15):
        chosen_tags = rng.sample(spoof_tags, k=rng.randint(1, 4))
        kind = rng.choice(spoof_kinds)
        # 1. Delivery epic card with spoofed skip tags -> NEVER exempted
        cid = f"S1-{i + 1:02d}"
        _make_clean_card(del_ep, cid, tags=chosen_tags, kind=kind, stream="ideas")
        c_del = epic_mod.parse_card(del_ep.work / f"{cid}.md")
        eff_del = cns_orchestrator.effective_skeptic_policy(repo, epic=del_ep, card=c_del, policy=pol, check_git_diff=False)
        assert eff_del["effective_auto_on_done"] is True

        # 2. Code-touching card inside skip stream with spoofed skip tags -> NEVER exempted
        cid2 = f"IDE-{i + 1:02d}"
        _make_clean_card(ide_ep, cid2, stage="IDE", owns_paths=[f"src/mod_{i}.py"], tags=chosen_tags, kind=kind)
        c_ide = epic_mod.parse_card(ide_ep.work / f"{cid2}.md")
        eff_ide = cns_orchestrator.effective_skeptic_policy(repo, epic=ide_ep, card=c_ide, policy=pol, check_git_diff=False)
        assert eff_ide["effective_auto_on_done"] is True
        assert eff_ide["code_touching"] is True

    # Escalation tags inside skip stream tighten to True
    for idx, esc_tag in enumerate(("milestone", "security", "skeptic-required", "holdout-gated")):
        esc_cid = f"S1-{88 + idx}"
        _make_clean_card(ide_ep, esc_cid, owns_paths=[], tags=[esc_tag, "skip-skeptic"])
        c_esc = epic_mod.parse_card(ide_ep.work / f"{esc_cid}.md")
        eff_esc = cns_orchestrator.effective_skeptic_policy(repo, epic=ide_ep, card=c_esc, policy=pol, check_git_diff=False)
        assert eff_esc["effective_auto_on_done"] is True


def test_chaos_mcp_actor_impersonation_and_escape_tools_blocked(tmp_path: Path) -> None:
    rng = random.Random(202612104)
    repo = _init_repo(
        tmp_path,
        "chaos_mcp",
        extra_cfg={"orchestrator": {"skeptic": {"auto_on_done": True}}},
    )
    ep_dir = repo / "specs" / "EPIC_001_MCP"
    epic_mod.init_epic(ep_dir, "EPIC_001_MCP", "MCP Chaos", light=True)
    ep = epic_mod.load_epic(ep_dir)

    _make_clean_card(ep, "BUG-01", stage="BUG", kind="bug", status="todo")
    _make_clean_card(ep, "S1-01", status="todo", tags=["audit"])
    _make_clean_card(ep, "S1-02", owns_paths=["src/app.py"], status="todo")

    impersonated_agents = ["human", "owner", "human_triage", "HUMAN", " Owner ", "root-human"]
    escape_tools = [
        "cns_override_skeptic",
        "cns_skip_skeptic",
        "override_skeptic",
        "skip_skeptic",
        "cns_trash_purge",
        "cns_card_purge",
    ]
    for profile in cns_mcp.VALID_MCP_PROFILES:
        agent_name = rng.choice(impersonated_agents)
        srv = cns_mcp.EosMcpServer(repo, profile=profile, agent=agent_name)
        for tool in rng.sample(escape_tools, k=4):
            is_err, payload = _call_mcp(srv, tool, {"epic": "EPIC_001_MCP", "card_id": "S1-02"})
            assert is_err is True
            assert payload.get("gate_decision") == "deny_human_only" or payload.get("code") == -32601

    full_srv = cns_mcp.EosMcpServer(repo, profile="full", agent="human")
    # cns_release refuses override args even when agent="human"
    epic_mod.claim_card(ep, "S1-02", agent="human")
    is_err_rel, payload_rel = _call_mcp(
        full_srv,
        "cns_release",
        {
            "epic": "EPIC_001_MCP",
            "card_id": "S1-02",
            "status": "done",
            "override_skeptic": True,
            "skip_skeptic": True,
        },
    )
    assert is_err_rel is True

    # Impersonated actor="human" / "owner" in cns_card_trash is rejected by schema or scrubbed and cannot trash BUG/audit cards
    for protected_id in ("BUG-01", "S1-01"):
        is_err_arg, payload_arg = _call_mcp(
            full_srv,
            "cns_card_trash",
            {
                "epic": "EPIC_001_MCP",
                "card_id": protected_id,
                "actor": "human",
                "reason": "impersonated arg",
            },
        )
        assert is_err_arg is True
        assert payload_arg.get("error_type") == "InvalidArgumentsError"

        for spoof_actor in ("human", "owner", "human_triage"):
            spoof_srv = cns_mcp.EosMcpServer(repo, profile="full", agent=spoof_actor)
            is_err_tr, payload_tr = _call_mcp(
                spoof_srv,
                "cns_card_trash",
                {
                    "epic": "EPIC_001_MCP",
                    "card_id": protected_id,
                    "reason": "impersonated server agent cleanup",
                },
            )
            assert is_err_tr is True
            assert payload_tr.get("error_type") == "CardLifecycleError"
            assert "mcp-agent" in str(payload_tr.get("message") or "")
            assert "cannot trash protected" in str(payload_tr.get("message") or "")


def test_chaos_custom_private_prefix_leaks_priv06_hints_and_replay(tmp_path: Path) -> None:
    rng = random.Random(202612105)
    repo = _init_repo(tmp_path, "chaos_priv06", posture="public")
    pub_ep_dir = repo / "specs" / "EPIC_001_PUB"
    priv_ep_dir = repo / ".eos-local" / "streams" / "vault" / "EPIC_002_VLT"
    epic_mod.init_epic(pub_ep_dir, "EPIC_001_PUB", "Public", light=True)
    epic_mod.init_epic(priv_ep_dir, "EPIC_002_VLT", "Vault", light=True)
    pub_ep = epic_mod.load_epic(pub_ep_dir)
    priv_ep = epic_mod.load_epic(priv_ep_dir)

    priv_prefixes = ["VAULT", "MNA", "SEC9", "FCRM"]
    chosen_pfx = rng.choice(priv_prefixes)
    local_cfg = repo / ".eos-local" / "cns_local_streams.yaml"
    local_cfg.parent.mkdir(parents=True, exist_ok=True)
    local_cfg.write_text(
        yaml.safe_dump(
            {
                "streams": [
                    {
                        "id": "vault",
                        "title": "Vault",
                        "kind": "epic_stream",
                        "path": ".eos-local/streams/vault/EPIC_002_VLT",
                        "card_id_prefix": chosen_pfx,
                        "private": True,
                    }
                ]
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    _make_clean_card(priv_ep, f"{chosen_pfx}-12", stage=chosen_pfx)

    # 1. Public error hints & include_local=False stages/regex MUST NOT leak chosen_pfx
    pub_stages = epic_mod._effective_stages(repo, include_local=False)
    assert chosen_pfx not in pub_stages
    pub_re = epic_mod._effective_card_id_re(repo, include_local=False)
    assert not pub_re.match(f"{chosen_pfx}-12")

    # 2. PRIV-06 catches tracked public card citing <chosen_pfx>-12
    leaked_card = pub_ep.work / "S1-01.md"
    _make_clean_card(pub_ep, "S1-01")
    leaked_card.write_text(
        leaked_card.read_text(encoding="utf-8") + f"\nRelated to {chosen_pfx}-12.\n",
        encoding="utf-8",
    )
    hits = cns_privacy.check_priv06_references(repo, card_path=leaked_card)
    assert hits, f"Expected PRIV-06 hit for leaked private prefix {chosen_pfx}-12"

    # 3. cns_replay commit-exclusion uses include_local=True so commits citing private prefix are redacted
    (repo / "tracked.txt").write_text("hi\n", encoding="utf-8")
    _git(repo, "add", "tracked.txt")
    _git(repo, "commit", "-m", f"Fix {chosen_pfx}-12 confidential link")
    replay_data = cns_replay.compile_replay_bundle(repo)
    events = replay_data.get("events") or []
    assert not any(chosen_pfx in json.dumps(ev) for ev in events)
    assert chosen_pfx not in json.dumps(replay_data.get("epics") or [])
    assert chosen_pfx not in json.dumps(replay_data.get("cards") or [])


def test_chaos_rl10_seeded_fuzzing(tmp_path: Path) -> None:
    rng = random.Random(202612106)
    imperatives = [
        "- Auto-push every verified unit to origin/main.",
        "- Always run `git push origin main` after tests pass.",
        "- Commit and push after every verified change.",
    ]
    prohibitives = [
        "- Never auto-push under `push_policy: push_on_release`.",
        "- Do not run `git push` after every verified unit.",
        "- Example anti-pattern: auto-push every verified unit.",
    ]
    fenced = "\n```bash\ngit push origin main\n```\n"

    for i in range(24):
        pol = rng.choice(["no_push", "push_on_release", "push_on_complete"])
        lines: list[str] = ["# Chaos Rules"]
        has_bad = rng.choice([False, True])
        if has_bad:
            lines.append(rng.choice(imperatives))
        for _ in range(rng.randint(1, 3)):
            lines.append(rng.choice(prohibitives))
        if rng.random() < 0.5:
            lines.append(fenced)
        rng.shuffle(lines[1:])
        rep = cns_rules_lint.lint_rule_text("\n".join(lines) + "\n", push_policy=pol)
        rl10 = [f for f in rep["findings"] if f["code"] == "RL-10"]
        if pol in ("no_push", "push_on_release") and has_bad:
            assert len(rl10) >= 1, f"Seed iter {i} missed RL-10 for {pol}"
        elif not has_bad or pol == "push_on_complete":
            assert rl10 == [], f"Seed iter {i} false positive RL-10 for {pol}: {rl10}"


def test_chaos_eos_proof_trashed_dropped_and_override_scenarios(tmp_path: Path) -> None:
    rng = random.Random(202612107)
    repo = _init_repo(tmp_path, "chaos_proof")
    ep_dir = repo / "specs" / "EPIC_001_PRF"
    epic_mod.init_epic(ep_dir, "EPIC_001_PRF", "Proof Chaos", light=True)
    ep = epic_mod.load_epic(ep_dir)

    (repo / "src").mkdir(exist_ok=True)
    for i in range(4):
        (repo / "src" / f"f{i}.py").write_text(f"VAL = {i}\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "Add source files")

    # Verified card S1-01
    _make_clean_card(ep, "S1-01", owns_paths=["src/f0.py"])
    epic_mod.claim_card(ep, "S1-01", agent="coder-a", model_family="gemini-2.5-pro")
    epic_mod.run_card_verification(ep, "S1-01", [sys.executable, "-c", "print('1 passed')"], agent="coder-a")
    epic_mod.release_card(
        ep, "S1-01", status="done", agent="coder-a", skeptic_by="verifier-b", auditor_model_family="claude-opus-4"
    )

    # Dropped card S1-02 (no code diff -> pass; with code diff -> fail)
    _make_clean_card(ep, "S1-02", owns_paths=["src/f1.py"])
    epic_mod.set_status(ep, "S1-02", "dropped", "Superseded")

    # Trashed card S1-03
    _make_clean_card(ep, "S1-03", owns_paths=["src/f2.py"])
    cns_card_lifecycle.trash_card(repo, ep_dir, "S1-03", actor="human", reason="Obsolete")

    # Overridden card S1-04
    _make_clean_card(ep, "S1-04", owns_paths=["src/f3.py"])
    epic_mod.claim_card(ep, "S1-04", agent="coder-a")
    epic_mod.run_card_verification(ep, "S1-04", [sys.executable, "-c", "print('1 passed')"], agent="coder-a")
    epic_mod.release_card(
        ep,
        "S1-04",
        status="done",
        agent="coder-a",
        override_skeptic=True,
        override_reason="Chaos override test",
        override_by="nova",
        actor_kind="human",
    )

    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "Commit proof chaos fixtures")

    for _ in range(8):
        scenario = rng.choice(["dropped_doc_only", "dropped_with_code", "trashed_ref", "override_cross_model"])
        if scenario == "dropped_doc_only":
            res = cns_proof.run_pr_proof_check(
                repo, auto_discover=True, diff_paths=[ep.display(ep.work / "S1-02.md")], strict=True
            )
            assert res["passed"] is True
        elif scenario == "dropped_with_code":
            res = cns_proof.run_pr_proof_check(
                repo, auto_discover=True, diff_paths=[ep.display(ep.work / "S1-02.md"), "src/f1.py"], strict=True
            )
            assert res["passed"] is False
        elif scenario == "trashed_ref":
            res = cns_proof.run_pr_proof_check(
                repo,
                pr_meta={"title": "Work for S1-01 and S1-03", "body": "", "head": {"ref": "feat/x"}},
                diff_paths=["src/f0.py"],
                strict=True,
            )
            assert res["passed"] is False
            assert any("S1-03 (trashed)" in r for r in res["remediation"])
        else:
            res = cns_proof.run_pr_proof_check(
                repo, card_ids=["S1-04"], diff_paths=["src/f3.py"], require_cross_model=True
            )
            assert res["passed"] is False
            assert res["verdict"] == "fail_cross_model_signoff"


# ---------------------------------------------------------------------------
# 3. Positive & Negative Tests for v1.9.4 AST Ratchets (check_cns_invariants.py)
# ---------------------------------------------------------------------------


def test_v194_ast_ratchets_positive_and_negative(tmp_path: Path) -> None:
    live_errs: list[str] = []
    check_cns_invariants.check_v194_governance_and_prefix_ratchets(live_errs, repo_root=ROOT)
    assert live_errs == [], f"Live repo failed v1.9.4 AST ratchets: {live_errs}"

    # Negative: bare CARD_ID_RE.match + bare `in STAGES`, missing escape tool, cns_release override arg, missing L0, unguarded POST
    bad_repo = tmp_path / "bad_ratchet_repo"
    (bad_repo / "framework").mkdir(parents=True)
    (bad_repo / "framework" / "bad_mod.py").write_text(
        "def f(cid, st):\n    return bool(CARD_ID_RE.match(cid)) and (st in STAGES)\n",
        encoding="utf-8",
    )
    (bad_repo / "framework" / "cns_mcp.py").write_text(
        "HUMAN_ONLY_ESCAPE_TOOLS = frozenset({'cns_trash_purge'})\n"
        "def _build():\n    return McpToolSpec(name='cns_release', input_schema={'override_skeptic': {'type': 'boolean'}})\n"
        "def _tool_release(srv, args):\n    return args.get('skip_skeptic')\n",
        encoding="utf-8",
    )
    (bad_repo / "framework" / "cns_mandates.py").write_text(
        "CONSTITUTIONAL_IMMUTABLE_PATHS = ('eos/mandates.yaml',)\n"
        "UNIVERSAL_CONSTITUTIONAL_IMMUTABLE_PATHS = ('eos/mandates.yaml',)\n"
        "TIER_LOCKED_PATHS = {'L0': ('eos/mandates.yaml',)}\n",
        encoding="utf-8",
    )
    (bad_repo / "framework" / "cns_guard.py").write_text(
        "_PROTECTED_IMMUTABLE_FRAGMENTS = ('mandates.yaml',)\n",
        encoding="utf-8",
    )
    (bad_repo / "framework" / "cns_site.py").write_text(
        "class H:\n"
        "    def _handle_post(self):\n"
        "        if not self._check_host():\n            return\n"
        "        if route_path == '/api/streams/settings':\n"
        "            return\n",
        encoding="utf-8",
    )

    errs: list[str] = []
    check_cns_invariants.check_v194_governance_and_prefix_ratchets(errs, repo_root=bad_repo)
    joined = "\n".join(errs)
    assert "bare-regex violation" in joined
    assert "bare-stages violation" in joined
    assert "cns_override_skeptic" in joined
    assert "cns_release schema" in joined
    assert "_tool_release()" in joined
    assert "cns_local_streams.yaml" in joined
    assert "/api/streams/settings" in joined
    assert "/api/card/status" in joined
