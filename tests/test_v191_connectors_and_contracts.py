"""Offline deterministic contract tests for EOS v1.9.1 S2-02 (Connectors, APIs, Presets, FinOps, Webhooks, CI & Packaging)."""

from __future__ import annotations

import base64
import gzip
import importlib.util
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (ROOT, FRAMEWORK, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import cns_acp  # noqa: E402
import cns_board  # noqa: E402
import cns_chat_store  # noqa: E402
import cns_config  # noqa: E402
import cns_device  # noqa: E402
import cns_finops_parsers  # noqa: E402
import cns_init  # noqa: E402
import cns_mcp  # noqa: E402
import cns_webhooks  # noqa: E402
from cns_version import CNS_VERSION  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402
import install_plugin as install_plugin_mod  # noqa: E402
from modules.github_bridge import bridge as gh_bridge, hooks as gh_hooks  # noqa: E402
from modules.releases import hooks as rel_hooks  # noqa: E402
from modules.trackers import bridge as trk_bridge, observability as trk_obs  # noqa: E402


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_repo(
    tmp_path: Path,
    name: str = "contract_repo",
    *,
    modules: tuple[str, ...] = ("github_bridge", "trackers", "releases"),
    multi_user: bool = False,
    with_private: bool = False,
) -> tuple[Path, epic_mod.Epic, epic_mod.Epic | None]:
    repo = tmp_path / name
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Alice")
    _git(repo, "config", "user.email", "alice@example.com")
    _git(repo, "config", "commit.gpgsign", "false")

    install_mod.install(repo, modules=modules)
    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg_lines = [cfg_path.read_text(encoding="utf-8").rstrip()]
    if with_private:
        (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\ninternal/private/\n", encoding="utf-8")
        cfg_lines.extend(
            [
                "streams:",
                "  - id: epics",
                "    kind: cns_epics",
                "    path: specs",
                "    private: false",
                "  - id: secret-ops",
                "    kind: epics_dir",
                "    path: internal/private",
                "    private: true",
            ]
        )
    if multi_user:
        cfg_lines.extend(
            [
                "team:",
                "  mode: multi_user",
                "  leader: alice",
                "  messaging_policy: all_authorized",
                "  require_signed_board: false",
                "  members:",
                "    - uid: alice",
                "      handle: alice",
                "      role: leader",
                "      git_emails: [alice@example.com]",
                "    - uid: bob",
                "      handle: bob",
                "      role: member",
                "      git_emails: [bob@example.com]",
            ]
        )
    cfg_path.write_text("\n".join(cfg_lines) + "\n", encoding="utf-8")
    if multi_user:
        ident = repo / ".eos-local" / "identity.json"
        ident.parent.mkdir(parents=True, exist_ok=True)
        ident.write_text(json.dumps({"uid": "bob", "handle": "bob", "role": "member"}), encoding="utf-8")

    pub_dir = repo / "specs" / "EPIC_001_CON"
    epic_mod.init_epic(pub_dir, "EPIC_001_CON", "Public Contract Epic", light=False, scope="Public scope")
    pub_ep = epic_mod.load_epic(pub_dir)
    epic_mod.new_card(
        pub_ep,
        "S1-01",
        "Public baseline card",
        "S1",
        owns_paths=["src/app.py"],
        scope="Work on src/app.py",
        created_by="alice" if multi_user else None,
    )

    priv_ep: epic_mod.Epic | None = None
    if with_private:
        priv_dir = repo / "internal" / "private" / "EPIC_999_PRV"
        epic_mod.init_epic(priv_dir, "EPIC_999_PRV", "Secret Private Epic", light=False, scope="Top secret")
        priv_ep = epic_mod.load_epic(priv_dir)
        epic_mod.new_card(
            priv_ep,
            "REL-99",
            "Secret private release SECRET_CON_CANARY",
            "REL",
            owns_paths=["internal/private/rel.md"],
            scope="Confidential release SECRET_CON_CANARY",
        )
        epic_mod.new_card(
            priv_ep,
            "INC-99",
            "Secret private incident SECRET_CON_CANARY",
            "INC",
            owns_paths=["internal/private/inc.md"],
            scope="Confidential incident SECRET_CON_CANARY",
        )

    _git(repo, "add", "src", "cns", "specs")
    _git(repo, "commit", "-m", "initial")
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    return repo, pub_ep, priv_ep


# ---------------------------------------------------------------------------
# 1. PROVIDER_CATALOG Presets & Chat Settings
# ---------------------------------------------------------------------------


def test_provider_catalog_all_11_llm_presets_and_env_only_storage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CNS_GLOBAL_SETTINGS_PATH", str(tmp_path / "global_settings.json"))
    expected = {
        "ollama": ("openai_compat", "http://127.0.0.1:11434/v1", "", "qwen2.5:14b", False),
        "lmstudio": ("openai_compat", "http://127.0.0.1:1234/v1", "", "local-model", False),
        "openrouter": ("openai_compat", "https://openrouter.ai/api/v1", "OPENROUTER_API_KEY", "openai/gpt-4.1-mini", True),
        "openai": ("openai_compat", "https://api.openai.com/v1", "OPENAI_API_KEY", "gpt-4.1-mini", True),
        "anthropic": ("anthropic", "https://api.anthropic.com/v1", "ANTHROPIC_API_KEY", "claude-sonnet-4-20250514", True),
        "gemini": ("gemini", "https://generativelanguage.googleapis.com/v1beta", "GEMINI_API_KEY", "gemini-2.5-flash", True),
        "deepseek": ("openai_compat", "https://api.deepseek.com/v1", "DEEPSEEK_API_KEY", "deepseek-chat", True),
        "xai": ("openai_compat", "https://api.x.ai/v1", "XAI_API_KEY", "grok-3-mini", True),
        "groq": ("openai_compat", "https://api.groq.com/openai/v1", "GROQ_API_KEY", "llama-3.3-70b-versatile", True),
        "mistral": ("openai_compat", "https://api.mistral.ai/v1", "MISTRAL_API_KEY", "mistral-small-latest", True),
        "openai_compat": ("openai_compat", "http://127.0.0.1:8000/v1", "CNS_CUSTOM_API_KEY", "custom-model", False),
    }
    assert cns_chat_store.PROVIDER_CATALOG[0]["id"] == "local"
    assert len(cns_chat_store.PROVIDER_CATALOG) == 12
    for pid, (kind, url, key_env, model, req_key) in expected.items():
        spec = cns_chat_store.PROVIDER_MAP[pid]
        assert spec["kind"] == kind
        assert spec["default_base_url"] == url
        assert spec["default_api_key_env"] == key_env
        assert spec["default_model"] == model
        assert spec["requires_key"] is req_key
        assert isinstance(spec["supports_reasoning"], bool)
        assert isinstance(spec["supports_streaming"], bool)

    repo = tmp_path / "chat_repo"
    repo.mkdir()
    for pid in ("deepseek", "xai", "groq", "mistral"):
        saved = cns_chat_store.save_settings(repo, {"provider": pid}, scope="global")
        assert saved["provider"] == pid
        assert saved["api_key_env"] == expected[pid][2]
        assert saved["base_url"] == expected[pid][1]
        assert saved["model"] == expected[pid][3]
        with pytest.raises(ValueError, match="environment variable name"):
            cns_chat_store.save_settings(repo, {"provider": pid, "api_key_env": "sk-raw-secret-12345"}, scope="global")

    monkeypatch.setenv("CNS_CHAT_PROVIDER", "groq")
    monkeypatch.setenv("CNS_CHAT_API_KEY_ENV", "CUSTOM_GROQ_KEY")
    monkeypatch.setenv("CUSTOM_GROQ_KEY", "gsk_test_env_value")
    loaded = cns_chat_store.load_settings(repo)
    assert loaded["provider"] == "groq"
    assert loaded["api_key_env"] == "CUSTOM_GROQ_KEY"
    assert loaded["api_key_present"] is True
    assert loaded["source"] == "env"


# ---------------------------------------------------------------------------
# 2. ACP, MCP (codex, owner_readonly, wheel fallback) & cns_init
# ---------------------------------------------------------------------------


def test_acp_owner_readonly_and_inbox_only_modes_no_keyerror(tmp_path: Path) -> None:
    repo, _pub, _priv = _init_repo(tmp_path, "acp_modes_repo", with_private=True)

    # owner_readonly server boots cleanly and sees private resources in solo local mode
    oro = cns_acp.AcpServer(repo, mode="owner_readonly")
    oro.handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    s_oro = oro.handle_message({"jsonrpc": "2.0", "id": 2, "method": "session/new", "params": {"mode": "owner_readonly"}})
    assert s_oro["result"]["mode"] == "owner_readonly"
    assert s_oro["result"]["privacy_gate_verdict"] == "allow_private_local"

    # Cannot escalate owner_readonly -> cos; requesting narrower inbox_only stays inbox_only (SEC-03)
    s_clamp_cos = oro.handle_message({"jsonrpc": "2.0", "id": 3, "method": "session/new", "params": {"mode": "cos"}})
    assert s_clamp_cos["result"]["mode"] == "owner_readonly"
    s_clamp_inb = oro.handle_message({"jsonrpc": "2.0", "id": 4, "method": "session/new", "params": {"mode": "inbox_only"}})
    assert s_clamp_inb["result"]["mode"] == "inbox_only"

    # inbox_only server boots cleanly, denies resources, allows cns_intake_add and creator-scoped cns_intake_resolve only
    inb = cns_acp.AcpServer(repo, mode="inbox_only")
    inb.handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    s_inb = inb.handle_message({"jsonrpc": "2.0", "id": 2, "method": "session/new", "params": {"mode": "full"}})
    assert s_inb["result"]["mode"] == "inbox_only"
    sid = s_inb["result"]["sessionId"]
    tools = inb.handle_message({"jsonrpc": "2.0", "id": 3, "method": "eos/tools/list", "params": {"sessionId": sid}})
    assert [t["name"] for t in tools["result"]["tools"]] == ["cns_intake_add", "cns_intake_resolve"]
    res_err = inb.handle_message({"jsonrpc": "2.0", "id": 4, "method": "eos/resources/read", "params": {"sessionId": sid, "uri": "cns://overview"}})
    assert res_err["error"]["code"] == cns_acp.ACP_ERROR_POLICY_REFUSAL


def test_mcp_codex_preset_owner_readonly_resources_and_init_next_steps(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, pub_ep, _priv_ep = _init_repo(tmp_path, "mcp_con_repo", with_private=True)

    assert "codex" in cns_mcp.MCP_CLIENT_SPECS
    codex_cfg = cns_mcp.build_mcp_client_config(repo, profile="cos", client="codex")
    assert "mcp_servers" in codex_cfg
    assert "--profile" in codex_cfg["mcp_servers"]["swarmcns"]["args"]
    toml_txt = cns_mcp.format_mcp_client_config(repo, profile="cos", client="codex")
    assert "[mcp_servers.swarmcns]" in toml_txt
    goose_yaml = cns_mcp.format_mcp_client_config(repo, profile="cos", client="goose")
    assert yaml.safe_load(goose_yaml)["extensions"]["swarmcns"]["type"] == "stdio"

    # Wheel fallback when CNS_PACKAGE_INSTALL=1 and no ~/.eos/bin/eos
    monkeypatch.setenv("CNS_PACKAGE_INSTALL", "1")
    monkeypatch.setattr(cns_mcp.shutil, "which", lambda name: "/usr/local/bin/eos" if name == "eos" else None)
    wheel_cfg = cns_mcp.build_mcp_client_config(repo, profile="cos", client="codex")
    assert wheel_cfg["mcp_servers"]["swarmcns"]["command"] == "/usr/local/bin/eos"
    monkeypatch.delenv("CNS_PACKAGE_INSTALL", raising=False)

    # owner_readonly resources/read reads private streams when exclude_private param is omitted,
    # whereas readonly strictly filters private streams.
    oro_srv = cns_mcp.EosMcpServer(repo, profile="owner_readonly")
    ro_srv = cns_mcp.EosMcpServer(repo, profile="readonly")
    oro_ov = json.loads(
        oro_srv.handle_message({"jsonrpc": "2.0", "id": 1, "method": "resources/read", "params": {"uri": "cns://overview"}})["result"]["contents"][0]["text"]
    )
    ro_ov = json.loads(
        ro_srv.handle_message({"jsonrpc": "2.0", "id": 2, "method": "resources/read", "params": {"uri": "cns://overview"}})["result"]["contents"][0]["text"]
    )
    assert "EPIC_999_PRV" in json.dumps(oro_ov)
    assert "EPIC_999_PRV" not in json.dumps(ro_ov)

    # cns_card_read include_brief includes methodology_recommendations
    detail_resp = oro_srv.handle_message(
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "cns_card_read", "arguments": {"epic": pub_ep.name, "card_id": "S1-01", "include_brief": True}}}
    )
    detail_data = json.loads(detail_resp["result"]["content"][0]["text"])
    assert "methodology_recommendations" in detail_data

    # cns_init Next 3 Steps outside --trial
    summary = cns_init.format_init_summary(
        {"status": "applied", "message": "ok", "starter_epic": {"epic_dir": "specs/EPIC_000_CNS", "cards": ["S1-01"]}}
    )
    assert "Next 3 Steps:" in summary
    assert "cns ui --port 8766" in summary


# ---------------------------------------------------------------------------
# 3. GitHub Bridge & Releases Privacy
# ---------------------------------------------------------------------------


def test_github_bridge_graphql_discussions_pagination_reply_and_releases_privacy(tmp_path: Path) -> None:
    repo, pub_ep, _priv_ep = _init_repo(tmp_path, "gh_rel_repo", with_private=True)

    # Releases & GitHub Bridge hooks preserve exclude_private=True
    rel_pub = rel_hooks.site_snapshot(repo, exclude_private=True)
    assert "SECRET_CON_CANARY" not in json.dumps(rel_pub)
    rel_all = rel_hooks.site_snapshot(repo, exclude_private=False)
    assert "SECRET_CON_CANARY" in json.dumps(rel_all)

    gh_pub = gh_hooks.site_snapshot(repo, exclude_private=True)
    assert "EPIC_999_PRV" not in json.dumps(gh_pub)

    seen_calls: list[dict[str, Any]] = []

    def fake_transport(*, url: str, method: str, headers: dict[str, str], json_body: Any = None, **kwargs: Any) -> dict[str, Any]:
        seen_calls.append({"url": url, "method": method, "json_body": json_body})
        if url.endswith("/graphql"):
            q = str((json_body or {}).get("query") or "")
            vars_in = (json_body or {}).get("variables") or {}
            if "addDiscussionComment" in q:
                return {"status": 200, "json": {"data": {"addDiscussionComment": {"comment": {"id": "DC_1", "url": "https://github.com/acme/demo/discussions/7#discussioncomment-1"}}}}}
            if "discussion(number:" in q:
                return {"status": 200, "json": {"data": {"repository": {"discussion": {"id": "D_node_7", "url": "https://github.com/acme/demo/discussions/7"}}}}}
            after = vars_in.get("after")
            if after is None:
                return {
                    "status": 200,
                    "headers": {"X-RateLimit-Remaining": "4999"},
                    "json": {
                        "data": {
                            "repository": {
                                "discussions": {
                                    "pageInfo": {"hasNextPage": True, "endCursor": "cur-1"},
                                    "nodes": [{"id": "D_1", "number": 7, "title": "Disc 1", "body": "Body 1", "url": "https://github.com/acme/demo/discussions/7", "author": {"login": "alice_ext"}}],
                                }
                            }
                        }
                    },
                }
            return {
                "status": 200,
                "headers": {"X-RateLimit-Remaining": "4998"},
                "json": {
                    "data": {
                        "repository": {
                            "discussions": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": [{"id": "D_2", "number": 8, "title": "Disc 2", "body": "Body 2", "url": "https://github.com/acme/demo/discussions/8", "author": {"login": "bob_ext"}}],
                            }
                        }
                    }
                },
            }
        if "/issues?" in url and "page=2" not in url:
            return {
                "status": 200,
                "headers": {"Link": '<https://api.github.com/repos/acme/demo/issues?page=2>; rel="next"', "X-RateLimit-Remaining": "4997"},
                "json": [{"number": 1, "title": "Issue 1", "html_url": "https://github.com/acme/demo/issues/1", "user": {"login": "u1"}, "body": "B1"}],
            }
        if "page=2" in url:
            return {"status": 200, "headers": {"X-RateLimit-Remaining": "4996"}, "json": [{"number": 2, "title": "Issue 2", "html_url": "https://github.com/acme/demo/issues/2", "user": {"login": "u2"}, "body": "B2"}]}
        return {"status": 200, "json": []}

    sync_res = gh_bridge.sync_github_community_inbox(repo, owner_repo="acme/demo", transport_fn=fake_transport, max_items=50)
    assert len(sync_res["drops"]) == 4
    assert sync_res["cursors"]["issues"]["pages"] == 2
    assert sync_res["cursors"]["discussions"]["pages"] == 2
    assert sync_res["rate_limit"]["issues"]["remaining"] == 4996

    # Discussion reply resolves #7 -> GraphQL node ID D_node_7
    reply_body = "Resolved in PR."
    t_hash = gh_bridge.canonical_github_reply_hash("#7", reply_body, visibility="public_github", card_id="S1-01")
    rep_res = gh_bridge.send_github_community_reply(
        repo,
        owner_repo="acme/demo",
        target_kind="discussion_reply",
        target_ref="#7",
        body=reply_body,
        thread_id="github:discussion:acme/demo#7",
        toctou_hash=t_hash,
        human_approved=True,
        card_uid="S1-01",
        transport_fn=fake_transport,
    )
    assert rep_res["posted"] is True
    mutation_calls = [c for c in seen_calls if c["url"].endswith("/graphql") and "addDiscussionComment" in str((c["json_body"] or {}).get("query") or "")]
    assert mutation_calls[-1]["json_body"]["variables"]["discussionId"] == "D_node_7"

    # Draft PR creation
    pr_res = gh_bridge.create_autopilot_draft_pr(
        repo,
        owner_repo="acme/demo",
        card={"id": "S1-01", "title": "Fix bug", "stage": "S1"},
        branch="eos/autopilot/s1-01",
        dry_run=True,
    )
    assert pr_res["payload"]["draft"] is True
    assert pub_ep.name == "EPIC_001_CON"


# ---------------------------------------------------------------------------
# 4. Trackers & Observability Contracts
# ---------------------------------------------------------------------------


def test_trackers_hubspot_adf_pagination_pii_and_observability(tmp_path: Path) -> None:
    repo, ep, _ = _init_repo(tmp_path, "trk_con_repo")

    assert "hubspot" in trk_bridge.SUPPORTED_PROVIDERS
    hs_items = trk_bridge.normalize_tracker_items(
        "hubspot",
        {
            "results": [
                {
                    "id": "hs-101",
                    "properties": {
                        "hs_ticket_subject": "Billing inquiry",
                        "content": "Reach customer at alice@customer.example",
                        "hs_pipeline_stage": "open",
                        "hs_ticket_priority": "HIGH",
                    },
                }
            ],
            "paging": {"next": {"after": "cur-hs-2"}},
        },
    )
    assert hs_items[0]["provider"] == "hubspot"
    assert any(f["kind"] == "email" for f in hs_items[0]["pii_findings"])
    assert trk_bridge.extract_pagination_info("hubspot", {"paging": {"next": {"after": "cur-hs-2"}}})["next_cursor"] == "cur-hs-2"

    # Jira ADF link marks + codeBlock + Incident -> bug + pagination
    jira_payload = {
        "issues": [
            {
                "key": "INC-77",
                "fields": {
                    "summary": "Checkout 500",
                    "issuetype": {"name": "Incident"},
                    "status": {"name": "Open"},
                    "description": {
                        "type": "doc",
                        "version": 1,
                        "content": [
                            {"type": "paragraph", "content": [{"type": "text", "text": "Runbook", "marks": [{"type": "link", "attrs": {"href": "https://runbook.example.com/chk"}}]}]},
                            {"type": "codeBlock", "attrs": {"language": "python"}, "content": [{"type": "text", "text": "raise RuntimeError('boom')"}]},
                        ],
                    },
                },
            }
        ],
        "nextPageToken": "tok-2",
        "isLast": False,
    }
    j_norm = trk_bridge.normalize_tracker_items("jira", jira_payload)[0]
    assert "[Runbook](https://runbook.example.com/chk)" in j_norm["description"]
    assert "```python\nraise RuntimeError('boom')\n```" in j_norm["description"]
    assert "bug" in j_norm["labels"]
    assert trk_bridge.extract_pagination_info("jira", jira_payload) == {"has_more": True, "next_cursor": "tok-2", "next_url": None, "next_offset": None}

    # Linear single-issue webhook & pagination
    lin_wh = {"type": "Issue", "url": "https://linear.app/acme/issue/ENG-9", "data": {"id": "uuid-9", "identifier": "ENG-9", "title": "Webhook issue", "state": {"name": "In Progress"}}}
    l_norm = trk_bridge.normalize_tracker_items("linear", lin_wh)[0]
    assert l_norm["external_id"] == "ENG-9"
    assert trk_bridge.extract_pagination_info("linear", {"data": {"issues": {"pageInfo": {"hasNextPage": True, "endCursor": "c2"}}}})["next_cursor"] == "c2"

    # Notion email/phone_number PII scan & pagination
    notion_pii = {
        "results": [
            {
                "id": "nt-1",
                "properties": {
                    "Name": {"type": "title", "title": [{"plain_text": "Contact lead"}]},
                    "Email": {"type": "email", "email": "lead@private.example"},
                    "Phone": {"type": "phone_number", "phone_number": "+1-415-555-0199"},
                },
            }
        ],
        "has_more": True,
        "next_cursor": "nc-2",
    }
    n_norm = trk_bridge.normalize_tracker_items("notion", notion_pii)[0]
    assert {f["kind"] for f in n_norm["pii_findings"]} >= {"email", "phone"}
    assert trk_bridge.extract_pagination_info("notion", notion_pii)["next_cursor"] == "nc-2"

    # Salesforce BillingStreet / PersonEmail / PersonMobilePhone & pagination
    sf_pii = {
        "records": [
            {
                "Id": "001xx000003DGbYAAW",
                "Name": "Account 1",
                "BillingStreet": "742 Evergreen Terrace",
                "PersonEmail": "person@example.com",
            }
        ],
        "done": False,
        "nextRecordsUrl": "/services/data/v60.0/query/01g-2",
    }
    sf_norm = trk_bridge.normalize_tracker_items("salesforce", sf_pii)[0]
    assert any(f["kind"] == "email" for f in sf_norm["pii_findings"])
    assert trk_bridge.extract_pagination_info("salesforce", sf_pii)["next_url"] == "/services/data/v60.0/query/01g-2"

    # export_status jira-adf and linear-graphql
    adf_out = trk_bridge.export_status(ep.root, "jira", output_format="jira-adf", dry_run=True)
    assert adf_out["jira_adf"]["body"]["type"] == "doc"
    lin_out = trk_bridge.export_status(ep.root, "linear", output_format="linear-graphql", dry_run=True)
    assert isinstance(lin_out["linear_mutations"], list)

    # Datadog string tags + Sentry entries + sntryo_ + IPv6 scrubbing
    dd = trk_obs.normalize_datadog_item({"id": "dd-1", "title": "High latency", "tags": "env:prod,service:api"})
    assert "env:prod" in dd["labels"] and "service:api" in dd["labels"]
    sentry = trk_obs.normalize_sentry_item(
        {
            "id": "sen-1",
            "entries": [{"type": "exception", "data": {"values": [{"type": "ValueError", "value": "bad input", "stacktrace": {"frames": [{"filename": "app.py", "lineno": 12, "function": "run"}]}}]}}],
        }
    )
    assert "ValueError: bad input" in sentry["title"]
    scrubbed = trk_obs.scrub_observability_text("token=sntryo_abcd12345678 ip=2001:0db8:85a3::8a2e:0370:7334 local=::1")
    assert "sntryo_" not in scrubbed
    assert "2001:0db8" not in scrubbed
    assert "::1" in scrubbed


# ---------------------------------------------------------------------------
# 5. Cloudflare Email Worker, CI Templates & Integration Recipes
# ---------------------------------------------------------------------------


def test_cloudflare_email_worker_ci_templates_and_recipes(tmp_path: Path) -> None:
    worker_path = ROOT / "examples" / "integrations" / "cloudflare-email-to-cns-inbox" / "worker.js"
    worker_src = worker_path.read_text(encoding="utf-8")
    assert "SAFE_OWNER_REPO_RE" in worker_src
    assert "extractEmailAddress" in worker_src

    node_bin = shutil.which("node")
    if node_bin:
        b64_text = base64.b64encode(b"Hello from base64 MIME part!").decode("ascii")
        raw_mime = (
            "From: \"Alice\" <alice@example.com>\r\n"
            "To: \"EOS Inbox\" <ops+cns-inbox-demo@example.com>\r\n"
            "Authentication-Results: mx.google.com; dkim=pass; spf=pass\r\n"
            "Content-Type: multipart/alternative; boundary=\"b1\"\r\n"
            "\r\n"
            "--b1\r\n"
            "Content-Type: text/plain; charset=utf-8\r\n"
            "Content-Transfer-Encoding: base64\r\n"
            "\r\n"
            f"{b64_text}\r\n"
            "--b1\r\n"
            "Content-Type: text/html; charset=utf-8\r\n"
            "Content-Transfer-Encoding: quoted-printable\r\n"
            "\r\n"
            "<p>Fallback=20HTML</p>\r\n"
            "--b1--\r\n"
        )
        script = (
            f"import {{ extractEmailAddress, extractHeadersAndBody }} from {json.dumps(worker_path.as_uri())};\n"
            f"const addr = extractEmailAddress('\"Ops Team\" <ops+cns-inbox-demo@example.com>');\n"
            f"const parsed = extractHeadersAndBody(new TextEncoder().encode({json.dumps(raw_mime)}));\n"
            "console.log(JSON.stringify({ addr, parsed }));\n"
        )
        proc = subprocess.run([node_bin, "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
        out = json.loads(proc.stdout)
        assert out["addr"] == "ops+cns-inbox-demo@example.com"
        assert "Hello from base64 MIME part!" in out["parsed"]["bodyRaw"]
        assert out["parsed"]["authResults"] == ["mx.google.com; dkim=pass; spf=pass"]

    # CI templates checks
    email_wf = yaml.safe_load((ROOT / "examples" / "ci" / "cns-intake-email.yml").read_text(encoding="utf-8"))
    assert email_wf[True]["repository_dispatch"]["types"] == ["cns-intake-email"]
    val_raw = (ROOT / "examples" / "ci" / "cns-validate.yml").read_text(encoding="utf-8")
    assert "p.parent.parent" in val_raw
    assert '"examples" not in p.parts' in val_raw
    for wf_path in sorted((ROOT / "examples" / "ci").glob("*.yml")):
        raw = wf_path.read_text(encoding="utf-8")
        if "pyyaml" in raw.lower():
            assert "PyYAML>=6.0.4,<7" in raw, f"Unpinned PyYAML in {wf_path.name}"

    fork_raw = (ROOT / "examples" / "ci" / "cns-pr-proof-fork-comment.yml").read_text(encoding="utf-8")
    assert "head_repository.fork == true" in fork_raw
    assert "_next_link_url" in fork_raw
    action_doc = yaml.safe_load((ROOT / "actions" / "cns-proof-check" / "action.yml").read_text(encoding="utf-8"))
    assert "require-signed-commits" in action_doc["inputs"]
    jira_wf = yaml.safe_load((ROOT / "examples" / "integrations" / "jira-jql-cns-sync.yml").read_text(encoding="utf-8"))
    for step in jira_wf["jobs"]["jira-working-set-sync"]["steps"]:
        if "uses" in step:
            assert re.fullmatch(r"[^@]+@[0-9a-f]{40}", step["uses"]), step["uses"]
    hermes_cat = (ROOT / "examples" / "integrations" / "hermes-plugin-catalog-swarmcns.yaml").read_text(encoding="utf-8")
    assert "V1_3_1" not in hermes_cat
    n8n_txt = (ROOT / "examples" / "integrations" / "n8n-cns-linear-sync.json").read_text(encoding="utf-8")
    assert "flattenAdf" in n8n_txt
    assert "SAFE_ISSUE_ID_RE" in n8n_txt


# ---------------------------------------------------------------------------
# 6. Webhooks DNS-Rebinding Pinning, Fail-Closed secret_env, Slack Limits
# ---------------------------------------------------------------------------


def test_webhooks_dns_pinning_fail_closed_secret_and_slack_mrkdwn(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = tmp_path / "wh_repo"
    repo.mkdir()
    cfg = repo / ".eos-local" / "webhooks.yaml"
    cfg.parent.mkdir(parents=True)
    cfg.write_text(
        """
schema_version: 1
enabled: true
targets:
  - id: signed-hook
    url: https://hooks.example.test/catch
    format: slack
    events: [custom]
    secret_env: MISSING_SIGNING_SECRET_XYZ
""".lstrip(),
        encoding="utf-8",
    )
    monkeypatch.delenv("MISSING_SIGNING_SECRET_XYZ", raising=False)
    with pytest.raises(cns_webhooks.WebhookConfigError, match="failing closed"):
        cns_webhooks.dispatch_event(repo, "custom", summary="Test", raise_on_error=True)

    # Slack mrkdwn escaping & 3000-char limit
    long_summary = "Alert <&> " + ("x" * 3500)
    slack_payload = cns_webhooks.format_payload(
        "slack",
        cns_webhooks.build_event_payload(repo, "custom", summary=long_summary, actor="a&b<c>"),
    )
    sec_txt = slack_payload["blocks"][0]["text"]["text"]
    assert "&amp;" in sec_txt and "&lt;" in sec_txt and "&gt;" in sec_txt
    assert len(sec_txt) <= 3000

    # DNS-rebinding TOCTOU pinning: validate resolves 93.184.216.34; even if DNS mutates to 127.0.0.1
    # before connect(), _PinnedHTTPSConnection receives pinned_ip='93.184.216.34'
    calls_dns = {"n": 0}

    def fake_getaddrinfo(host: str, port: Any, *args: Any, **kwargs: Any):
        calls_dns["n"] += 1
        ip = "93.184.216.34" if calls_dns["n"] == 1 else "127.0.0.1"
        return [(2, 1, 6, "", (ip, 443))]

    monkeypatch.setattr(cns_webhooks.socket, "getaddrinfo", fake_getaddrinfo)
    _url, ips = cns_webhooks.resolve_and_validate_webhook_url("https://rebind.example.test/hook", resolve_dns=True)
    assert ips == ["93.184.216.34"]
    opener = cns_webhooks._build_ssrf_safe_opener(pinned_ips={"rebind.example.test": ips[0]})
    https_handler = next(h for h in opener.handlers if isinstance(h, cns_webhooks._PinnedSSRFHTTPSHandler))
    assert https_handler._pinned_ips["rebind.example.test"] == "93.184.216.34"
    monkeypatch.setenv("MISSING_SIGNING_SECRET_XYZ", "super-secret-value")
    dry = cns_webhooks.dispatch_event(repo, "custom", summary="ok", dry_run=True)
    assert dry["ok"] is True


# ---------------------------------------------------------------------------
# 7. FinOps Parsers (Codex cached_tokens, OTLP gzip/chunked, OpenCode, Devin)
# ---------------------------------------------------------------------------


def test_finops_codex_otlp_opencode_and_devin_contracts(tmp_path: Path) -> None:
    # 1. Codex: no total_token_usage fallback + no cached_tokens double-counting
    codex_dir = tmp_path / "codex"
    codex_dir.mkdir()
    cfile = codex_dir / "rollout.jsonl"
    cfile.write_text(
        "\n".join(
            [
                json.dumps({"type": "event_msg", "payload": {"type": "token_count", "info": {"total_token_usage": {"input_tokens": 9999, "output_tokens": 9999}}}}),
                json.dumps({"type": "response.completed", "response": {"model": "gpt-5-codex", "usage": {"input_tokens": 1000, "input_tokens_details": {"cached_tokens": 400}, "output_tokens": 200}}}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    c_res = cns_finops_parsers.parse_codex_jsonl(cfile, allowed_root=codex_dir)
    assert len(c_res["events"]) == 1
    assert c_res["events"][0]["tokens"] == 1200  # NOT 1600 and NOT 19998

    # 2. OTLP project_otlp_metric_record supports gen_ai.provider.name
    proj = cns_finops_parsers.project_otlp_metric_record(
        {"attributes": {"gen_ai.provider.name": "anthropic", "gen_ai.usage.input_tokens": 50, "gen_ai.usage.output_tokens": 10}}
    )
    assert proj["tool_name"] == "anthropic"
    assert proj["schema_version"] == 1

    # 3. OTLP HTTP handler supports gzip + chunked via direct do_POST invocation (zero sockets)
    repo, _, _ = _init_repo(tmp_path, "finops_repo")
    srv = cns_finops_parsers.start_otlp_receiver(repo, port=0)
    try:
        HandlerCls = srv.RequestHandlerClass
        otlp_payload = json.dumps(
            {"resourceSpans": [{"resource": {"attributes": [{"key": "gen_ai.provider.name", "value": {"stringValue": "openai"}}]}, "scopeSpans": [{"spans": [{"attributes": [{"key": "gen_ai.usage.input_tokens", "value": {"intValue": 77}}, {"key": "gen_ai.usage.output_tokens", "value": {"intValue": 33}}]}]}]}]}
        ).encode("utf-8")
        gz_bytes = gzip.compress(otlp_payload)
        chunked_bytes = f"{len(gz_bytes):x}\r\n".encode("ascii") + gz_bytes + b"\r\n0\r\n\r\n"

        handler = HandlerCls.__new__(HandlerCls)
        handler.path = "/v1/traces"
        handler.client_address = ("127.0.0.1", 12345)
        handler.server = srv
        handler.request_version = "HTTP/1.1"
        handler.headers = {
            "Host": f"127.0.0.1:{srv.port}",
            "Authorization": f"Bearer {srv.token}",
            "Content-Type": "application/json",
            "Content-Encoding": "gzip",
            "Transfer-Encoding": "chunked",
        }
        handler.rfile = io.BytesIO(chunked_bytes)
        handler.wfile = io.BytesIO()
        handler.send_response = lambda code, msg=None: setattr(handler, "_status", code)
        handler.send_header = lambda k, v: None
        handler.end_headers = lambda: None
        handler.do_POST()
        assert handler._status == 200
        resp_json = json.loads(handler.wfile.getvalue().decode("utf-8"))
        assert resp_json["ok"] is True
        assert resp_json["ingested"] == 1
    finally:
        srv.server_close()

    # 4. OpenCode data JSON column + since_rowid cursor
    oc_dir = tmp_path / "oc"
    oc_dir.mkdir()
    oc_db = oc_dir / "oc.sqlite"
    conn = sqlite3.connect(str(oc_db))
    conn.execute("CREATE TABLE message (id TEXT PRIMARY KEY, data TEXT)")
    conn.execute(
        "INSERT INTO message VALUES (?, ?)",
        ("m1", json.dumps({"modelID": "claude-sonnet-4", "providerID": "anthropic", "tokens": {"input": 100, "output": 20, "cache": {"read": 10, "write": 5}}, "cost": 0.01})),
    )
    conn.execute(
        "INSERT INTO message VALUES (?, ?)",
        ("m2", json.dumps({"modelID": "claude-sonnet-4", "providerID": "anthropic", "tokens": {"input": 200, "output": 40}})),
    )
    conn.commit()
    conn.close()
    oc1 = cns_finops_parsers.ingest_opencode_sqlite(oc_db, repo_root=repo, allowed_root=oc_dir, since_rowid=1, dry_run=True)
    assert len(oc1["events"]) == 1
    assert oc1["events"][0]["input_tokens"] == 200
    assert oc1["new_since_rowid"] == 2

    # 5. Devin parser
    devin_res = cns_finops_parsers.ingest_devin_sessions(
        repo,
        {"sessions": [{"session_id": "devin-sess-1", "acus_used": 1.5, "duration_seconds": 120, "model": "devin-acu"}]},
    )
    assert devin_res["ingested_events"] == 1
    assert devin_res["total_acus"] == pytest.approx(1.5)
    devin_dup = cns_finops_parsers.ingest_devin_sessions(
        repo,
        {"sessions": [{"session_id": "devin-sess-1", "acus_used": 1.5, "duration_seconds": 120, "model": "devin-acu"}]},
    )
    assert devin_dup["ingested_events"] == 0
    assert devin_dup["skipped_duplicates"] == 1


# ---------------------------------------------------------------------------
# 8. Plugins & Installer Asset Manifests
# ---------------------------------------------------------------------------


def test_plugins_hermes_skills_and_packaged_runtime_assets(tmp_path: Path) -> None:
    spec = importlib.util.spec_from_file_location("cns_hermes_test", ROOT / "plugins" / "hermes-swarmcns" / "__init__.py")
    assert spec and spec.loader
    hermes_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hermes_mod)
    assert "inbox_only" in hermes_mod.VALID_PROFILES
    assert hermes_mod.get_mcp_server_config("inbox_only")["args"] == ["mcp", "serve", "--profile", "inbox_only"]
    assert "importlib.util" in (ROOT / "plugins" / "hermes-swarmcns" / "README.md").read_text(encoding="utf-8")
    assert (ROOT / "plugins" / "claude-swarmcns" / "commands" / "cns-workflow.md").is_file()

    # install_plugin.py installs all 15 skills for codex & wave-2 clients
    prefix = tmp_path / "codex_prefix"
    cns_home = tmp_path / "cns_home"
    (cns_home / "bin").mkdir(parents=True)
    (cns_home / "bin" / "eos").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    res = install_plugin_mod.install_plugin("codex", prefix=prefix, cns_home=cns_home)
    assert res["ok"] is True
    for skill in ("cns-workflow", "cns-govern", "cns-ship", "cns-audit", "cns-harden"):
        assert (prefix / "skills" / skill / "SKILL.md").is_file()

    # REQUIRED_PACKAGED_RUNTIME_ASSETS covers every runtime module & asset
    for rel in install_mod.REQUIRED_PACKAGED_RUNTIME_ASSETS:
        target = FRAMEWORK / rel.rstrip("/")
        assert target.exists(), f"Missing packaged runtime asset: {rel}"
    for py_file in sorted(FRAMEWORK.glob("*.py")):
        assert py_file.name in install_mod.REQUIRED_PACKAGED_RUNTIME_ASSETS, f"Unregistered framework module: {py_file.name}"
