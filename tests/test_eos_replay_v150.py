"""Tests for framework/eos_replay.py and framework/site_assets/replay.html (EPIC_022_ONB S1-02)."""

from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
FRAMEWORK_DIR = REPO_ROOT / "framework"
if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))

import eos_replay  # noqa: E402
import eos_site  # noqa: E402


def _run_git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env.update(
        {
            "GIT_AUTHOR_NAME": "Private Author",
            "GIT_AUTHOR_EMAIL": "private-author@secret-corp.example",
            "GIT_COMMITTER_NAME": "Private Committer",
            "GIT_COMMITTER_EMAIL": "private-committer@secret-corp.example",
        }
    )
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        env=env,
        check=True,
    )


def _init_sample_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "sample_repo"
    repo.mkdir(parents=True)
    _run_git(repo, "init")

    # Shared repo config
    (repo / "eos").mkdir()
    (repo / "eos" / "eos_repo_config.yaml").write_text(
        "repo_id: sample-replay-repo\n"
        "repo_name: Sample Replay Repo\n"
        "streams:\n"
        "  - id: epics\n"
        "    title: Public Epics\n"
        "    path: specs\n"
        "    kind: eos_epics\n"
        "    private: false\n"
        "  - id: ops\n"
        "    title: Ops Stream\n"
        "    path: ops_specs\n"
        "    kind: eos_epics\n"
        "    category: ops\n"
        "    private: false\n",
        encoding="utf-8",
    )

    # Public epic with 2 public cards + 1 visibility: private card
    ep = repo / "specs" / "EPIC_001_PUB"
    (ep / "_eos" / "work").mkdir(parents=True)
    (ep / "evidence").mkdir(parents=True)
    (ep / "_eos" / "EPIC.md").write_text(
        "---\n"
        "id: EPIC_001_PUB\n"
        "title: \"Public Build Epic\"\n"
        "status: in_progress\n"
        "---\n\n# EPIC_001_PUB\n",
        encoding="utf-8",
    )

    verify_log_s1 = ep / "evidence" / "verify-S1-01.log"
    verify_log_s1.write_text(
        "EOS Verification Receipt (v1.4.0)\n"
        "Card: S1-01\n"
        "Epic: EPIC_001_PUB\n"
        "Agent: worker-alpha\n"
        "Writer Model Family: gemini\n"
        "Auditor Model Family: claude\n"
        "Git HEAD: abcdef123456\n"
        f"Command: python -m pytest -q {repo}/tests/test_app.py\n"
        "Status: PASS\n"
        "Exit Code: 0\n"
        "Started (UTC): 2026-12-08T14:05:00Z\n"
        "Finished (UTC): 2026-12-08T14:06:00Z\n"
        "Duration (s): 1.25\n",
        encoding="utf-8",
    )
    import hashlib
    s1_sha = hashlib.sha256(verify_log_s1.read_bytes()).hexdigest()

    (ep / "_eos" / "work" / "S1-01.md").write_text(
        "---\n"
        "id: S1-01\n"
        "title: \"Build core engine\"\n"
        "stage: S1\n"
        "status: done\n"
        "agent: worker-alpha\n"
        "priority: 1\n"
        "writer_model_family: gemini\n"
        "auditor_model_family: claude\n"
        "telemetry:\n"
        "  tokens: 1200\n"
        "  cost_usd: 0.42\n"
        "evidence:\n"
        "  - evidence/verify-S1-01.log\n"
        "evidence_hashes:\n"
        f"  evidence/verify-S1-01.log: sha256:{s1_sha}\n"
        "---\n\n"
        "## History\n\n"
        "- 2026-12-08 09:00 ET — created (todo)\n"
        "- 2026-12-08 09:02 ET — status todo → in_progress; agent worker-alpha assigned.\n"
        "- 2026-12-08 09:10 ET — status in_progress → done; verified.\n",
        encoding="utf-8",
    )

    (ep / "_eos" / "work" / "S1-02.md").write_text(
        "---\n"
        "id: S1-02\n"
        "title: \"Add UI layer\"\n"
        "stage: S1\n"
        "status: in_progress\n"
        "agent: worker-beta\n"
        "depends_on:\n"
        "  - S1-01\n"
        "priority: 2\n"
        "telemetry:\n"
        "  tokens: 800\n"
        "  cost_usd: 0.18\n"
        "---\n\n"
        "## History\n\n"
        "- 2026-12-08 09:12 ET — created (todo)\n"
        "- 2026-12-08 09:15 ET — status todo → in_progress; agent worker-beta assigned.\n",
        encoding="utf-8",
    )

    # visibility: private card inside public epic (must NEVER appear in replay)
    (ep / "_eos" / "work" / "S1-99.md").write_text(
        "---\n"
        "id: S1-99\n"
        "title: \"PRIVATE_CARD_SECRET_TITLE\"\n"
        "stage: S1\n"
        "status: done\n"
        "visibility: private\n"
        "agent: secret-agent\n"
        "telemetry:\n"
        "  tokens: 99999\n"
        "  cost_usd: 99.99\n"
        "---\n\n"
        "## History\n\n"
        "- 2026-12-08 09:20 ET — created (todo) PRIVATE_HISTORY_SECRET\n",
        encoding="utf-8",
    )
    (ep / "evidence" / "verify-S1-99.log").write_text(
        "EOS Verification Receipt\nCard: S1-99\nStatus: PASS\nFinished (UTC): 2026-12-08T14:21:00Z\n",
        encoding="utf-8",
    )

    # Private stream epic
    priv_ep = repo / ".eos-local" / "streams" / "EPIC_002_PRV"
    (priv_ep / "_eos" / "work").mkdir(parents=True)
    (repo / ".eos-local" / "eos_local_streams.yaml").write_text(
        "streams:\n"
        "  - id: founder_private\n"
        "    path: .eos-local/streams/EPIC_002_PRV\n"
        "    private: true\n",
        encoding="utf-8",
    )
    (priv_ep / "_eos" / "EPIC.md").write_text(
        "---\nid: EPIC_002_PRV\ntitle: \"PRIVATE_STREAM_SECRET\"\nstatus: in_progress\n---\n",
        encoding="utf-8",
    )
    (priv_ep / "_eos" / "work" / "S1-01.md").write_text(
        "---\nid: S1-01\ntitle: \"PRIVATE_STREAM_CARD\"\nstatus: done\n---\n",
        encoding="utf-8",
    )

    # Ops stream epic
    ops_ep = repo / "ops_specs" / "EPIC_003_OPS"
    (ops_ep / "_eos" / "work").mkdir(parents=True)
    (ops_ep / "_eos" / "EPIC.md").write_text(
        "---\nid: EPIC_003_OPS\ntitle: \"OPS_STREAM_SECRET\"\ncategory: ops\n---\n",
        encoding="utf-8",
    )
    (ops_ep / "_eos" / "work" / "CRM-01.md").write_text(
        "---\nid: CRM-01\ntitle: \"OPS_CRM_CONTACT_SECRET\"\nstage: CRM\nstatus: done\n---\n",
        encoding="utf-8",
    )

    # Board files: raw messages, invites, moderation, control, plus collision/retry telemetry
    bdir = repo / ".eos-board"
    bdir.mkdir()
    (bdir / "invites.json").write_text(
        json.dumps({"invites": [{"token_hash": "INVITE_SECRET_TOKEN"}]}),
        encoding="utf-8",
    )
    (bdir / "moderation.json").write_text(
        json.dumps({"queue": [{"text": "MODERATION_SECRET_TEXT"}]}),
        encoding="utf-8",
    )
    (bdir / "control.json").write_text(
        json.dumps(
            {
                "paused": False,
                "paused_at": "2026-12-08T14:08:00Z",
                "resumed_at": "2026-12-08T14:09:00Z",
                "reason": "OWNER_SECRET_PAUSE_REASON",
                "paused_by": "secret_owner_handle",
            }
        ),
        encoding="utf-8",
    )
    board_msgs = [
        {
            "id": "MSG-1",
            "ts": "2026-12-08T14:03:00Z",
            "from": "raw_secret_sender",
            "to": "@all",
            "kind": "note",
            "message": "RAW_BOARD_CHAT_SECRET_TEXT",
        },
        {
            "id": "MSG-2",
            "ts": "2026-12-08T14:04:00Z",
            "from": "raw_secret_sender",
            "to": "@all",
            "kind": "warning",
            "epic": "EPIC_001_PUB",
            "card": "S1-01",
            "message": "Worktree owns_paths collision prevented on S1-01: RAW_COLLISION_DETAIL",
        },
        {
            "id": "MSG-3",
            "ts": "2026-12-08T14:07:00Z",
            "from": "raw_secret_sender",
            "to": "@all",
            "kind": "warning",
            "epic": "EPIC_001_PUB",
            "card": "S1-02",
            "message": "retry loop detected on S1-02: RAW_RETRY_DETAIL",
        },
    ]
    (bdir / "messages.jsonl").write_text(
        "\n".join(json.dumps(m) for m in board_msgs) + "\n",
        encoding="utf-8",
    )

    # Forbidden files that eos_replay must never read or leak
    (repo / ".eos-local" / "reclaim-diffs").mkdir(parents=True)
    (repo / ".eos-local" / "reclaim-diffs" / "S1-01.diff").write_text(
        "RECLAIM_DIFF_SECRET_SENTINEL\n", encoding="utf-8"
    )
    (repo / "OWNER_INBOX.md").write_text("OWNER_INBOX_SECRET_SENTINEL\n", encoding="utf-8")

    # Git commits (including host path / email / private card commit)
    (repo / "README.md").write_text("# Sample Repo\n", encoding="utf-8")
    _run_git(repo, "add", "README.md", "eos", "specs")
    _run_git(
        repo,
        "commit",
        "-m",
        f"feat(S1-01): ship engine from /Users/alice/dev/secret and alice@secret-corp.example",
    )
    (repo / "CHANGELOG.md").write_text("S1-99 update\n", encoding="utf-8")
    _run_git(repo, "add", "CHANGELOG.md")
    _run_git(repo, "commit", "-m", "chore(S1-99): PRIVATE_COMMIT_DO_NOT_LEAK")

    return repo


def test_evaluate_replay_export_filter_exhaustive() -> None:
    expected_strip_classes = {"board_raw", "owner_inbox", "repo_root", "unredacted_diff", "ops_pii"}
    for vis in eos_replay.REPLAY_STREAM_VISIBILITIES:
        for ev_cls in eos_replay.REPLAY_EVENT_CLASSES:
            for mod_t in eos_replay.REPLAY_MODULE_TYPES:
                for inc_cost in (False, True):
                    verdict = eos_replay.evaluate_replay_export_filter(vis, ev_cls, mod_t, inc_cost)
                    assert verdict in eos_replay.REPLAY_EXPORT_VERDICTS
                    if vis != "public" or mod_t == "ops" or ev_cls in expected_strip_classes:
                        assert verdict == "strip_event"
                    elif ev_cls == "cost_summary" and not inc_cost:
                        assert verdict == "strip_event"
                    else:
                        assert verdict == "include_event"

    with pytest.raises(ValueError):
        eos_replay.evaluate_replay_export_filter("internal", "card_transition", "core", False)
    with pytest.raises(ValueError):
        eos_replay.evaluate_replay_export_filter("public", "unknown_cls", "core", False)
    with pytest.raises(ValueError):
        eos_replay.evaluate_replay_export_filter("public", "card_transition", "unknown_mod", False)
    with pytest.raises(ValueError):
        eos_replay.evaluate_replay_export_filter("public", "card_transition", "core", "yes")  # type: ignore[arg-type]


def test_compile_replay_bundle_deterministic_and_privacy_safe(tmp_path: Path) -> None:
    repo = _init_sample_repo(tmp_path)

    b1 = eos_replay.compile_replay_bundle(repo)
    b2 = eos_replay.compile_replay_bundle(repo)
    assert b1 == b2

    serialized = json.dumps(b1, sort_keys=True)
    # Must never leak private/ops/board/email/host-path/reclaim-diff/owner-inbox secrets
    forbidden_substrings = [
        "private-author@secret-corp.example",
        "Private Author",
        "PRIVATE_CARD_SECRET_TITLE",
        "PRIVATE_HISTORY_SECRET",
        "PRIVATE_STREAM_SECRET",
        "PRIVATE_STREAM_CARD",
        "OPS_STREAM_SECRET",
        "OPS_CRM_CONTACT_SECRET",
        "RAW_BOARD_CHAT_SECRET_TEXT",
        "RAW_COLLISION_DETAIL",
        "RAW_RETRY_DETAIL",
        "raw_secret_sender",
        "OWNER_SECRET_PAUSE_REASON",
        "secret_owner_handle",
        "INVITE_SECRET_TOKEN",
        "MODERATION_SECRET_TEXT",
        "RECLAIM_DIFF_SECRET_SENTINEL",
        "OWNER_INBOX_SECRET_SENTINEL",
        "PRIVATE_COMMIT_DO_NOT_LEAK",
        "/Users/alice/",
        "alice@secret-corp.example",
        str(repo.resolve()),
    ]
    for needle in forbidden_substrings:
        assert needle not in serialized, f"Leaked forbidden content: {needle}"

    assert eos_site.check_public_secret_hygiene(b1, repo_root=repo) == []

    summary = b1["summary"]
    assert summary["epics_total"] == 1
    assert summary["cards_total"] == 2
    assert summary["cards_done"] == 1
    assert summary["collisions_prevented"] >= 1
    assert summary["retry_loops_caught"] >= 1
    assert summary["board_pauses"] >= 1
    assert summary["board_resumes"] >= 1
    assert summary["verified_receipts"] == 1
    assert summary["cross_model_verified"] == 1
    assert summary["cost_included"] is False
    assert "total_cost_usd" not in summary
    assert b1["events"]
    assert [e["seq"] for e in b1["events"]] == list(range(1, len(b1["events"]) + 1))

    # Cross-model receipt metadata preserved
    receipt_evs = [e for e in b1["events"] if e["kind"] == "verify_receipt"]
    assert len(receipt_evs) == 1
    assert receipt_evs[0]["meta"]["writer_model_family"] == "gemini"
    assert receipt_evs[0]["meta"]["auditor_model_family"] == "claude"
    assert receipt_evs[0]["meta"]["cross_model"] is True
    assert receipt_evs[0]["meta"]["hash_verified"] is True

    # Opt-in cost includes ONLY public cards (0.42 + 0.18 = 0.60), excluding private 99.99
    b_cost = eos_replay.compile_replay_bundle(repo, include_cost=True)
    assert b_cost["summary"]["cost_included"] is True
    assert b_cost["summary"]["total_tokens"] == 2000
    assert b_cost["summary"]["total_cost_usd"] == pytest.approx(0.60, abs=1e-4)


def test_compile_replay_bundle_never_opens_reclaim_diffs_or_owner_inbox(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_sample_repo(tmp_path)
    orig_read_text = Path.read_text

    def _guarded_read_text(self: Path, *args: object, **kwargs: object) -> str:
        norm = self.as_posix()
        if "reclaim-diffs" in norm or norm.endswith("OWNER_INBOX.md"):
            raise AssertionError(f"Forbidden file read attempted: {norm}")
        return orig_read_text(self, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(Path, "read_text", _guarded_read_text)
    bundle = eos_replay.compile_replay_bundle(repo)
    assert bundle["summary"]["cards_total"] == 2


def test_render_replay_html_xss_neutralization_and_csp(tmp_path: Path) -> None:
    repo = tmp_path / "xss_repo"
    repo.mkdir()
    _run_git(repo, "init")
    ep = repo / "specs" / "EPIC_010_XSS"
    (ep / "_eos" / "work").mkdir(parents=True)
    (ep / "_eos" / "EPIC.md").write_text("---\nid: EPIC_010_XSS\ntitle: \"XSS Test\"\n---\n", encoding="utf-8")
    (ep / "_eos" / "work" / "S1-01.md").write_text(
        "---\n"
        "id: S1-01\n"
        "title: '</script><script>alert(1)</script><svg onload=alert(2)>'\n"
        "status: done\n"
        "---\n\n"
        "## History\n\n"
        "- 2026-12-08 10:00 ET — created (todo) javascript:alert(3)\n",
        encoding="utf-8",
    )
    (repo / "x.txt").write_text("x\n", encoding="utf-8")
    _run_git(repo, "add", ".")
    _run_git(repo, "commit", "-m", "feat(S1-01): </script><script>alert(9)</script> <svg onload=alert(9)>")

    bundle = eos_replay.compile_replay_bundle(repo)
    html_out = eos_replay.render_replay_html(bundle, theme="dark")

    assert (
        '<meta http-equiv="Content-Security-Policy" '
        'content="default-src \'none\'; script-src \'unsafe-inline\'; style-src \'unsafe-inline\'; img-src data:;">'
        in html_out
    )
    assert "</script><script>alert(1)</script>" not in html_out
    assert "</script><script>alert(9)</script>" not in html_out
    assert "<svg onload=" not in html_out
    assert "javascript:alert(3)" not in html_out
    assert "\\u003c/script\\u003e" in html_out
    assert eos_site.check_public_secret_hygiene(html_out) == []


def test_render_svg_xml_well_formed_dark_light_and_cost(tmp_path: Path) -> None:
    repo = _init_sample_repo(tmp_path)
    bundle_no_cost = eos_replay.compile_replay_bundle(repo, include_cost=False)
    bundle_with_cost = eos_replay.compile_replay_bundle(repo, include_cost=True)

    # Inject XML special chars into project title (still hygiene-safe) to verify XML escaping
    bundle_no_cost["project"]["title"] = 'Acme <Build> & "Co" \'Test\''

    for th in ("dark", "light"):
        svg_txt = eos_replay.render_replay_summary_svg(bundle_no_cost, theme=th)
        root = ET.fromstring(svg_txt)
        assert root.attrib["viewBox"] == "0 0 1200 630"
        assert root.attrib["width"] == "1200"
        assert root.attrib["height"] == "630"
        assert "Recorded Cost" not in svg_txt
        assert "&lt;Build&gt; &amp; &quot;Co&quot; &apos;Test&apos;" in svg_txt

    svg_cost = eos_replay.render_replay_summary_svg(bundle_with_cost, theme="dark")
    ET.fromstring(svg_cost)
    assert "Recorded Cost: $0.60" in svg_cost


def test_fail_closed_hygiene_refusal() -> None:
    dirty_bundles = [
        {"project": {"title": "Leak"}, "summary": {}, "epics": [], "cards": [], "events": [{"title_sanitized": "/Users/alice/secret/file"}]},
        {"project": {"title": "Leak"}, "summary": {}, "epics": [], "cards": [], "events": [{"title_sanitized": "admin@company.com"}]},
        {"project": {"title": "Leak"}, "summary": {}, "epics": [], "cards": [], "events": [], "repo_root": "/tmp/leaked"},
    ]
    for dirty in dirty_bundles:
        with pytest.raises(eos_site.PublicExportHygieneError):
            eos_replay.render_replay_html(dirty)
        with pytest.raises(eos_site.PublicExportHygieneError):
            eos_replay.render_replay_summary_svg(dirty)


def test_replay_html_asset_zero_cdn_and_zero_unsafe_dom_sinks() -> None:
    tpl = (FRAMEWORK_DIR / "site_assets" / "replay.html").read_text(encoding="utf-8")

    # Zero dangerous DOM/JS sinks
    for forbidden in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"):
        assert forbidden not in tpl, f"Forbidden sink {forbidden!r} found in replay.html"

    # Zero external CDN tags or URLs (only XML SVG namespace allowed)
    assert not re.search(r"<(?:script|link|img|iframe)\b[^>]+(?:src|href)\s*=\s*['\"](?:https?:)?//", tpl, re.IGNORECASE)
    for m in re.finditer(r"https?://[^\s'\"`)]+", tpl, re.IGNORECASE):
        assert m.group(0).startswith("http://www.w3.org/2000/svg"), f"Unexpected external URL: {m.group(0)}"

    # Required interactive controls
    for ctrl_id in (
        "btnPlayPause",
        "btnStepBack",
        "btnStepFwd",
        "timelineScrubber",
        "btnViewSubway",
        "btnViewGantt",
        "btnThemeToggle",
        'data-speed="1"',
        'data-speed="4"',
        'data-speed="10"',
    ):
        assert ctrl_id in tpl


def test_scoped_epic_dirs_private_refusal_symlink_and_usage_ledger(tmp_path: Path) -> None:
    repo = _init_sample_repo(tmp_path)

    # Add a second public epic
    ep2 = repo / "specs" / "EPIC_004_TWO"
    (ep2 / "_eos" / "work").mkdir(parents=True)
    (ep2 / "_eos" / "EPIC.md").write_text("---\nid: EPIC_004_TWO\ntitle: \"Second Public Epic\"\n---\n", encoding="utf-8")
    (ep2 / "_eos" / "work" / "S1-01.md").write_text(
        "---\nid: S1-01\ntitle: \"Second epic card\"\nstatus: todo\n---\n",
        encoding="utf-8",
    )

    # Add .eos-local/usage_ledger.json with both public and private entries
    (repo / ".eos-local" / "usage_ledger.json").write_text(
        json.dumps(
            {
                "events": [
                    {"epic_id": "EPIC_001_PUB", "card_uid": "EPIC_001_PUB/S1-01", "tokens": 500, "cost_usd": 0.15},
                    {"epic_id": "EPIC_001_PUB", "card_uid": "EPIC_001_PUB/S1-99", "tokens": 9000, "cost_usd": 9.00},
                    {"epic_id": "EPIC_002_PRV", "card_uid": "EPIC_002_PRV/S1-01", "tokens": 8000, "cost_usd": 8.00},
                ]
            }
        ),
        encoding="utf-8",
    )

    # Scoped to EPIC_001_PUB only (should exclude EPIC_004_TWO)
    scoped = eos_replay.compile_replay_bundle(repo, epic_dirs=[repo / "specs" / "EPIC_001_PUB"], include_cost=True)
    assert [e["id"] for e in scoped["epics"]] == ["EPIC_001_PUB"]
    assert scoped["summary"]["total_tokens"] == 2500
    assert scoped["summary"]["total_cost_usd"] == pytest.approx(0.75, abs=1e-4)

    # Scoped explicitly to private stream epic -> stripped cleanly
    priv_scoped = eos_replay.compile_replay_bundle(repo, epic_dirs=[repo / ".eos-local" / "streams" / "EPIC_002_PRV"])
    assert priv_scoped["summary"]["epics_total"] == 0
    assert priv_scoped["summary"]["cards_total"] == 0

    # Symlinked epic directory -> refused/skipped
    sym_ep = repo / "specs" / "EPIC_099_SYM"
    sym_ep.symlink_to(repo / "specs" / "EPIC_001_PUB")
    sym_scoped = eos_replay.compile_replay_bundle(repo, epic_dirs=[sym_ep])
    assert sym_scoped["summary"]["epics_total"] == 0


def test_eos_replay_zero_network_imports() -> None:
    src = (FRAMEWORK_DIR / "eos_replay.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    banned_roots = {"urllib", "http", "socket", "ssl", "requests", "httpx", "aiohttp", "ftplib", "smtplib"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".", 1)[0] not in banned_roots
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".", 1)[0] not in banned_roots


def test_compile_example_epic_smoke() -> None:
    ex_dir = REPO_ROOT / "examples" / "EPIC_001_DEM"
    if not ex_dir.is_dir():
        pytest.skip("examples/EPIC_001_DEM not present")
    bundle = eos_replay.compile_replay_bundle(REPO_ROOT, epic_dirs=[ex_dir])
    assert bundle["summary"]["epics_total"] == 1
    assert bundle["summary"]["cards_total"] >= 1
    svg = eos_replay.render_replay_summary_svg(bundle, theme="dark")
    ET.fromstring(svg)
    html_doc = eos_replay.render_replay_html(bundle, theme="auto")
    assert "EPIC_001_DEM" in html_doc
    assert eos_site.check_public_secret_hygiene(html_doc, repo_root=REPO_ROOT) == []


def test_nested_eos_local_epics_dir_filtered_from_replay_board_and_commits(tmp_path: Path) -> None:
    import eos_control

    repo = _init_sample_repo(tmp_path)
    nested_priv = repo / ".eos-local" / "private" / "EPIC_099_SEC"
    (nested_priv / "_eos" / "work").mkdir(parents=True)
    (nested_priv / "_eos" / "EPIC.md").write_text(
        "---\nid: EPIC_099_SEC\ntitle: \"NESTED_PRIVATE_EPIC_TITLE\"\nstatus: in_progress\n---\n",
        encoding="utf-8",
    )
    (nested_priv / "_eos" / "work" / "S1-01.md").write_text(
        "---\nid: S1-01\ntitle: \"NESTED_PRIVATE_CARD_TITLE\"\nstatus: done\n---\n",
        encoding="utf-8",
    )
    (repo / ".eos-local" / "eos_local_streams.yaml").write_text(
        "streams:\n"
        "  - id: founder_private\n"
        "    path: .eos-local/streams/EPIC_002_PRV\n"
        "    private: true\n"
        "  - id: local_priv_dir\n"
        "    kind: epics_dir\n"
        "    path: .eos-local/private\n"
        "    private: true\n",
        encoding="utf-8",
    )

    # Append board telemetry lines referencing EPIC_099_SEC and .eos-local/private/EPIC_099_SEC
    mpath = repo / ".eos-board" / "messages.jsonl"
    existing_lines = mpath.read_text(encoding="utf-8").splitlines()
    existing_lines.extend(
        [
            json.dumps(
                {
                    "id": "MSG-PRIV-1",
                    "ts": "2026-12-08T14:10:00Z",
                    "kind": "warning",
                    "epic": "EPIC_099_SEC",
                    "card": "S1-01",
                    "message": "owns_paths collision prevented on EPIC_099_SEC",
                }
            ),
            json.dumps(
                {
                    "id": "MSG-PRIV-2",
                    "ts": "2026-12-08T14:11:00Z",
                    "kind": "warning",
                    "epic": ".eos-local/private/EPIC_099_SEC",
                    "message": "retry loop detected in .eos-local/private/EPIC_099_SEC",
                }
            ),
        ]
    )
    mpath.write_text("\n".join(existing_lines) + "\n", encoding="utf-8")

    # Add git commits mentioning EPIC_099_SEC (alone and alongside EPIC_001_PUB)
    (repo / "README.md").write_text("# Updated\n", encoding="utf-8")
    _run_git(repo, "add", "README.md")
    _run_git(repo, "commit", "-m", "fix(EPIC_099_SEC): SECRET_NESTED_COMMIT")
    (repo / "README.md").write_text("# Updated 2\n", encoding="utf-8")
    _run_git(repo, "add", "README.md")
    _run_git(repo, "commit", "-m", "chore: sync EPIC_001_PUB and EPIC_099_SEC SECRET_MULTI_EPIC_COMMIT")

    for scoped_dirs in (None, [repo / "specs" / "EPIC_001_PUB"]):
        bundle = eos_replay.compile_replay_bundle(repo, epic_dirs=scoped_dirs)
        dumped = json.dumps(bundle)
        for needle in (
            "EPIC_099_SEC",
            "NESTED_PRIVATE_EPIC_TITLE",
            "NESTED_PRIVATE_CARD_TITLE",
            "SECRET_NESTED_COMMIT",
            "SECRET_MULTI_EPIC_COMMIT",
            ".eos-local/",
        ):
            assert needle not in dumped, f"Leaked {needle!r} in replay bundle (scoped={scoped_dirs is not None})"

    # build_replay_artifact with exclude_private=True refuses nested private epic with 403
    with pytest.raises(eos_control.ControlError) as exc_info:
        eos_control.build_replay_artifact(repo, epic_id="EPIC_099_SEC", exclude_private=True)
    assert exc_info.value.status == 403
    assert exc_info.value.code == "forbidden_path"


def test_render_replay_html_single_pass_placeholder_collision(tmp_path: Path) -> None:
    repo = _init_sample_repo(tmp_path)
    bundle = eos_replay.compile_replay_bundle(repo)
    bundle["project"]["title"] = "__EOS_REPLAY_BUNDLE_JSON__"
    html_out = eos_replay.render_replay_html(bundle, theme="dark")
    assert "<title>__EOS_REPLAY_BUNDLE_JSON__ — EOS Build Replay</title>" in html_out
    assert eos_site.check_public_secret_hygiene(html_out, repo_root=repo) == []

