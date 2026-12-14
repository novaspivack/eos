"""Comprehensive tests for EOS v1.8.0 S2-03:
- Dashboard #1 Inbox 1-Click Triage APIs (/api/inbox/{promote,route,drop})
- Topbar Attention label rename (preserving #topInboxBtn & #topInboxUnreadBadge)
- Per-card readiness_score (5-factor 0-100) & PR Proof merge_confidence
- $0 Local EOS Chat Assistant v1.8.0 highlights and exact counts
- Frontend Node DOM rendering, XSS escaping, mobile 40px targets, and 14-language RTL i18n
"""

from __future__ import annotations

import hashlib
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
I18N_DIR = ASSETS_DIR / "i18n"

if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_control  # noqa: E402
import cns_intake  # noqa: E402
import cns_site  # noqa: E402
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
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    streams.clear_caches()
    return fake_home


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True)
    return proc.stdout.strip()


def _init_git_repo(tmp_path: Path, name: str = "triage-repo") -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\nprivate-epics/\n", encoding="utf-8")
    (repo / "eos").mkdir(exist_ok=True)
    (repo / "eos" / "cns_repo_config.yaml").write_text(
        yaml.safe_dump(
            {
                "repo_id": name,
                "approval_authority": "Owner",
                "worktree": {"enabled": False},
                "validate": {"worktree_check": False},
                "security": {"protected_paths": ["secrets/"]},
                "holdout": {"paths": ["holdout/"]},
                "streams": [
                    {
                        "id": "epics",
                        "title": "Epics",
                        "kind": "epics_dir",
                        "category": "epics",
                        "path": "specs",
                    },
                    {
                        "id": "ideas",
                        "title": "Ideas",
                        "kind": "epic_stream",
                        "category": "ideas",
                        "path": ".eos-local/streams/ideas/EPIC_099_IDE",
                        "private": True,
                    },
                    {
                        "id": "private_work",
                        "title": "Private Epics",
                        "kind": "epic_stream",
                        "category": "epics",
                        "path": "private-epics/EPIC_090_PRV",
                        "private": True,
                    },
                ],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    (repo / "README.md").write_text(f"# {name}\n", encoding="utf-8")
    _git(repo, "add", ".gitignore", "eos/cns_repo_config.yaml", "README.md")
    _git(repo, "commit", "-m", "init")
    return repo


def _create_epic(repo: Path, rel_path: str, epic_id: str, *, private_epic_md: bool = False) -> Path:
    ep_dir = repo / rel_path
    epic_mod.init_epic(ep_dir, epic_id, f"{epic_id} Title", light=False)
    if private_epic_md:
        ep_md = ep_dir / "_cns" / "EPIC.md"
        txt = ep_md.read_text(encoding="utf-8")
        txt = txt.replace("---\n\n", "private: true\nvisibility: private\n---\n\n", 1)
        ep_md.write_text(txt, encoding="utf-8")
    return ep_dir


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
        pytest.skip("node binary not installed")
    proc = subprocess.run(
        [node_bin, "-"],
        input=script,
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"Node exited {proc.returncode}:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return proc.stdout


# ---------------------------------------------------------------------------
# 1. Local Write APIs: POST /api/inbox/{promote,route,drop}
# ---------------------------------------------------------------------------


def test_inbox_triage_http_apis_security_guards_and_lifecycle(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "inb-api-repo")
    pub_ep = _create_epic(repo, "specs/EPIC_001_PUB", "EPIC_001_PUB")
    priv_ep = _create_epic(repo, "private-epics/EPIC_090_PRV", "EPIC_090_PRV", private_epic_md=True)
    _create_epic(repo, ".eos-local/streams/ideas/EPIC_099_IDE", "EPIC_099_IDE", private_epic_md=True)
    _git(repo, "add", "specs/EPIC_001_PUB")
    _git(repo, "commit", "-m", "add pub epic")

    d1 = cns_intake.create_intake_drop(repo, title="External feature request", body="Please support X", source_channel="email_gmail")
    d2 = cns_intake.create_intake_drop(repo, title="Interesting competitor note", body="Check Y", source_channel="cli")
    d3 = cns_intake.create_intake_drop(repo, title="Outdated request", body="Old stuff", source_channel="mcp")
    d4 = cns_intake.create_intake_drop(repo, title="Claimed drop", body="Busy", source_channel="cli")
    cid1, cid2, cid3, cid4 = d1["card_id"], d2["card_id"], d3["card_id"], d4["card_id"]

    # Mark d4 claimed to verify 409 rejection
    inb_dir = cns_intake.resolve_triage_inbox_epic_dir(repo)
    c4_path = inb_dir / "_cns" / "work" / f"{cid4}.md"
    c4_txt = c4_path.read_text(encoding="utf-8").replace("status: todo\n", "status: in_progress\n").replace("agent: null\n", "agent: rogue-bot\n")
    c4_path.write_text(c4_txt, encoding="utf-8")

    # 1. Read-only server must disable runtime endpoints & return 405
    srv_ro = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, exclude_private=False, epic_mod=epic_mod)
    try:
        _, ro_html = _dispatch(srv_ro, "GET", "/")
        ro_rt = _extract_runtime_from_html(ro_html)
        assert ro_rt["inbox_promote_api"] is None
        assert ro_rt["inbox_route_api"] is None
        assert ro_rt["inbox_drop_api"] is None
        for ep_path in ("/api/inbox/promote", "/api/inbox/route", "/api/inbox/drop"):
            st, _ = _dispatch(srv_ro, "POST", ep_path, body_json={"card_id": cid1})
            assert st == 405
    finally:
        srv_ro.server_close()

    # 2. exclude_private=True server must reject all inbox triage mutations with 403
    srv_pub = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, exclude_private=True, epic_mod=epic_mod)
    try:
        _, pub_html = _dispatch(srv_pub, "GET", "/")
        pub_csrf = _extract_runtime_from_html(pub_html)["csrf_token"]
        for ep_path, payload in (
            ("/api/inbox/promote", {"card_id": cid1, "to_epic": "EPIC_090_PRV", "confirm": True}),
            ("/api/inbox/route", {"card_id": cid2, "to_stream": "ideas"}),
            ("/api/inbox/drop", {"card_id": cid3, "rationale": "duplicate"}),
        ):
            st, body = _dispatch(srv_pub, "POST", ep_path, body_json=payload, headers={"X-SwarmCNS-CSRF": pub_csrf})
            assert st == 403
            assert body["error"] == "forbidden_path"
    finally:
        srv_pub.server_close()

    # 3. Writable + exclude_private=False enforces Host, CSRF, confirm=true, privacy, and 409
    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, exclude_private=False, epic_mod=epic_mod)
    try:
        _, html_doc = _dispatch(srv, "GET", "/")
        rt = _extract_runtime_from_html(html_doc)
        csrf = rt["csrf_token"]
        assert rt["inbox_promote_api"] == "/api/inbox/promote"
        assert rt["inbox_route_api"] == "/api/inbox/route"
        assert rt["inbox_drop_api"] == "/api/inbox/drop"

        # Bad Host -> 403
        st_host, _ = _dispatch(
            srv, "POST", "/api/inbox/drop",
            body_json={"card_id": cid3, "rationale": "dup"},
            headers={"Host": "evil.example", "X-SwarmCNS-CSRF": csrf},
        )
        assert st_host == 403

        # Missing CSRF -> 403
        st_csrf, _ = _dispatch(srv, "POST", "/api/inbox/drop", body_json={"card_id": cid3, "rationale": "dup"})
        assert st_csrf == 403

        # Missing confirm=true for untrusted_external promote -> 403
        st_noconf, body_noconf = _dispatch(
            srv, "POST", "/api/inbox/promote",
            body_json={"card_id": cid1, "to_epic": "EPIC_090_PRV", "confirm": False},
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_noconf == 403
        assert body_noconf["error"] == "quarantine_confirmation_required"

        # Non-boolean confirm -> 400
        st_badconf, _ = _dispatch(
            srv, "POST", "/api/inbox/promote",
            body_json={"card_id": cid1, "to_epic": "EPIC_090_PRV", "confirm": "yes"},
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_badconf == 400

        # Privacy guardrail: private INB-* card cannot promote into tracked public epic -> 403
        st_priv, body_priv = _dispatch(
            srv, "POST", "/api/inbox/promote",
            body_json={"card_id": cid1, "to_epic": pub_ep.name, "confirm": True},
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_priv == 403
        assert body_priv["error"] == "block_private_in_tracked_path"

        # Claimed card -> 409
        st_claimed, body_claimed = _dispatch(
            srv, "POST", "/api/inbox/promote",
            body_json={"card_id": cid4, "to_epic": priv_ep.name, "confirm": True},
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_claimed == 409
        assert body_claimed["error"] == "card_claimed_by_agent"

        # Valid promote into private epic with confirm=True -> 200
        st_ok_p, res_p = _dispatch(
            srv, "POST", "/api/inbox/promote",
            body_json={"card_id": cid1, "to_epic": priv_ep.name, "stage": "S1", "confirm": True, "note": "Approved"},
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_ok_p == 200
        assert res_p["ok"] is True
        assert res_p["result"]["promoted_from"] == cid1
        assert res_p["result"]["quarantine"] is False
        assert res_p["result"]["dest_epic"] == "EPIC_090_PRV"
        assert isinstance(res_p["snapshot"], dict)

        # Valid route to ideas stream -> 200 (preserving untrusted_external)
        st_ok_r, res_r = _dispatch(
            srv, "POST", "/api/inbox/route",
            body_json={"card_id": cid2, "to_stream": "ideas", "note": "Keep for research"},
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_ok_r == 200
        assert res_r["ok"] is True
        assert res_r["result"]["to_stream"] == "ideas"
        assert res_r["result"]["trust_tier"] == "untrusted_external"

        # Routing back into inbox -> 400
        st_bad_r, _ = _dispatch(
            srv, "POST", "/api/inbox/route",
            body_json={"card_id": cid3, "to_stream": "inbox"},
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_bad_r == 400

        # Drop without rationale -> 400
        st_bad_d, _ = _dispatch(
            srv, "POST", "/api/inbox/drop",
            body_json={"card_id": cid3, "rationale": "   "},
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_bad_d == 400

        # Valid drop with rationale -> 200
        st_ok_d, res_d = _dispatch(
            srv, "POST", "/api/inbox/drop",
            body_json={"card_id": cid3, "rationale": "Stale / obsolete"},
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_ok_d == 200
        assert res_d["ok"] is True
        assert res_d["result"]["status"] == "dropped"
        assert res_d["result"]["rationale"] == "Stale / obsolete"
    finally:
        srv.server_close()


# ---------------------------------------------------------------------------
# 2. Readiness Score (5-factor 0-100) & PR Proof Merge Confidence in Snapshot
# ---------------------------------------------------------------------------


def test_snapshot_readiness_score_and_merge_confidence(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "score-repo")
    ep = _create_epic(repo, "specs/EPIC_001_SCR", "EPIC_001_SCR")
    (ep / "evidence").mkdir(parents=True, exist_ok=True)
    log_p = ep / "evidence" / "verify-S1-00.log"
    log_p.write_text(
        "EOS Verification Receipt (v1.8.0)\nCard: S1-00\nEpic: EPIC_001_SCR\n"
        "Agent: worker-1\nGit HEAD: abcdef1\nCommand: pytest\nStatus: PASS\nExit Code: 0\n"
        "Finished (UTC): 2026-12-09T12:00:00Z\nDuration (s): 0.2\n",
        encoding="utf-8",
    )
    digest = hashlib.sha256(log_p.read_bytes()).hexdigest()

    # Done dependency card S1-00 (should NOT have readiness_score because status=done)
    (ep / "_cns" / "work" / "S1-00.md").write_text(
        "---\nid: S1-00\ntitle: \"Done dep\"\nstage: S1\nstatus: done\n"
        "owns_paths: [src/a.py]\n"
        f"evidence: [evidence/verify-S1-00.log]\nevidence_hashes:\n  evidence/verify-S1-00.log: sha256:{digest}\n"
        "---\n\n## Acceptance\n\n- Done.\n",
        encoding="utf-8",
    )
    # High score unclaimed todo card S1-01 -> 100 (high)
    (ep / "_cns" / "work" / "S1-01.md").write_text(
        "---\nid: S1-01\ntitle: \"Ready High\"\nstage: S1\nstatus: todo\n"
        "owns_paths: [src/b.py]\ndepends_on: [S1-00]\n"
        "---\n\n## Acceptance\n\n- Tests pass.\n",
        encoding="utf-8",
    )
    # Medium score unclaimed todo card S1-02 -> missing owns_paths (-25) -> 75 (medium)
    (ep / "_cns" / "work" / "S1-02.md").write_text(
        "---\nid: S1-02\ntitle: \"Ready Medium\"\nstage: S1\nstatus: todo\n"
        "depends_on: [S1-00]\n"
        "---\n\n## Acceptance\n\n- Criteria present.\n",
        encoding="utf-8",
    )
    # Draft score unclaimed todo card S1-03 -> protected conflict (-15), unresolved dep (-20), no acceptance (-25), rewound (-15) -> 25 (draft)
    (ep / "_cns" / "work" / "S1-03.md").write_text(
        "---\nid: S1-03\ntitle: \"Ready Draft\"\nstage: S1\nstatus: todo\n"
        "owns_paths: [secrets/key.yaml]\ndepends_on: [S1-01]\nrewound_at_epoch: 2\n"
        "---\n\n## Scope\n\nDraft only.\n",
        encoding="utf-8",
    )
    # Claimed card S1-04 -> must NOT expose readiness_score
    (ep / "_cns" / "work" / "S1-04.md").write_text(
        "---\nid: S1-04\ntitle: \"Claimed Card\"\nstage: S1\nstatus: in_progress\nagent: worker-a\n"
        "owns_paths: [src/c.py]\n---\n\n## Acceptance\n\n- WIP.\n",
        encoding="utf-8",
    )

    snap = cns_site.site_snapshot(repo, exclude_private=True, epic_mod=epic_mod)
    by_id = {it["id"]: it for it in snap["items"]}

    assert "readiness_score" not in by_id["S1-00"]
    assert "readiness_score" not in by_id["S1-04"]

    rs1 = by_id["S1-01"]["readiness_score"]
    assert rs1["score"] == 100
    assert rs1["band"] == "high"
    assert len(rs1["reasons"]) == 5

    rs2 = by_id["S1-02"]["readiness_score"]
    assert rs2["score"] == 75
    assert rs2["band"] == "medium"

    rs3 = by_id["S1-03"]["readiness_score"]
    assert rs3["score"] == 25
    assert rs3["band"] == "draft"

    # Merge Confidence in proof_readiness
    pr = snap["proof_readiness"]
    assert isinstance(pr.get("merge_confidence"), dict)
    assert pr["merge_confidence"]["level"] in ("HIGH", "MEDIUM", "LOW")
    assert "Merge Confidence:" in pr["merge_confidence"]["summary_line"]
    pr_cards = {c["id"]: c for c in pr["cards"]}
    assert pr_cards["S1-00"]["merge_confidence"]["level"] in ("HIGH", "MEDIUM")
    assert pr_cards["S1-01"]["merge_confidence"]["level"] == "LOW"


# ---------------------------------------------------------------------------
# 3. $0 Local EOS Chat Assistant v1.8.0
# ---------------------------------------------------------------------------


def test_local_assistant_v180_highlights_and_exact_counts(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "chat-v180-repo")
    _create_epic(repo, "specs/EPIC_030_CHT", "EPIC_030_CHT")
    snap = cns_site.site_snapshot(repo, exclude_private=True, epic_mod=epic_mod)

    res = cns_control.handle_chat_message(repo, snap, "What's new in EOS v1.8.0?", writable=False)
    assert res["provider"] == "local"
    reply = res["reply"]
    for expected in (
        "37/37/2/20/75/77",
        "75",
        "16",
        "gemini-cli",
        "DOC-01`..`DOC-21",
        "67 Lean 4",
        "12 TLA+",
        "15",
        "28 templates",
        "19 blueprints",
        "/cns-design",
        "/cns-govern",
        "46 operational handbooks",
        "inbox_only",
        "ready --score",
        "Merge Confidence",
        "cns_factory.yaml",
    ):
        assert expected in reply, f"Missing {expected!r} in v1.9.1 chat reply"

    focused = [
        ("How does eos intake and inbox_only work?", ["evaluate_inbox_quarantine_gate", "inbox_only", "37/37/2/20/75/77"]),
        ("Explain ready --score bands", ["owns_paths", "## Acceptance", "depends_on", "protected_paths"]),
        ("What is Merge Confidence?", ["HIGH", "MEDIUM", "LOW"]),
        ("How does eos factory export work?", ["cns_factory.yaml", "evaluate_factory_apply_gate"]),
        ("What does DOC-18 check?", ["index.lock", "--fix-stale-locks", "CnsStaleLockRace.tla"]),
        ("How does release playbook gate-check work?", ["init-playbook", "gate-check", "check_receipt_head_freshness"]),
        ("Tell me about /cns-design and gemini-cli", ["/cns-design", "gemini-cli", "workspace.google.com/gemini"]),
    ]
    for prompt, tokens in focused:
        r = cns_control.handle_chat_message(repo, snap, prompt, writable=False)
        assert r["provider"] == "local"
        for tok in tokens:
            assert tok.lower() in r["reply"].lower(), f"Missing {tok!r} for {prompt!r}"


# ---------------------------------------------------------------------------
# 4. 14-Language RTL i18n, CSS Logical Properties, Mobile Touch Targets & Node DOM
# ---------------------------------------------------------------------------


def test_v180_i18n_14_locales_and_rtl_mobile_css() -> None:
    locales_meta = json.loads((I18N_DIR / "locales.json").read_text(encoding="utf-8"))
    codes = [m["code"] for m in locales_meta]
    assert len(codes) == 14

    en_cat = json.loads((I18N_DIR / "en.json").read_text(encoding="utf-8"))
    assert en_cat["topbar.inbox"] == "Attention"

    html_text = (ASSETS_DIR / "index.html").read_text(encoding="utf-8")
    assert 'id="topInboxBtn"' in html_text
    assert 'id="topInboxUnreadBadge"' in html_text
    assert 'data-i18n="topbar.inbox">Attention<' in html_text

    v18_keys = [
        k for k in en_cat
        if k in ("topbar.inbox", "topbar.inbox_title")
        or k.startswith(("inbox.", "ready_score.", "proof.confidence_", "releases."))
    ]
    assert len(v18_keys) == 58

    for code in codes:
        cat = json.loads((I18N_DIR / f"{code}.json").read_text(encoding="utf-8"))
        for k in v18_keys:
            assert k in cat and isinstance(cat[k], str) and cat[k].strip(), f"Missing/empty {k!r} in {code}.json"

    zh_cat = json.loads((I18N_DIR / "zh.json").read_text(encoding="utf-8"))
    zhtw_cat = json.loads((I18N_DIR / "zh-TW.json").read_text(encoding="utf-8"))
    diff = sum(1 for k in v18_keys if zh_cat[k] != zhtw_cat[k])
    assert diff >= int(len(v18_keys) * 0.70), f"zh vs zh-TW differed on only {diff}/{len(v18_keys)} keys"

    js_text = (ASSETS_DIR / "app.js").read_text(encoding="utf-8")
    assert not re.search(r'fetch\(\s*["\']/api/', js_text), "Hardcoded /api/ fetch found in app.js"

    css_text = (ASSETS_DIR / "styles.css").read_text(encoding="utf-8")
    v18_css_start = css_text.index("/* v1.8.0 Inbox Quarantine, 1-Click Triage Drawer, Ready Score & Merge Confidence */")
    v18_css = css_text[v18_css_start:]
    for bad_dir_prop in ("margin-left:", "margin-right:", "padding-left:", "padding-right:", "border-left:", "border-right:"):
        assert bad_dir_prop not in v18_css, f"Non-RTL logical property {bad_dir_prop!r} in v1.8.0 CSS"
    assert "min-height: 40px;" in v18_css
    assert "@media (max-width: 640px)" in v18_css
    assert "grid-template-columns: 1fr;" in v18_css
    assert '[dir="rtl"] .inbox-triage-drawer' in v18_css


def test_v180_frontend_node_dom_triage_ready_score_confidence_and_rtl() -> None:
    out = _run_node(
        r'''
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

const localesMeta = JSON.parse(fs.readFileSync("framework/site_assets/i18n/locales.json", "utf8"));
const bundles = {};
for (const m of localesMeta) {
  bundles[m.code] = JSON.parse(fs.readFileSync(`framework/site_assets/i18n/${m.code}.json`, "utf8"));
}

const byId = new Map();
const makeClassList = (el) => ({
  add: (...c) => { el.className = Array.from(new Set([...String(el.className || "").split(/\s+/).filter(Boolean), ...c])).join(" "); },
  remove: (...c) => { el.className = String(el.className || "").split(/\s+/).filter((x) => x && !c.includes(x)).join(" "); },
  toggle: () => {},
  contains: (c) => String(el.className || "").split(/\s+/).filter(Boolean).includes(c),
});
const makeEl = (tag, props = {}) => {
  let htmlBuf = "";
  const el = {
    tagName: String(tag).toUpperCase(),
    id: props.id || "",
    className: props.className || "",
    hidden: Boolean(props.hidden),
    open: false,
    value: "",
    textContent: "",
    children: [],
    attrs: {},
    dataset: props.dataset || {},
    style: {},
    get innerHTML() { return htmlBuf; },
    set innerHTML(val) {
      htmlBuf = String(val == null ? "" : val);
      const idMatches = htmlBuf.matchAll(/\bid="([^"]+)"/g);
      for (const m of idMatches) {
        if (!byId.has(m[1])) makeEl("div", { id: m[1] });
      }
    },
    setAttribute(k, v) { this.attrs[k] = String(v); if (k === "dir") this.dir = String(v); if (k === "lang") this.lang = String(v); },
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    appendChild(c) { c.parentNode = this; this.children.push(c); if (c.id) byId.set(c.id, c); return c; },
    removeChild() {},
    insertBefore(c) { this.children.push(c); if (c.id) byId.set(c.id, c); return c; },
    remove() {},
    focus() {},
    scrollIntoView() {},
    showModal() { this.open = true; },
    close() { this.open = false; },
    addEventListener() {},
    closest() { return null; },
    querySelector(sel) { return (typeof sel === "string" && sel.startsWith("#")) ? (byId.get(sel.slice(1)) || null) : null; },
    querySelectorAll() { return []; },
  };
  Object.assign(el, props);
  el.classList = makeClassList(el);
  if (el.id) byId.set(el.id, el);
  return el;
};

const root = makeEl("html", { lang: "en-US", dir: "ltr" });
const body = makeEl("body");
const tabsBar = makeEl("div", { className: "tabs-bar" });
const navTabs = makeEl("nav", { className: "tabs" });
for (const t of ["overview", "kanban", "epics", "graphs", "audit", "chronology"]) {
  navTabs.appendChild(makeEl("button", { id: `tab-${t}`, className: "tab-btn", dataset: { tab: t } }));
}
tabsBar.appendChild(navTabs);
body.appendChild(tabsBar);
const mainEl = makeEl("main", { className: "main" });
for (const p of ["overview", "kanban", "epics", "graphs", "audit", "chronology", "board"]) {
  mainEl.appendChild(makeEl("section", { id: `panel-${p}`, className: "tab-panel" }));
}
body.appendChild(mainEl);
for (const id of [
  "repoTitle", "repoMeta", "count-kanban", "count-epics", "count-graphs", "count-audit", "count-chronology",
  "globalSearch", "globalSearchClear", "globalSearchKbd", "refreshBtn", "autoRefreshWrap", "autoRefreshChk",
  "quickAddBtn", "alertsToggleBtn", "settingsBtn", "chatToggleBtn", "chatCloseBtn", "chatForm", "chatInput",
  "chatFabWrap", "chatFabBtn", "chatFabHideBtn", "inspectorDialog", "inspectorTitle", "inspectorBadges",
  "inspectorBody", "cmdPalette", "cmdPaletteInput", "cmdPaletteList", "cmdPaletteBtn", "exportMenuWrap",
  "exportMenuBtn", "exportDropdown", "toastStack", "topInboxBtn", "topInboxUnreadBadge",
  "portfolioControlsWrap", "portfolioRepoSelect", "portfolioDrawerBtn", "portfolioCountBadge",
  "globalTrustAlertBanner", "serverReloadBtn", "serverRestartBanner",
  "popoutHeaderBar", "popoutRepoName", "popoutTabTitle", "popoutAutoRefreshWrap",
  "popoutAutoRefreshChk", "popoutLiveBadge", "dockBackBtn", "popoutActiveBanner"
]) {
  body.appendChild(makeEl(id.includes("Dialog") || id === "cmdPalette" ? "dialog" : "div", { id }));
}

const snap = {
  meta: { repo_id: "r1", repo_name: "Repo 1", enabled_modules: ["releases", "github_bridge"], counts: {} },
  streams: [
    { id: "inbox", title: "Inbox", kind: "triage_inbox", category: "inbox", color: "#d97706", private: true, deletable: false, auto_dispatch: false, item_count: 1 },
    { id: "epics", title: "Epics", kind: "epics_dir", category: "epics", color: "#2563eb", private: false, deletable: false, item_count: 2 },
    { id: "ideas", title: "Ideas", kind: "epic_stream", category: "ideas", color: "#8b5cf6", private: true, deletable: true, item_count: 0 },
  ],
  epics: [
    { id: "EPIC_000_INB", stream_id: "inbox", title: "Inbox Triage", health: "active" },
    { id: "EPIC_001_ALP", stream_id: "epics", title: "Alpha", health: "active" },
  ],
  items: [
    {
      uid: "EPIC_000_INB/INB-20261209-001",
      id: "INB-20261209-001",
      item_kind: "card",
      epic_id: "EPIC_000_INB",
      stream_id: "inbox",
      stream_title: "Inbox",
      title: 'Untrusted Drop <img src=x onerror=alert(1)>',
      status: "todo",
      effective_status: "held",
      claimed: false,
      hold: true,
      quarantine: true,
      auto_dispatch: false,
      trust_tier: "untrusted_external",
      source_channel: "email_gmail",
      tags: ["intake"],
      readiness_score: {
        score: 40,
        band: "draft",
        reasons: ["0/25 missing owns_paths"],
        factors: [
          { key: "owns_paths", passed: false, points: 0, max_points: 25 },
          { key: "acceptance", passed: true, points: 25, max_points: 25 },
          { key: "depends_on", passed: false, points: 0, max_points: 20 },
          { key: "protected_paths", passed: true, points: 15, max_points: 15 },
          { key: "verify_history", passed: false, points: 0, max_points: 15 },
        ],
      },
    },
    {
      uid: "EPIC_001_ALP/S1-01",
      id: "S1-01",
      item_kind: "card",
      epic_id: "EPIC_001_ALP",
      stream_id: "epics",
      stream_title: "Epics",
      title: "High Ready Card",
      status: "todo",
      effective_status: "ready",
      claimed: false,
      tags: [],
      readiness_score: {
        score: 100,
        band: "high",
        reasons: ["+25 owns_paths declared"],
        factors: [
          { key: "owns_paths", passed: true, points: 25, max_points: 25 },
          { key: "acceptance", passed: true, points: 25, max_points: 25 },
          { key: "depends_on", passed: true, points: 20, max_points: 20 },
          { key: "protected_paths", passed: true, points: 15, max_points: 15 },
          { key: "verify_history", passed: true, points: 15, max_points: 15 },
        ],
      },
    },
    {
      uid: "EPIC_001_ALP/S1-02",
      id: "S1-02",
      item_kind: "card",
      epic_id: "EPIC_001_ALP",
      stream_id: "epics",
      stream_title: "Epics",
      title: "Done Verified Card",
      status: "done",
      effective_status: "done",
      claimed: false,
      tags: [],
    },
  ],
  decisions: [],
  owner_inbox: [],
  dag: { nodes: [], edges: [] },
  knowledge: { nodes: [], edges: [] },
  audit: { stale_evidence: [], awaiting_owner: [], overdue_ledger: [], parse_errors: [] },
  proof_readiness: {
    total_cards: 1, done_cards: 1, ready_cards: 1, blocked_cards: 0,
    config: { strict_scope: false, require_cross_model: false, require_head_match: true },
    merge_confidence: { level: "HIGH", summary_line: "Merge Confidence: HIGH — all receipts fresh.", primary_blocker: null, reasons: [] },
    cards: [{
      epic: "EPIC_001_ALP", id: "S1-02", title: "Done Verified Card", status: "done",
      is_private: false, proof_ready: true, has_valid_receipt: true, hash_matches: true,
      has_owns_paths: true, cross_model_distinct: true, same_model_self_audit: false, issues: [],
      merge_confidence: { level: "HIGH", summary_line: "Merge Confidence: HIGH — all receipts fresh. <script>bad</script>", primary_blocker: null, reasons: [] },
    }],
  },
};

const win = {
  location: { hash: "#kanban", search: "", pathname: "/", href: "http://127.0.0.1:8765/" },
  history: { replaceState() {} },
  localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  matchMedia: () => ({ matches: false, addEventListener() {} }),
  __EOS_SNAPSHOT__: snap,
  __EOS_RUNTIME__: {
    live_api: "/api/snapshot.json",
    writable: true,
    csrf_token: "tok",
    card_edit_api: "/api/card/edit",
    card_snooze_api: "/api/card/snooze",
    inbox_promote_api: "/api/inbox/promote",
    inbox_route_api: "/api/inbox/route",
    inbox_drop_api: "/api/inbox/drop",
  },
  __EOS_I18N_META__: localesMeta,
  __EOS_I18N_EN__: bundles.en,
  __EOS_I18N_BUNDLES__: bundles,
  addEventListener() {},
};
const doc = {
  body,
  documentElement: root,
  getElementById: (id) => byId.get(id) || null,
  createElement: (tag) => makeEl(tag),
  querySelector: (sel) => (sel === ".tabs-bar" ? tabsBar : sel === "main.main" ? mainEl : null),
  querySelectorAll: () => [],
  addEventListener() {},
};
const sandbox = {
  window: win, document: doc, navigator: { languages: ["en-US"], language: "en-US" },
  localStorage: win.localStorage, history: win.history, HTMLDialogElement: function() {},
  AbortController, ResizeObserver: class { observe() {} disconnect() {} },
  URL, Blob, URLSearchParams, Intl, Map, Set, Array, Object, Number, String, Boolean, Math, Date, RegExp, JSON, Promise, Error,
  setTimeout, clearTimeout, setInterval: () => 1, clearInterval: () => {}, requestAnimationFrame: () => 1, cancelAnimationFrame: () => {}, console,
  module: { exports: {} },
};
sandbox.HTMLDialogElement.prototype = { closedBy: "any" };
sandbox.globalThis = sandbox;
vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), sandbox);
const app = sandbox.module.exports;

(async () => {
  // 1. Stream #1 Inbox protections
  assert.strictEqual(app.isInboxStream(snap.streams[0]), true);
  assert.strictEqual(app.isStreamDeletable(snap.streams[0]), false);
  const reassignTgts = app.getEligibleReassignTargetStreams(snap.streams, snap.epics, "ideas");
  assert.deepStrictEqual(reassignTgts.map((s) => s.id), ["epics"]);
  assert.deepStrictEqual(app.getEligibleInboxPromoteEpics(snap).map((e) => e.id), ["EPIC_001_ALP"]);
  assert.deepStrictEqual(app.getEligibleInboxRouteStreams(snap).map((s) => s.id), ["epics", "ideas"]);

  // 2. Kanban column & card hover bar + ready --score micro-pill
  app.renderKanban();
  const kanbanHtml = byId.get("panel-kanban").innerHTML;
  assert(kanbanHtml.includes("Quarantine · Auto-Dispatch Off"));
  assert(kanbanHtml.includes("1 untriaged"));
  assert(!kanbanHtml.includes("<img src=x"), "XSS in inbox card must be escaped");

  const inbCardHtml = app.renderKanbanCard(snap.items[0]);
  const qbtnCount = (inbCardHtml.match(/class="k-card-qbtn/g) || []).length;
  assert.strictEqual(qbtnCount, 2, "Inbox card hover bar must have max 2 actions (Triage, Snooze)");
  assert(inbCardHtml.includes("Triage") && inbCardHtml.includes("Snooze"));

  const highCardHtml = app.renderKanbanCard(snap.items[1]);
  assert(highCardHtml.includes("ready-score-pill is-high"));
  assert(highCardHtml.includes("Ready 100"));

  const doneCardHtml = app.renderKanbanCard(snap.items[2]);
  assert(!doneCardHtml.includes("ready-score-pill"), "Done card must NOT render ready --score micro-pill");

  // 3. Card Inspector: 1-Click Triage Drawer + Ready Score 5-factor breakdown
  app.openItemInspector("EPIC_000_INB/INB-20261209-001");
  const inbInspHtml = byId.get("inspectorBody").innerHTML;
  assert(inbInspHtml.includes('id="inboxTriagePanel"'));
  assert(inbInspHtml.includes('id="inboxPromoteConfirmChk"'));
  assert(inbInspHtml.includes('id="inboxRouteStreamSel"'));
  assert(inbInspHtml.includes('id="inboxSnooze7dBtn"'));
  assert(inbInspHtml.includes('data-inbox-drop-chip="Duplicate"'));
  assert(inbInspHtml.includes('id="inspReadyScoreDetails"'));

  // 4. Card Inspector: Merge Confidence 1-line badge in #inspProofReadinessDetails > summary & XSS escaping
  app.openItemInspector("EPIC_001_ALP/S1-02");
  const proofInspHtml = byId.get("inspectorBody").innerHTML;
  assert(proofInspHtml.includes('id="inspProofReadinessDetails"'));
  assert(proofInspHtml.includes("Merge Confidence: HIGH"));
  assert(!proofInspHtml.includes("<script>bad</script>"));
  assert(proofInspHtml.includes("&lt;script&gt;bad&lt;/script&gt;"));

  // 5. Releases module Playbook banner
  const escHtml = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const relHtml = app.renderReleasesModuleBody({ summary: {}, releases: [], incidents: [], open_p0_p1_bugs: [] });
  assert(relHtml.includes(escHtml(bundles.en["releases.playbook_title"])));
  assert(relHtml.includes("epic.py rel gate-check"));

  // 6. All 14 locales + RTL (ar, he)
  for (const m of localesMeta) {
    await app.setLocale(m.code);
    assert.strictEqual(root.dir, m.direction);
    app.openItemInspector("EPIC_000_INB/INB-20261209-001");
    const locBody = byId.get("inspectorBody").innerHTML;
    assert(locBody.includes(bundles[m.code]["inbox.triage_panel_title"]) || locBody.includes(bundles[m.code]["inbox.promote_btn"]));
  }

  console.log("NODE_V18_DASHBOARD_TRIAGE_OK");
})().catch((err) => { console.error(err); process.exit(1); });
'''
    )
    assert "NODE_V18_DASHBOARD_TRIAGE_OK" in out


def test_direct_to_you_read_stamp_and_unread_read_all_filters() -> None:
    """Direct-to-You mailbox clearly stamps read messages and separates Unread / Read / All."""
    assets_dir = Path(__file__).resolve().parents[1] / "framework" / "site_assets"
    app_js = (assets_dir / "app.js").read_text(encoding="utf-8")
    styles_css = (assets_dir / "styles.css").read_text(encoding="utf-8")

    # Filter state & UI wiring
    assert 'humanAttentionFilter: "unread"' in app_js
    assert 'data-human-att-filter="unread"' in app_js
    assert 'data-human-att-filter="read"' in app_js
    assert 'data-human-att-filter="all"' in app_js
    assert 't("board.read_stamp")' in app_js
    assert 't("board.view_read_btn"' in app_js
    assert 'data-read-stamp="true"' in app_js
    assert 'it._effectiveUnread ? "is-unread" : "is-read"' in app_js

    # CSS visual distinction (including RTL-safe border-inline-start)
    assert ".attention-item.is-read" in styles_css
    assert ".pill-read-stamp" in styles_css
    assert ".attention-filter-bar" in styles_css
    assert ".attention-empty-caught-up" in styles_css

    # All 14 locales translate every new Direct-to-You filter & read-stamp key
    locales = json.loads((assets_dir / "i18n" / "locales.json").read_text(encoding="utf-8"))
    required_keys = (
        "board.read_stamp",
        "board.filter_unread_count",
        "board.filter_read_count",
        "board.filter_all_count",
        "board.view_read_btn",
        "board.no_read_messages",
    )
    for entry in locales:
        cat = json.loads((assets_dir / "i18n" / f"{entry['code']}.json").read_text(encoding="utf-8"))
        for key in required_keys:
            assert key in cat and isinstance(cat[key], str) and cat[key].strip()


def test_live_restart_command_includes_repo_root_and_actual_launcher(tmp_path: Path) -> None:
    """Upgrade banner restart command anchors to exact repo_root and framework/ vs eos/ launcher."""
    # 1. Consuming repo (eos/epic.py) with spaces in path
    consumer = tmp_path / "my project"
    (consumer / "eos").mkdir(parents=True)
    (consumer / "eos" / "epic.py").write_text("# stub\n", encoding="utf-8")

    class _DummyCtx:
        def __init__(self, root: Path, writable: bool, exclude_private: bool = False) -> None:
            self.repo_root = root
            self.requested_writable = writable
            self.writable = writable
            self.exclude_private = exclude_private

    cmd_consumer = cns_site._build_live_restart_command(_DummyCtx(consumer, writable=True), port=8765)
    assert f"cd '{consumer.resolve()}' && python3 eos/epic.py site serve --writable --port 8765" == cmd_consumer

    # 2. EOS source repo (framework/epic.py) with --exclude-private
    cns_src = tmp_path / "cns_src"
    (cns_src / "framework").mkdir(parents=True)
    (cns_src / "framework" / "epic.py").write_text("# stub\n", encoding="utf-8")
    cmd_src = cns_site._build_live_restart_command(_DummyCtx(cns_src, writable=True, exclude_private=True), port=8777)
    assert f"cd {cns_src.resolve()} && python3 framework/epic.py site serve --writable --exclude-private --port 8777" == cmd_src

    # 3. Frontend prefers svs.restart_command when supplied by live localhost server
    app_js = (Path(__file__).resolve().parents[1] / "framework" / "site_assets" / "app.js").read_text(encoding="utf-8")
    assert "function getRestartServerCommand(svs)" in app_js
    assert "svs.restart_command" in app_js
    assert "getRestartServerCommand(svs)" in app_js


