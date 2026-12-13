"""Regression & integration tests for EOS v1.6.0 Dashboard APIs, UI, i18n, and $0 Assistant (S2-05)."""

from __future__ import annotations

import http.client
import io
import json
import os
import re
import shutil
import site
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
ASSETS_DIR = FRAMEWORK / "site_assets"

if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_bakeoff  # noqa: E402
import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_control  # noqa: E402
import cns_recall  # noqa: E402
import cns_site  # noqa: E402
import cns_triggers  # noqa: E402
import epic as epic_mod  # noqa: E402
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
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    streams.clear_caches()
    return fake_home


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True)
    return proc.stdout.strip()


def _init_git_repo(tmp_path: Path, name: str = "repo") -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\nprivate-epics/\n", encoding="utf-8")
    (repo / "eos").mkdir(exist_ok=True)
    (repo / "eos" / "cns_repo_config.yaml").write_text(
        yaml.safe_dump({"repo_id": name, "site": {"title": name}}, sort_keys=False),
        encoding="utf-8",
    )
    (repo / "README.md").write_text(f"# {name}\n", encoding="utf-8")
    _git(repo, "add", ".gitignore", "eos/cns_repo_config.yaml", "README.md")
    _git(repo, "commit", "-m", "init")
    return repo


def _create_epic(repo: Path, epic_id: str, *, rel_parent: str = "epics", private_epic_md: bool = False) -> Path:
    ep_dir = repo / rel_parent / epic_id
    (ep_dir / "_eos" / "work").mkdir(parents=True, exist_ok=True)
    (ep_dir / "specs").mkdir(parents=True, exist_ok=True)
    (ep_dir / "evidence").mkdir(parents=True, exist_ok=True)
    fm_lines = ["---", f"epic: {epic_id}", f"title: {epic_id} Title", "status: active"]
    if private_epic_md:
        fm_lines.append("private: true")
    fm_lines.append("---")
    (ep_dir / "_eos" / "EPIC.md").write_text("\n".join(fm_lines) + f"\n\n# {epic_id}\n", encoding="utf-8")
    (ep_dir / "_eos" / "STATE.md").write_text(f"# State {epic_id}\n", encoding="utf-8")
    (ep_dir / "_eos" / "DECISIONS.md").write_text(
        f"# Decisions {epic_id}\n\n"
        f"## D-20261209-99: Standing Recall Decision\n"
        f"- **Date/Time (ET):** 2026-12-09 09:00 ET\n"
        f"- **By:** owner\n"
        f"- **Status:** standing\n"
        f"- **Decision:** Keep recall index strictly local.\n",
        encoding="utf-8",
    )
    return ep_dir


def _write_card(
    ep_dir: Path,
    cid: str,
    *,
    title: str = "",
    status: str = "todo",
    hold: bool = False,
    visibility: str | None = None,
    agent: str | None = None,
    wake_on_yaml: str | None = None,
    scope: str = "Test scope.",
) -> Path:
    meta: dict[str, Any] = {
        "id": cid,
        "title": title or f"Card {cid}",
        "status": status,
        "stage": "S1",
        "priority": 1,
    }
    if hold:
        meta["hold"] = True
        meta["hold_reason"] = "Waiting on trigger"
    if visibility is not None:
        meta["visibility"] = visibility
    if agent is not None:
        meta["agent"] = agent
    fm_text = yaml.safe_dump(meta, sort_keys=False)
    if wake_on_yaml:
        fm_text = fm_text + wake_on_yaml.rstrip() + "\n"
    p = ep_dir / "_eos" / "work" / f"{cid}.md"
    p.write_text(
        f"---\n{fm_text}---\n\n## Scope\n{scope}\n",
        encoding="utf-8",
    )
    return p


def _dispatch(
    server: Any,
    method: str,
    path: str,
    *,
    body_json: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, Any]:
    port = server.server_address[1]
    req_hdrs = {"Host": f"127.0.0.1:{port}"}
    body_bytes = b""
    if body_json is not None:
        body_bytes = json.dumps(body_json).encode("utf-8")
        req_hdrs["Content-Type"] = "application/json"
        req_hdrs["Content-Length"] = str(len(body_bytes))
    if headers:
        req_hdrs.update(headers)

    class _FakeSocket:
        def __init__(self, req_bytes: bytes) -> None:
            self._in = io.BytesIO(req_bytes)
            self._out = io.BytesIO()

        def makefile(self, mode: str, *args: Any, **kwargs: Any):
            return self._in if "r" in mode else self._out

        def sendall(self, data: bytes) -> None:
            self._out.write(data)

        def close(self) -> None:
            return None

    req_lines = [f"{method} {path} HTTP/1.1"]
    for k, v in req_hdrs.items():
        req_lines.append(f"{k}: {v}")
    req_lines.append("")
    req_bytes = ("\r\n".join(req_lines) + "\r\n").encode("utf-8") + body_bytes

    fake_sock = _FakeSocket(req_bytes)
    server.RequestHandlerClass(fake_sock, ("127.0.0.1", 55555), server)
    resp_raw = fake_sock._out.getvalue()

    class _FakeRespSock:
        def __init__(self, data: bytes) -> None:
            self._bio = io.BytesIO(data)

        def makefile(self, mode: str, *args: Any, **kwargs: Any):
            return self._bio

    resp = http.client.HTTPResponse(_FakeRespSock(resp_raw))  # type: ignore[arg-type]
    resp.begin()
    resp_body = resp.read()
    ctype = resp.getheader("Content-Type") or ""
    if "application/json" in ctype:
        return resp.status, json.loads(resp_body.decode("utf-8"))
    return resp.status, resp_body.decode("utf-8", errors="replace")


def _extract_runtime_from_html(html_text: str) -> dict[str, Any]:
    m = re.search(r"window\.__EOS_RUNTIME__\s*=\s*(\{.*?\});", html_text, re.DOTALL)
    assert m, "__EOS_RUNTIME__ missing from HTML"
    return json.loads(m.group(1))


def _run_node(script: str) -> str:
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available")
    proc = subprocess.run(
        [node_bin, "-e", script],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout


def test_recall_api_privacy_no_decay_and_multirepo(tmp_path: Path) -> None:
    repo_a = _init_git_repo(tmp_path, "repo-a")
    repo_b = _init_git_repo(tmp_path, "repo-b")

    ep_a = _create_epic(repo_a, "EPIC_001_ALPHA")
    _write_card(ep_a, "S1-01", title="Public Shipped Quantum Cache", status="done", scope="Quantum cache shipped.")
    _write_card(ep_a, "S1-02", title="Private Secret Quantum Key", status="todo", visibility="private", scope="TOPSECRET_RECALL_LEAK")
    _write_card(ep_a, "S1-03", title="Dropped Quantum Experiment", status="dropped", scope="Quantum negative memory.")
    cns_recall.build_or_refresh_recall_index(repo_a)

    ep_b = _create_epic(repo_b, "EPIC_002_BETA")
    _write_card(ep_b, "S1-01", title="Repo B Nebula Index", status="todo", scope="Nebula exclusive token.")
    cns_recall.build_or_refresh_recall_index(repo_b)

    srv_pub = cns_site.create_live_server(
        repo_a,
        host="127.0.0.1",
        port=0,
        writable=False,
        exclude_private=True,
        repos=[repo_a, repo_b],
        epic_mod=epic_mod,
    )
    try:
        # Host / Origin enforcement
        st_bad_host, _ = _dispatch(srv_pub, "GET", "/api/recall?q=Quantum", headers={"Host": "evil.example.com"})
        assert st_bad_host == 403
        st_bad_org, _ = _dispatch(
            srv_pub,
            "GET",
            "/api/recall?q=Quantum",
            headers={"Origin": "https://evil.example.com"},
        )
        assert st_bad_org == 403

        # Unknown repo -> 404 unknown_repo
        st_unk, body_unk = _dispatch(srv_pub, "GET", "/api/recall?q=Quantum&repo=nonexistent")
        assert st_unk == 404
        assert body_unk["error"] == "unknown_repo"

        # exclude_private=True excludes S1-02 private card
        st_a, body_a = _dispatch(srv_pub, "GET", "/api/recall?q=Quantum&no_decay=1")
        assert st_a == 200
        assert body_a["ok"] is True
        assert body_a["meta"]["no_decay"] is True
        assert body_a["meta"]["exclude_private"] is True
        assert set(body_a["groups"].keys()) == {
            "shipped",
            "active",
            "waiting",
            "standing_decisions",
            "rejected_negative_memory",
        }
        assert len(body_a["groups"]["shipped"]) >= 1
        assert len(body_a["groups"]["rejected_negative_memory"]) >= 1
        serialized_a = json.dumps(body_a)
        assert "TOPSECRET_RECALL_LEAK" not in serialized_a
        assert "Private Secret Quantum Key" not in serialized_a

        # ?repo=repo-b queries repo-b
        st_b, body_b = _dispatch(srv_pub, "GET", "/api/recall?q=Nebula&repo=repo-b")
        assert st_b == 200
        assert body_b["repo_id"] == "repo-b"
        assert any("Nebula" in str(a.get("title") or "") for a in body_b["anchors"])
    finally:
        srv_pub.server_close()

    # exclude_private=False exposes private card locally
    srv_priv = cns_site.create_live_server(repo_a, host="127.0.0.1", port=0, writable=False, exclude_private=False, epic_mod=epic_mod)
    try:
        st_p, body_p = _dispatch(srv_priv, "GET", "/api/recall?q=Quantum")
        assert st_p == 200
        assert any(a.get("card_id") == "S1-02" for a in body_p["anchors"])
    finally:
        srv_priv.server_close()


def test_wake_triggers_wake_and_snooze_multiline_l1_security(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "wake-repo")
    repo_ro = _init_git_repo(tmp_path, "wake-ro")
    ep = _create_epic(repo, "EPIC_010_WAK")
    priv_ep = _create_epic(repo, "EPIC_011_PRV", rel_parent="private-epics", private_epic_md=True)

    # Multi-line wake_on YAML block (Landmine L1!)
    multiline_wake = (
        "wake_on:\n"
        "  mode: any\n"
        "  date: \"2026-12-01\"\n"
        "  git_tag: \"v9.9.9\"\n"
    )
    card_woken = _write_card(ep, "S1-01", title="Ready Wake Card", status="deferred", hold=True, wake_on_yaml=multiline_wake)
    card_future = _write_card(
        ep,
        "S1-02",
        title="Future Wake Card",
        status="deferred",
        wake_on_yaml="wake_on:\n  mode: all\n  date: \"2099-01-01\"\n",
    )
    _write_card(ep, "S1-03", title="Claimed Card", status="in_progress", agent="worker-x", wake_on_yaml=multiline_wake)
    _write_card(priv_ep, "S1-04", title="Private Wake Card", status="deferred", visibility="private", wake_on_yaml=multiline_wake)

    # Read-only server must reject wake/snooze with 405
    srv_ro = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, exclude_private=True, epic_mod=epic_mod)
    try:
        _, ro_html = _dispatch(srv_ro, "GET", "/")
        ro_rt = _extract_runtime_from_html(ro_html)
        assert ro_rt["recall_api"] == "/api/recall"
        assert ro_rt["wake_triggers_api"] == "/api/wake-triggers"
        assert ro_rt["bakeoffs_api"] == "/api/bakeoffs"
        assert ro_rt["card_wake_api"] is None
        assert ro_rt["card_snooze_api"] is None

        st_t, body_t = _dispatch(srv_ro, "GET", "/api/wake-triggers")
        assert st_t == 200
        assert any(c["card_id"] == "S1-01" for c in body_t["woken_candidates"])
        assert any(c["card_id"] == "S1-02" for c in body_t["waiting_triggers"])
        assert not any(c["card_id"] == "S1-04" for c in body_t["woken_candidates"])

        st_ro_wake, _ = _dispatch(srv_ro, "POST", "/api/card/wake", body_json={"epic_id": "EPIC_010_WAK", "card_id": "S1-01"})
        assert st_ro_wake == 405
    finally:
        srv_ro.server_close()

    # Writable server with multi-repo
    srv = cns_site.create_live_server(
        repo,
        host="127.0.0.1",
        port=0,
        writable=True,
        exclude_private=True,
        repos=[repo, repo_ro],
        epic_mod=epic_mod,
    )
    try:
        _, html_doc = _dispatch(srv, "GET", "/")
        rt = _extract_runtime_from_html(html_doc)
        csrf = rt["csrf_token"]
        assert rt["card_wake_api"] == "/api/repos/wake-repo/card/wake"
        assert rt["card_snooze_api"] == "/api/repos/wake-repo/card/snooze"

        # CSRF required -> 403
        st_nocsrf, _ = _dispatch(srv, "POST", "/api/card/snooze", body_json={"epic_id": "EPIC_010_WAK", "card_id": "S1-01", "days": 7})
        assert st_nocsrf == 403

        # Unknown repo -> 404
        st_unk, body_unk = _dispatch(
            srv,
            "POST",
            "/api/card/wake?repo=no-such-repo",
            body_json={"epic_id": "EPIC_010_WAK", "card_id": "S1-01"},
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_unk == 404 and body_unk["error"] == "unknown_repo"

        # JSON body repo override -> 404 on bad repo
        st_unk_body, _ = _dispatch(
            srv,
            "POST",
            "/api/card/wake",
            body_json={"epic_id": "EPIC_010_WAK", "card_id": "S1-01", "repo": "bad-body-repo"},
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_unk_body == 404

        # Private epic/card refused when exclude_private=True -> 403
        st_priv, _ = _dispatch(
            srv,
            "POST",
            "/api/card/wake",
            body_json={"epic_id": "EPIC_011_PRV", "card_id": "S1-04"},
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_priv == 403

        # Claimed card refused -> 409
        st_clm, _ = _dispatch(
            srv,
            "POST",
            "/api/card/wake",
            body_json={"epic_id": "EPIC_010_WAK", "card_id": "S1-03"},
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_clm == 409

        # Snooze 7d on multi-line wake_on card S1-01 (Landmine L1: must NOT crash/corrupt!)
        st_snz, body_snz = _dispatch(
            srv,
            "POST",
            "/api/card/snooze",
            body_json={"epic_id": "EPIC_010_WAK", "card_id": "S1-01", "days": 7},
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_snz == 200
        assert body_snz["result"]["snoozed_until"]
        parsed_snz = epic_mod.parse_card(card_woken)
        assert parsed_snz.meta["wake_on"]["git_tag"] == "v9.9.9"
        assert parsed_snz.meta["wake_on"]["snoozed_until"] == body_snz["result"]["snoozed_until"]

        # Snooze clear=true on multi-line card S1-02
        st_clr, body_clr = _dispatch(
            srv,
            "POST",
            "/api/card/snooze",
            body_json={"epic_id": "EPIC_010_WAK", "card_id": "S1-02", "clear": True},
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_clr == 200
        assert body_clr["result"]["cleared"] is True
        parsed_clr = epic_mod.parse_card(card_future)
        assert "wake_on" not in parsed_clr.meta

        # Wake S1-01 to todo -> status=todo, hold=false, multi-line wake_on cleared, unclaimed, History recorded
        st_wk, body_wk = _dispatch(
            srv,
            "POST",
            "/api/card/wake",
            body_json={"epic_id": "EPIC_010_WAK", "card_id": "S1-01"},
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_wk == 200
        assert body_wk["result"]["status"] == "todo"
        assert body_wk["result"]["hold"] is False
        parsed_wk = epic_mod.parse_card(card_woken)
        assert parsed_wk.status == "todo"
        assert parsed_wk.meta.get("hold") is False
        assert parsed_wk.opt("agent") is None
        assert "wake_on" not in parsed_wk.meta
        assert "Woken to todo" in parsed_wk.body
    finally:
        srv.server_close()


def test_bakeoffs_api_and_static_build_omission(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "bo-repo")
    ep = _create_epic(repo, "EPIC_020_BO")
    _write_card(ep, "S1-01", title="Bakeoff Public Card", status="done", scope="Public bakeoff scope.")
    cns_recall.build_or_refresh_recall_index(repo)

    # Plant a recall marker & saved bakeoff reports (1 public, 1 private)
    bo_dir = repo / ".cns-local" / "bakeoffs"
    bo_dir.mkdir(parents=True, exist_ok=True)
    pub_report = {
        "version": 1,
        "bakeoff_id": "bo-pub-001",
        "mode": "compare",
        "created_at": "2026-12-09T10:00:00Z",
        "card_uid": "EPIC_020_BO/S1-01",
        "card_is_private": False,
        "base_commit": "abcdef1234567890",
        "winner": "stack_a",
        "winner_label": "Gemini Neon",
        "winner_billing_mode": "subscription",
        "report_path": str(bo_dir / "bo-pub-001.json"),
        "stack_a": {"stack": {"label": "Gemini Neon", "billing_mode": "subscription"}, "verify_passed": True, "cost_usd": 0.12},
        "stack_b": {"stack": {"label": "Hydrogen", "billing_mode": "api"}, "verify_passed": True, "cost_usd": 0.25},
    }
    priv_report = {
        "version": 1,
        "bakeoff_id": "bo-priv-002",
        "mode": "compare",
        "created_at": "2026-12-09T11:00:00Z",
        "card_uid": "EPIC_020_BO/S1-99",
        "card_is_private": True,
        "base_commit": "123456abcdef",
        "winner": "stack_a",
        "winner_label": "SECRET_PRIVATE_WINNER",
        "stack_a": {"stack": {"label": "SECRET_PRIVATE_STACK", "billing_mode": "api"}},
        "stack_b": {"stack": {"label": "B", "billing_mode": "api"}},
    }
    (bo_dir / "bo-pub-001.json").write_text(json.dumps(pub_report), encoding="utf-8")
    (bo_dir / "bo-priv-002.json").write_text(json.dumps(priv_report), encoding="utf-8")

    # Static site build MUST NEVER embed recall_index.sqlite or .eos-local/bakeoffs/
    static_out = tmp_path / "static_site"
    built = cns_site.build_site(repo, static_out, exclude_private=True, epic_mod=epic_mod)
    static_html = built["index_path"].read_text(encoding="utf-8")
    static_snap = built["snapshot_path"].read_text(encoding="utf-8")
    for forbidden in ("bo-pub-001", "bo-priv-002", "SECRET_PRIVATE_WINNER", "Gemini Neon", "recall_index.sqlite"):
        assert forbidden not in static_html
        assert forbidden not in static_snap
    static_rt = _extract_runtime_from_html(static_html)
    for k in ("recall_api", "wake_triggers_api", "card_wake_api", "card_snooze_api", "bakeoffs_api"):
        assert static_rt[k] is None

    # Live /api/bakeoffs respects exclude_private and strips report_path & <script>
    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, exclude_private=True, epic_mod=epic_mod)
    try:
        st, body = _dispatch(srv, "GET", "/api/bakeoffs")
        assert st == 200
        assert body["count"] == 1
        rep = body["reports"][0]
        assert rep["bakeoff_id"] == "bo-pub-001"
        assert "report_path" not in rep
        assert "<svg" in rep["scorecard_svg"]
        assert "<script" not in rep["scorecard_svg"].lower()
        assert "SECRET_PRIVATE_WINNER" not in json.dumps(body)
    finally:
        srv.server_close()


def test_board_post_to_epic_and_privacy_parity(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "room-repo")
    _create_epic(repo, "EPIC_030_RM")
    _create_epic(repo, "EPIC_031_PRV", rel_parent="private-epics", private_epic_md=True)

    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, exclude_private=True, epic_mod=epic_mod)
    try:
        _, html_doc = _dispatch(srv, "GET", "/")
        csrf = _extract_runtime_from_html(html_doc)["csrf_token"]

        st_ok, body_ok = _dispatch(
            srv,
            "POST",
            "/api/board/post",
            body_json={
                "from_agent": "owner",
                "to": "@all",
                "to_epic": "EPIC_030_RM",
                "allow_offline": True,
                "kind": "note",
                "message": "Check S1-01 in #EPIC_030_RM",
            },
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_ok == 200
        assert body_ok["entry"]["epic"] == "EPIC_030_RM"

        # Private epic targeting refused when exclude_private=True
        st_priv, _ = _dispatch(
            srv,
            "POST",
            "/api/board/post",
            body_json={
                "from_agent": "owner",
                "to": "@all",
                "to_epic": "EPIC_031_PRV",
                "allow_offline": True,
                "kind": "note",
                "message": "Should be denied",
            },
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_priv == 403
    finally:
        srv.server_close()


def test_local_assistant_v160_topics(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "chat-repo")
    _create_epic(repo, "EPIC_040_CHT")
    snap = cns_site.site_snapshot(repo, exclude_private=True, epic_mod=epic_mod)
    cases = [
        ("What's new in EOS?", ["eos recall", "wake_on:", "eos bakeoff", "sim-lab"]),
        ("How does eos recall work?", ["Shipped", "Standing Decisions", "Rejected / Negative Memory"]),
        ("Explain wake_on triggers and snooze", ["wake_on:", "Snooze 7d", "Wake to Todo"]),
        ("How do bakeoffs work?", ["eos bakeoff", "1200x630"]),
        ("What is eos top --portfolio and OTLP FinOps?", ["--portfolio", "OTLP"]),
        ("Do you support zed, goose, and amp?", ["Zed", "Goose", "Amp"]),
        ("Explain epic.py sim-lab and typed personas", ["sim-lab", "Holdout Scenarios", "Typed Personas"]),
        ("How do #epic factory rooms work?", ["Factory Rooms", "to_epic"]),
    ]
    for prompt, expected_tokens in cases:
        res = cns_control.handle_chat_message(repo, snap, prompt, writable=False)
        assert res["provider"] == "local"
        reply = res["reply"]
        for tok in expected_tokens:
            assert tok.lower() in reply.lower(), f"Missing {tok!r} in reply for {prompt!r}:\n{reply}"


def test_frontend_app_js_no_hardcoded_api_and_node_helpers() -> None:
    js_text = (ASSETS_DIR / "app.js").read_text(encoding="utf-8")
    # Landmine L5: app.js must never call fetch("/api/...") directly without RUNTIME.*_api
    assert not re.search(r'fetch\(\s*["\']/api/', js_text)

    out = _run_node(
        """
        const app = require("./framework/site_assets/app.js");
        const assert = require("assert");
        app.setTestSnapshot({
          meta: { repo_name: "test", repo_id: "r1", counts: {} },
          epics: [{ id: "EPIC_001_A", title: "Alpha" }, { id: "EPIC_002_B", title: "Beta" }],
          items: [{ uid: "EPIC_001_A/S1-01", id: "S1-01", epic_id: "EPIC_001_A", item_kind: "card", status: "deferred", wake_on: { date: "2026-12-01" } }],
          board: { messages: [], presence: [] }
        });
        const uri = app.sanitizeSvgDataUri('<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script><text>OK</text></svg>');
        assert(uri.startsWith("data:image/svg+xml;charset=utf-8,"));
        assert(!decodeURIComponent(uri).includes("<script"));
        const wInfo = app.getCardWakeTriggerInfo({ item_kind: "card", epic_id: "EPIC_001_A", id: "S1-01", wake_on: { date: "2026-12-01", snoozed_until: "2026-12-16" } });
        assert.strictEqual(wInfo.is_snoozed, true);
        const ch = app.buildFactoryRoomChannels([{ epic: "EPIC_001_A" }], [{ epic: "EPIC_002_B" }]);
        assert.strictEqual(ch.channels.length, 2);
        app.state.recallQuery = "abc";
        app.state.roomChannel = "EPIC_001_A";
        app.state.wakeTriggersData = { x: 1 };
        app.state.bakeoffsData = { y: 2 };
        app.resetRepoFocusState();
        assert.strictEqual(app.state.recallQuery, "");
        assert.strictEqual(app.state.roomChannel, "all");
        assert.strictEqual(app.state.wakeTriggersData, null);
        assert.strictEqual(app.state.bakeoffsData, null);
        console.log("NODE_OK");
        """
    )
    assert "NODE_OK" in out
