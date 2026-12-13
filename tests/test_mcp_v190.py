"""Comprehensive tests for EOS v1.9.0 card S3-01:
MCP 43 -> 52 tools (readonly=25, inbox_only=1, cos=50, full=52),
hard HUMAN_ONLY_ESCAPE_TOOLS locks across all 4 profiles,
blind inbox_only isolation, all 9 new v1.9.0 tools, and graph_weight on cns_recall_related.
"""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (str(FRAMEWORK), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_intake  # noqa: E402
import cns_mandates  # noqa: E402
import cns_mcp  # noqa: E402
import cns_privacy  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("CNS_MASTER_POLICY", raising=False)
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)
    monkeypatch.delenv("CNS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_mandates.clear_governance_cache()
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    return fake_home


def _make_repo(
    tmp_path: Path,
    name: str = "v190_mcp_repo",
    *,
    multi_user: bool = False,
    with_private_stream: bool = False,
) -> tuple[Path, epic_mod.Epic]:
    repo = tmp_path / name
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\n.eos-site/\n", encoding="utf-8")

    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Alice Leader")
    _git(repo, "config", "user.email", "alice@example.com")
    _git(repo, "config", "commit.gpgsign", "false")

    install_mod.install(repo)

    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    if multi_user:
        raw_cfg = cfg_path.read_text(encoding="utf-8")
        team_lines = [
            "",
            "team:",
            "  mode: multi_user",
            "  leader: alice",
            "  messaging_policy: all_authorized",
            "  require_signed_board: false",
            "  members:",
            "    - uid: alice",
            "      handle: alice",
            "      role: leader",
            "      git_emails:",
            "        - alice@example.com",
            "    - uid: bob",
            "      handle: bob",
            "      role: member",
            "      git_emails:",
            "        - bob@example.com",
        ]
        cfg_path.write_text(raw_cfg.rstrip() + "\n" + "\n".join(team_lines) + "\n", encoding="utf-8")

    if with_private_stream:
        raw_cfg = cfg_path.read_text(encoding="utf-8")
        priv_lines = [
            "",
            "streams:",
            "  - id: secret-vault",
            "    path: .eos-local/streams/EPIC_900_SEC",
            "    private: true",
            "privacy:",
            "  auto_redirect_enabled: true",
        ]
        cfg_path.write_text(raw_cfg.rstrip() + "\n" + "\n".join(priv_lines) + "\n", encoding="utf-8")
        priv_dir = repo / ".eos-local" / "streams" / "EPIC_900_SEC"
        epic_mod.init_epic(priv_dir, "EPIC_900_SEC", "Private Vault", light=False, scope="Private vault.")
        priv_ep = epic_mod.load_epic(priv_dir)
        epic_mod.new_card(
            priv_ep,
            "S1-99",
            "Private card SECRET_V190_CANARY",
            "S1",
            scope="Secret scope SECRET_V190_CANARY",
            visibility="private",
            owns_paths=["src/secret.py"],
        )

    ep_dir = repo / "specs" / "EPIC_001_V19"
    epic_mod.init_epic(ep_dir, "EPIC_001_V19", "V190 MCP Epic", light=False, scope="Test v1.9.0 MCP tools.")
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        "S1-01",
        "Implement core module",
        "S1",
        owns_paths=["src/app.py"],
        scope="Work on src/app.py",
        acceptance="Tests pass.",
        created_by="alice" if multi_user else None,
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial commit")
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    return repo, ep


def _call_tool(
    server: cns_mcp.EosMcpServer,
    name: str,
    arguments: dict[str, Any] | None = None,
    req_id: int = 1,
) -> tuple[bool, dict[str, Any]]:
    resp = server.handle_message(
        {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments if arguments is not None else {}},
        }
    )
    assert resp is not None and "result" in resp, f"Unexpected JSON-RPC response: {resp}"
    res = resp["result"]
    payload = json.loads(res["content"][0]["text"])
    return bool(res.get("isError")), payload


# ---------------------------------------------------------------------------
# 1. Exact Profile Matrix (43 -> 52), Schema Hygiene & Import Boundaries
# ---------------------------------------------------------------------------


def test_v190_mcp_profile_matrix_exact_counts_and_boundaries(tmp_path: Path) -> None:
    mcp_src = (FRAMEWORK / "cns_mcp.py").read_text(encoding="utf-8")
    tree = ast.parse(mcp_src, filename="framework/cns_mcp.py")
    forbidden_net = {"urllib", "http", "socket", "smtplib", "requests", "httpx"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".", 1)[0]
                assert top != "modules", f"Forbidden framework->modules import: {alias.name}"
                assert top not in forbidden_net, f"Forbidden network import: {alias.name}"
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            top = mod.split(".", 1)[0]
            assert top != "modules", f"Forbidden framework->modules from-import: {mod}"
            assert top not in forbidden_net, f"Forbidden network from-import: {mod}"

    assert len(cns_mcp.TOOL_REGISTRY) == 71
    for spec in cns_mcp.TOOL_REGISTRY.values():
        assert spec.input_schema["type"] == "object"
        assert spec.input_schema["additionalProperties"] is False

    repo, _ = _make_repo(tmp_path, "matrix_repo")
    counts: dict[str, int] = {}
    listed_by_profile: dict[str, set[str]] = {}
    for prof in cns_mcp.VALID_MCP_PROFILES:
        srv = cns_mcp.EosMcpServer(repo, profile=prof)
        tools = srv.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
        counts[prof] = len(tools)
        listed_by_profile[prof] = {t["name"] for t in tools}

    assert counts == {
        "readonly": 34,
        "owner_readonly": 34,
        "inbox_only": 2,
        "core": len(cns_mcp.CORE_PROFILE_TOOLS),
        "cos": 69,
        "full": 71,
    }
    assert listed_by_profile["inbox_only"] == {"cns_intake_add", "cns_intake_resolve"}

    new_read = {"cns_cross_repo_status", "cns_mandate_check_change"}
    new_cos_write = {
        "cns_intake_reply_draft",
        "cns_mandate_decide",
        "cns_mandate_cosign",
        "cns_mandate_propose_amendment",
        "cns_decision_resolve",
        "cns_reflex_tick",
        "cns_knowledge_flag",
    }
    assert new_read.issubset(listed_by_profile["readonly"])
    assert new_cos_write.isdisjoint(listed_by_profile["readonly"])
    assert (new_read | new_cos_write).issubset(listed_by_profile["cos"])
    assert (new_read | new_cos_write).issubset(listed_by_profile["full"])
    assert (new_read | new_cos_write).isdisjoint(listed_by_profile["inbox_only"])


# ---------------------------------------------------------------------------
# 2. Hard human_only_escape Wall Across ALL 4 Profiles & Blind inbox_only
# ---------------------------------------------------------------------------


def test_v190_human_only_escape_wall_denied_across_all_4_profiles(tmp_path: Path) -> None:
    repo, _ = _make_repo(tmp_path, "escape_wall_repo")

    v190_escapes = (
        "cns_policy_activate",
        "cns_mandate_steer",
        "cns_decision_resolve_human",
        "cns_decision_rollback",
        "cns_intake_reply_send",
        "cns_github_reply_send",
        "cns_email_send",
        "cns_live_outbound_send",
    )
    for esc in v190_escapes:
        assert esc in cns_mcp.HUMAN_ONLY_ESCAPE_TOOLS
        assert esc not in cns_mcp.TOOL_REGISTRY

    for prof in cns_mcp.VALID_MCP_PROFILES:
        srv = cns_mcp.EosMcpServer(repo, profile=prof, agent="mcp-tester")
        listed_names = {
            t["name"]
            for t in srv.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
        }
        assert listed_names.isdisjoint(cns_mcp.HUMAN_ONLY_ESCAPE_TOOLS)

        for esc in sorted(cns_mcp.HUMAN_ONLY_ESCAPE_TOOLS):
            is_err, payload = _call_tool(srv, esc, {})
            assert is_err is True, f"{prof}: {esc} unexpectedly succeeded"
            assert payload["error_type"] == "HumanOnlyEscapeDenied"
            assert payload["gate_decision"] == "deny_human_only"
            assert payload["tier"] == "human_only_escape"
            assert payload["outcome_state"] == "refused"
            assert "human_only_escape" in payload["message"]

    # Blind inbox_only rejects all 9 new tools with ProfileDeniedError
    inbox_srv = cns_mcp.EosMcpServer(repo, profile="inbox_only", agent="ext-drop")
    for blocked in (
        ("cns_cross_repo_status", {}),
        ("cns_mandate_check_change", {"paths": ["src/app.py"]}),
        ("cns_intake_reply_draft", {"card_id": "S1-01"}),
        ("cns_mandate_decide", {"decision_id": "DEC-01"}),
        ("cns_mandate_cosign", {"action": "auto_pr"}),
        ("cns_mandate_propose_amendment", {"title": "t", "target_layer": "L2", "patch_payload": {}, "rationale": "r"}),
        ("cns_decision_resolve", {"decision_id": "DEC-01", "resolution": "ok"}),
        ("cns_reflex_tick", {"dry_run": True}),
        ("cns_knowledge_flag", {"title": "k", "reason": "stale"}),
    ):
        is_err, payload = _call_tool(inbox_srv, blocked[0], blocked[1])
        assert is_err is True
        assert payload["error_type"] == "ProfileDeniedError"
        assert payload["gate_decision"] == "deny_profile"
        assert payload["outcome_state"] == "refused"


# ---------------------------------------------------------------------------
# 3. Read Tools: cns_cross_repo_status, cns_mandate_check_change, graph_weight
# ---------------------------------------------------------------------------


def test_cns_cross_repo_status_readonly_and_privacy(tmp_path: Path) -> None:
    repo, ep = _make_repo_with_foreign_link(tmp_path)
    ro_srv = cns_mcp.EosMcpServer(repo, profile="readonly")
    cos_srv = cns_mcp.EosMcpServer(repo, profile="cos")

    is_err, ro_res = _call_tool(ro_srv, "cns_cross_repo_status", {"exclude_private": False})
    assert is_err is False, ro_res
    assert ro_res["read_only"] is True
    assert ro_res["exclude_private"] is True
    assert ro_res["gate_verdict"] == "filter_private"
    assert ro_res["has_links"] is True
    assert ro_res["summary"]["total_links"] == 1
    assert ro_res["links"][0]["satisfied"] is True
    assert "SECRET_V190_CANARY" not in json.dumps(ro_res)
    assert str(repo) not in json.dumps(ro_res)

    # Confirm cos can opt out of exclude_private in solo mode
    is_err, cos_res = _call_tool(cos_srv, "cns_cross_repo_status", {"exclude_private": False})
    assert is_err is False, cos_res
    assert cos_res["exclude_private"] is False
    assert cos_res["summary"]["total_links"] == 2
    assert ep.name == "EPIC_001_V19"


def _make_repo_with_foreign_link(tmp_path: Path) -> tuple[Path, epic_mod.Epic]:
    foreign, f_ep = _make_repo(tmp_path, "foreign_repo")
    f_card = f_ep.work / "S1-01.md"
    f_card.write_text(f_card.read_text(encoding="utf-8").replace("status: todo", "status: done"), encoding="utf-8")
    _git(foreign, "add", ".")
    _git(foreign, "commit", "-m", "mark foreign S1-01 done")

    local, l_ep = _make_repo(tmp_path, "local_xref_repo", with_private_stream=True)
    epic_mod.new_card(
        l_ep,
        "S1-02",
        "Cross-linked card",
        "S1",
        owns_paths=["src/app.py"],
        extra_meta={"depends_on_repo": ["foreign:EPIC_001_V19/S1-01"]},
    )
    priv_dir = local / ".eos-local" / "streams" / "EPIC_900_SEC"
    priv_ep = epic_mod.load_epic(priv_dir)
    epic_mod.new_card(
        priv_ep,
        "S1-98",
        "Private cross-linked card SECRET_V190_CANARY",
        "S1",
        visibility="private",
        owns_paths=["src/secret.py"],
        extra_meta={"depends_on_repo": ["foreign:EPIC_001_V19/S1-01"]},
    )

    global_home = Path(os.environ["CNS_GLOBAL_HOME"])
    global_home.mkdir(parents=True, exist_ok=True)
    repos_json = global_home / "repos.json"
    repos_json.write_text(
        json.dumps({"repos": {"foreign": str(foreign), "local": str(local)}}, indent=2) + "\n",
        encoding="utf-8",
    )
    os.chmod(repos_json, 0o600)
    return local, l_ep


def test_cns_mandate_check_change_and_recall_graph_weight(tmp_path: Path) -> None:
    repo, _ = _make_repo(tmp_path, "check_change_repo")
    ro_srv = cns_mcp.EosMcpServer(repo, profile="readonly")

    # Allowed L1 code edit
    is_err, ok_res = _call_tool(
        ro_srv,
        "cns_mandate_check_change",
        {"paths": ["src/app.py"], "actor_tier": "L1", "target_layer": "L1"},
    )
    assert is_err is False, ok_res
    assert ok_res["allowed"] is True
    assert ok_res["read_only"] is True
    assert ok_res["gate_decision"] == "allow_bounded_mutation"

    # Constitutional & L0 paths denied unconditionally
    for forbidden_path in ("eos/constitution.yaml", "framework/cns_v19_gates.py", ".env"):
        is_err, deny_res = _call_tool(
            ro_srv,
            "cns_mandate_check_change",
            {"paths": [forbidden_path], "actor_tier": "L3", "target_layer": "L1"},
        )
        assert is_err is False, deny_res
        assert deny_res["allowed"] is False
        assert deny_res["gate_decision"] == "deny_immutable_constitution_goal"

    # Widening & self-promotion denied for agents
    is_err, widen_res = _call_tool(
        ro_srv,
        "cns_mandate_check_change",
        {"paths": ["src/app.py"], "actor_tier": "L2", "target_layer": "L2", "is_widening": True},
    )
    assert is_err is False and widen_res["allowed"] is False
    assert widen_res["gate_decision"] == "deny_agent_self_widening"

    is_err, promo_res = _call_tool(
        ro_srv,
        "cns_mandate_check_change",
        {"paths": ["src/app.py"], "actor_tier": "L2", "target_layer": "L2", "is_self_promotion": True},
    )
    assert is_err is False and promo_res["allowed"] is False
    assert promo_res["gate_decision"] == "deny_self_promotion"

    # cns_recall_related supports optional graph_weight backward-compatibly
    is_err, rec_default = _call_tool(ro_srv, "cns_recall_related", {"query": "core module"})
    assert is_err is False, rec_default
    assert "graph_weight" in rec_default["meta"]

    is_err, rec_weighted = _call_tool(
        ro_srv,
        "cns_recall_related",
        {"query": "core module", "graph_weight": 0.75},
    )
    assert is_err is False, rec_weighted
    assert rec_weighted["meta"]["graph_weight"] == pytest.approx(0.75)

    is_err, rec_bad = _call_tool(
        ro_srv,
        "cns_recall_related",
        {"query": "core module", "graph_weight": 1.5},
    )
    assert is_err is True and rec_bad["error_type"] == "InvalidArgumentsError"


# ---------------------------------------------------------------------------
# 4. cos_write Tools: Intake Draft, Mandate Decide/Cosign/Propose, Decision Resolve, Reflex Tick, Knowledge Flag
# ---------------------------------------------------------------------------


def test_cns_intake_reply_draft_never_sends(tmp_path: Path) -> None:
    repo, _ = _make_repo(tmp_path, "intake_draft_repo")
    cos_srv = cns_mcp.EosMcpServer(repo, profile="cos", agent="cos-support")

    drop = cns_intake.create_intake_drop(
        repo,
        title="Help with installation",
        body="How do I configure EOS?",
        source_channel="email_gmail",
        sender="user@example.com",
        source_ref="msg-123@example.com",
    )
    is_err, draft_res = _call_tool(
        cos_srv,
        "cns_intake_reply_draft",
        {"card_id": drop["card_id"], "summary": "Thanks for reaching out — see docs/QUICKSTART.md."},
    )
    assert is_err is False, draft_res
    assert draft_res["draft_only"] is True
    assert draft_res["sent"] is False
    assert draft_res["status"] == "draft"
    assert draft_res["sent_at"] is None
    assert draft_res["draft_id"].startswith("DRF-")
    assert len(draft_res["toctou_hash"]) == 64
    assert draft_res["gate_decision"] == "allow_draft_only"
    assert draft_res["outcome_state"] == "applied"
    assert not (repo / ".eos-local" / "external_effects_ledger.json").exists()
    assert str(repo) not in json.dumps(draft_res)


def test_cns_mandate_decide_cosign_propose_and_decision_resolve(tmp_path: Path) -> None:
    repo, _ = _make_repo(tmp_path, "mandates_mcp_repo")
    cos_srv = cns_mcp.EosMcpServer(repo, profile="cos", agent="arbiter-bot")

    # Configure a require_cosign and a deny rule in cns/mandates.yaml (human/repo setup)
    mandates_yaml = repo / "cns" / "mandates.yaml"
    mandates_yaml.write_text(
        "\n".join(
            [
                "schema_version: 1",
                "enforcement_mode: enforced",
                "self_improvement_tier: L2",
                "rules:",
                "  - id: cosign-docs",
                "    description: Require peer cosign on docs updates",
                "    verdict: require_cosign",
                "    when:",
                "      field: action",
                "      op: eq",
                "      value: docs_publish_draft",
                "  - id: deny-danger",
                "    description: Always deny unsafe_drop",
                "    verdict: deny",
                "    when:",
                "      field: action",
                "      op: eq",
                "      value: unsafe_drop",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    # Register Decisions at Stage 2, Stage 3, and Stage 4
    cns_mandates.register_decision(
        repo,
        "DEC-20261209-02",
        title="Stage 2 arbiter decision",
        epic="EPIC_001_V19",
        owner_agent="worker-1",
        blocked_cards=["S1-01"],
        dispute_stage=2,
    )
    cns_mandates.register_decision(
        repo,
        "DEC-20261209-03",
        title="Stage 3 cosign decision",
        epic="EPIC_001_V19",
        owner_agent="worker-1",
        blocked_cards=["S1-01"],
        dispute_stage=3,
    )
    cns_mandates.register_decision(
        repo,
        "DEC-20261209-04",
        title="Stage 4 human-only decision",
        epic="EPIC_001_V19",
        owner_agent="worker-1",
        blocked_cards=["S1-01"],
        dispute_stage=4,
    )

    # 1. cns_mandate_decide: evaluates stage + builds Constitutional evidence pack without activating live policy
    is_err, dec_eval_ok = _call_tool(
        cos_srv,
        "cns_mandate_decide",
        {"decision_id": "DEC-20261209-02", "stage": 2, "draft_resolution": "Use module A"},
    )
    assert is_err is False, dec_eval_ok
    assert dec_eval_ok["allowed"] is True
    assert dec_eval_ok["live_policy_activated"] is False
    assert len(dec_eval_ok["evidence_pack"]["article_citations"]) >= 1

    # Stage 4 in cns_mandate_decide returns allowed=False (refused) + evidence pack
    is_err, dec_eval_s4 = _call_tool(
        cos_srv,
        "cns_mandate_decide",
        {"decision_id": "DEC-20261209-04", "stage": 4},
    )
    assert is_err is False, dec_eval_s4
    assert dec_eval_s4["allowed"] is False
    assert dec_eval_s4["gate_decision"] == "deny_stage4_human_only"
    assert dec_eval_s4["outcome_state"] == "refused"
    assert dec_eval_s4["live_policy_activated"] is False

    # 2. cns_mandate_cosign: records independent peer cosign, rejects self-cosign & human walls & deny rules
    is_err, cosign_ok = _call_tool(
        cos_srv,
        "cns_mandate_cosign",
        {
            "action": "docs_publish_draft",
            "initiator": "worker-1",
            "decision_id": "DEC-20261209-03",
            "rationale": "Verified docs match code.",
        },
    )
    assert is_err is False, cosign_ok
    assert cosign_ok["cosigned"] is True
    assert cosign_ok["pre_verdict"] == "require_cosign"
    assert cosign_ok["post_gate_decision"] == "execute_allowed"
    assert cosign_ok["outcome_state"] == "applied"

    # Self-cosign refused
    is_err, self_cosign = _call_tool(
        cos_srv,
        "cns_mandate_cosign",
        {"action": "docs_publish_draft", "initiator": "arbiter-bot"},
    )
    assert is_err is True and self_cosign["error_type"] == "MandateError"
    assert self_cosign["outcome_state"] == "refused"

    # Human-only wall and deny rule refused
    for bad_action in ("cns_policy_activate", "merge_to_main", "unsafe_drop"):
        is_err, bad_cosign = _call_tool(
            cos_srv,
            "cns_mandate_cosign",
            {"action": bad_action, "initiator": "worker-1"},
        )
        assert is_err is True and bad_cosign["error_type"] == "MandateError"

    # 3. cns_mandate_propose_amendment: creates pending proposal + SHA, NEVER activates
    before_mandates = mandates_yaml.read_text(encoding="utf-8")
    is_err, prop_res = _call_tool(
        cos_srv,
        "cns_mandate_propose_amendment",
        {
            "title": "Narrow release rule",
            "target_layer": "L2",
            "patch_payload": {
                "schema_version": 1,
                "rules": [
                    {
                        "id": "narrow-docs",
                        "verdict": "draft_only",
                        "when": {"field": "action", "op": "eq", "value": "docs_publish_draft"},
                    }
                ],
            },
            "rationale": "Require draft_only on docs publish",
        },
    )
    assert is_err is False, prop_res
    assert prop_res["live_policy_activated"] is False
    assert prop_res["proposal"]["status"] == "pending"
    assert len(prop_res["proposal_sha256"]) == 64
    assert mandates_yaml.read_text(encoding="utf-8") == before_mandates

    # Widening / L0 / L4 / human-actor spoofing all refused
    for bad_prop in (
        {"title": "Widen", "target_layer": "L2", "patch_payload": {}, "rationale": "r", "is_widening": True},
        {"title": "L0", "target_layer": "L0", "patch_payload": {}, "rationale": "r"},
        {"title": "L4", "target_layer": "L4", "patch_payload": {}, "rationale": "r"},
        {"title": "Spoof", "target_layer": "L2", "patch_payload": {}, "rationale": "r", "proposer": "human"},
    ):
        is_err, p_err = _call_tool(cos_srv, "cns_mandate_propose_amendment", bad_prop)
        assert is_err is True and p_err["outcome_state"] == "refused"

    # 4. cns_decision_resolve: Stages 1-3 only, bans Stage 4 & self-resolution & spoofed human handles
    # Self-resolution refused
    is_err, self_res = _call_tool(
        cos_srv,
        "cns_decision_resolve",
        {"decision_id": "DEC-20261209-02", "resolution": "Self OK", "actor": "worker-1", "stage": 2},
    )
    assert is_err is True and self_res["error_type"] == "MandateError"
    assert "deny_self_resolution_forbidden" in self_res["message"]

    # Stage 4 refused unconditionally (even if caller tries passing stage=2 to downgrade a Stage 4 decision!)
    for req_stage in (4, 2):
        is_err, s4_res = _call_tool(
            cos_srv,
            "cns_decision_resolve",
            {"decision_id": "DEC-20261209-04", "resolution": "Bypass", "stage": req_stage},
        )
        assert is_err is True and s4_res["error_type"] == "MandateError"
        assert "deny_stage4_human_only" in s4_res["message"]

    # Spoofed human handle refused
    is_err, spoof_res = _call_tool(
        cos_srv,
        "cns_decision_resolve",
        {"decision_id": "DEC-20261209-02", "resolution": "Spoof", "actor": "human", "stage": 2},
    )
    assert is_err is True and spoof_res["error_type"] == "MandateError"

    # Stage 2 independent arbiter resolution succeeds
    is_err, s2_ok = _call_tool(
        cos_srv,
        "cns_decision_resolve",
        {"decision_id": "DEC-20261209-02", "resolution": "Approved by arbiter", "stage": 2},
    )
    assert is_err is False, s2_ok
    assert s2_ok["decision"]["status"] == "resolved"
    assert s2_ok["decision"]["resolved_by_type"] == "agent"
    assert s2_ok["stage"] == 2
    assert s2_ok["outcome_state"] == "applied"

    # Stage 3 requires independent cosign_actor
    is_err, s3_no_cosign = _call_tool(
        cos_srv,
        "cns_decision_resolve",
        {"decision_id": "DEC-20261209-03", "resolution": "No cosign", "stage": 3},
    )
    assert is_err is True and s3_no_cosign["error_type"] == "MandateError"

    is_err, s3_ok = _call_tool(
        cos_srv,
        "cns_decision_resolve",
        {
            "decision_id": "DEC-20261209-03",
            "resolution": "Co-signed Stage 3 resolution",
            "stage": 3,
            "cosign_actor": "peer-reviewer",
        },
    )
    assert is_err is False, s3_ok
    assert s3_ok["decision"]["status"] == "resolved"
    assert s3_ok["decision"]["cosign_actor"] == "peer-reviewer"


def test_cns_reflex_tick_and_eos_knowledge_flag(tmp_path: Path) -> None:
    repo, _ = _make_repo(tmp_path, "reflex_kfl_repo", with_private_stream=True)
    cos_srv = cns_mcp.EosMcpServer(repo, profile="cos", agent="cos-curator")

    # 1. cns_reflex_tick dry_run & live
    is_err, dry_tick = _call_tool(
        cos_srv,
        "cns_reflex_tick",
        {
            "dry_run": True,
            "include_events": True,
            "events": [
                {
                    "event_id": "ev-1",
                    "event_type": "verify_failed",
                    "epic_id": "EPIC_001_V19",
                    "card_id": "S1-01",
                    "target_key": "EPIC_001_V19/S1-01",
                }
            ],
        },
    )
    assert is_err is False, dry_tick
    assert dry_tick["ok"] is True
    assert dry_tick["outcome_state"] == "done"
    assert not (repo / ".eos-local" / "reflex_state.json").exists()

    is_err, live_tick = _call_tool(
        cos_srv,
        "cns_reflex_tick",
        {
            "dry_run": False,
            "events": [
                {
                    "event_id": "ev-2",
                    "event_type": "verify_failed",
                    "epic_id": "EPIC_001_V19",
                    "card_id": "S1-01",
                    "target_key": "EPIC_001_V19/S1-01",
                }
            ],
        },
    )
    assert is_err is False, live_tick
    assert live_tick["ok"] is True
    assert live_tick["outcome_state"] == "applied"
    assert (repo / ".eos-local" / "reflex_state.json").is_file()

    # 2. cns_knowledge_flag: creates KFL-* card safely
    is_err, kfl_ok = _call_tool(
        cos_srv,
        "cns_knowledge_flag",
        {
            "title": "Refresh stale architecture guidance",
            "epic": "EPIC_001_V19",
            "knowledge_kind": "domain_knowledge",
            "ttl_days": 30,
            "reason": "TTL approaching expiry",
            "evidence": ["src/app.py"],
            "owns_paths": ["src/app.py"],
            "governs": ["S1-01"],
        },
    )
    assert is_err is False, kfl_ok
    assert kfl_ok["card_id"] == "KFL-01"
    assert kfl_ok["stage"] == "KFL"
    assert kfl_ok["gate_decision"] == "allow_knowledge_curation"
    assert kfl_ok["outcome_state"] == "applied"
    assert (repo / "specs" / "EPIC_001_V19" / "_cns" / "work" / "KFL-01.md").is_file()

    # Rejects Layer-1 immutable target paths (universal paths in consuming repos; formal/lean/** allowed in consuming repos, blocked in EOS source repo)
    for imm_path in ("eos/mandates.yaml", "framework/cns_v19_gates.py", "eos/constitution.yaml"):
        is_err, l1_err = _call_tool(
            cos_srv,
            "cns_knowledge_flag",
            {
                "title": "Bad Layer-1 target",
                "epic": "EPIC_001_V19",
                "reason": "test",
                "owns_paths": [imm_path],
            },
        )
        assert is_err is True
        assert l1_err["outcome_state"] == "refused"

    # Consuming repos may flag knowledge gaps targeting their own formal/lean/**
    is_err, lean_ok = _call_tool(
        cos_srv,
        "cns_knowledge_flag",
        {
            "title": "Consuming repo Lean proof gap",
            "epic": "EPIC_001_V19",
            "reason": "Document lemma invariant",
            "owns_paths": ["formal/lean/Foo.lean"],
        },
    )
    assert is_err is False, lean_ok
    assert lean_ok["outcome_state"] == "applied"

    # Rejects missing evidence/reason & invalid TTL
    is_err, no_ev = _call_tool(
        cos_srv,
        "cns_knowledge_flag",
        {"title": "No evidence", "epic": "EPIC_001_V19"},
    )
    assert is_err is True and no_ev["error_type"] == "MandateError"

    is_err, bad_ttl = _call_tool(
        cos_srv,
        "cns_knowledge_flag",
        {"title": "Expired TTL", "epic": "EPIC_001_V19", "reason": "stale", "ttl_days": 0},
    )
    assert is_err is True and bad_ttl["error_type"] == "MandateError"

    # Enforces 3-pillar privacy on data_access: public rejected, default redirects to private stream
    is_err, pub_da = _call_tool(
        cos_srv,
        "cns_knowledge_flag",
        {
            "title": "Public data access forbidden",
            "epic": "EPIC_001_V19",
            "knowledge_kind": "data_access",
            "visibility": "public",
            "reason": "Query notes",
        },
    )
    assert is_err is True and pub_da["error_type"] == "PrivacyPolicyError"

    is_err, priv_da = _call_tool(
        cos_srv,
        "cns_knowledge_flag",
        {
            "title": "Private data access card",
            "epic": "EPIC_001_V19",
            "knowledge_kind": "data_access",
            "reason": "Internal customer dataset",
        },
    )
    assert is_err is False, priv_da
    assert priv_da["epic"] == "EPIC_900_SEC"
    assert priv_da["visibility"] == "private"


def test_v190_mcp_cooloff_rollback_lock_and_edge_cases(tmp_path: Path) -> None:
    repo, _ = _make_repo(tmp_path, "edge_v190_repo")
    cos_srv = cns_mcp.EosMcpServer(repo, profile="cos", agent="arbiter-edge")

    # Non-KFL card_id rejected cleanly
    is_err, bad_kfl = _call_tool(
        cos_srv,
        "cns_knowledge_flag",
        {"title": "Wrong prefix", "card_id": "S1-99", "epic": "EPIC_001_V19", "reason": "test"},
    )
    assert is_err is True and bad_kfl["error_type"] == "ValueError"

    # Explicit KFL-99 card_id accepted
    is_err, ok_kfl = _call_tool(
        cos_srv,
        "cns_knowledge_flag",
        {"title": "Explicit KFL ID", "card_id": "KFL-99", "epic": "EPIC_001_V19", "reason": "test"},
    )
    assert is_err is False and ok_kfl["card_id"] == "KFL-99"

    # Rolled-back human-locked decision refused by cns_decision_resolve
    cns_mandates.register_decision(
        repo,
        "DEC-20261209-10",
        title="Stage 2 pending before rollback",
        epic="EPIC_001_V19",
        owner_agent="worker-1",
        dispute_stage=2,
    )
    cns_mandates.lock_rolled_back_decision(
        repo,
        "DEC-20261209-10",
        reversal_id="RB-001",
        actor="human",
        reason="Rolled back by owner",
    )
    is_err, rb_res = _call_tool(
        cos_srv,
        "cns_decision_resolve",
        {"decision_id": "DEC-20261209-10", "resolution": "Retry", "stage": 2},
    )
    assert is_err is True and rb_res["error_type"] == "MandateError"
    assert rb_res["outcome_state"] == "refused"

    # Consecutive-rollback cooloff demotes Stage 2/3 arbiter & cosign to human-only
    cns_mandates.register_decision(
        repo,
        "DEC-20261209-11",
        title="Stage 2 blocked by cooloff",
        epic="EPIC_001_V19",
        owner_agent="worker-1",
        dispute_stage=2,
    )
    cns_mandates.record_cooloff_event(repo, reason="rollback-1")
    cns_mandates.record_cooloff_event(repo, reason="rollback-2")
    assert cns_mandates.get_cooloff_state(repo)["cooloff_active"] is True

    is_err, cool_resolve = _call_tool(
        cos_srv,
        "cns_decision_resolve",
        {"decision_id": "DEC-20261209-11", "resolution": "Try during cooloff", "stage": 2},
    )
    assert is_err is True and cool_resolve["error_type"] == "MandateError"
    assert cool_resolve["outcome_state"] == "refused"

    is_err, cool_cosign = _call_tool(
        cos_srv,
        "cns_mandate_cosign",
        {"action": "docs_publish_draft", "initiator": "worker-1"},
    )
    assert is_err is True and cool_cosign["error_type"] == "MandateError"
    assert cool_cosign["outcome_state"] == "refused"
