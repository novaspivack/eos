"""Seeded deterministic chaos fuzz & formal assurance suite for EPIC_023_TOP (S2-02)."""

from __future__ import annotations

import itertools
import json
import random
import re
import stat
import subprocess
import sys
import threading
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

import check_eos_invariants  # noqa: E402
import eos_board  # noqa: E402
import eos_config  # noqa: E402
import eos_device  # noqa: E402
import eos_finops  # noqa: E402
import eos_finops_parsers  # noqa: E402
import eos_top  # noqa: E402
import export_eos_tables_to_lean  # noqa: E402
import install as install_mod  # noqa: E402


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_repo(tmp_path: Path, name: str = "chaos_top_repo") -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Chaos Tester")
    _git(repo, "config", "user.email", "chaos@example.com")
    install_mod.install(repo, with_starter=True)
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init eos repo")
    return repo, repo / "specs" / "EPIC_000_EOS"


def _write_card(
    ep_dir: Path,
    card_id: str,
    *,
    title: str | None = None,
    status: str = "todo",
    stage: str = "S1",
    agent: str | None = None,
    visibility: str | None = None,
    writer_tool: str | None = None,
    writer_model: str | None = None,
    evidence: list[str] | None = None,
    evidence_hashes: dict[str, str] | None = None,
    session_id: str | None = None,
    claim_epoch: int | None = None,
) -> Path:
    work_dir = ep_dir / "_eos" / "work"
    work_dir.mkdir(parents=True, exist_ok=True)
    meta: dict[str, Any] = {
        "id": card_id,
        "title": title if title is not None else f"Card {card_id}",
        "stage": stage,
        "status": status,
        "depends_on": [],
        "evidence": evidence or [],
    }
    if agent is not None:
        meta["agent"] = agent
    if visibility is not None:
        meta["visibility"] = visibility
    if writer_tool is not None:
        meta["writer_tool"] = writer_tool
    if writer_model is not None:
        meta["writer_model"] = writer_model
    if evidence_hashes is not None:
        meta["evidence_hashes"] = evidence_hashes
    if session_id is not None:
        meta["session_id"] = session_id
    if claim_epoch is not None:
        meta["claim_epoch"] = claim_epoch

    body = f"# {card_id}\n\n## History\n\n- 2026-12-08 10:00 ET — created.\n"
    p = work_dir / f"{card_id}.md"
    p.write_text(f"---\n{yaml.safe_dump(meta, sort_keys=False)}---\n\n{body}", encoding="utf-8")
    return p


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.setattr(eos_config, "_CONFIG", None)
    eos_board.clear_caches()
    return fake_home


# ---------------------------------------------------------------------------
# 1. Lean 4 768 + 64 State Parity & AST/Privacy Ratchets
# ---------------------------------------------------------------------------


def test_top_and_finops_lean_matrices_parity_zero_sorry() -> None:
    lean_dir = ROOT / "formal" / "lean" / "EOSFormal"
    for mod_name in ("TopControlGateMatrix", "FinopsAttributionGateMatrix"):
        p = lean_dir / f"{mod_name}.lean"
        assert p.is_file(), f"Missing {p}"
        txt = p.read_text(encoding="utf-8")
        assert not re.search(r"\bsorry\b", txt)
        assert not re.search(r"^axiom\b", txt, re.M)

    top_txt = (lean_dir / "TopControlGateMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "table_matches_model",
        "readonly_never_allows_mutation",
        "unconfirmed_never_allows_mutation",
        "non_leader_never_resumes_or_force_reclaims_in_multiuser",
        "observer_never_mutates_in_multiuser",
        "quit_and_leaderboard_always_allow_read",
        "dirty_diff_requires_selected_card_and_is_read",
        "gate_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", top_txt)

    top_arms = re.findall(
        r"^\s*\|\s*TopAction\.(\w+),\s*(true|false),\s*(true|false),\s*TopActorRole\.(\w+),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*TopActionDecision\.(\w+)\s*$",
        top_txt,
        flags=re.MULTILINE,
    )
    assert len(top_arms) == 1536
    top_map = {
        (act, ro == "true", mu == "true", role, p == "true", hs == "true", st == "true", cf == "true"): dec
        for act, ro, mu, role, p, hs, st, cf, dec in top_arms
    }
    for act in eos_top.TOP_ACTIONS:
        for ro, mu in itertools.product((False, True), repeat=2):
            for role in eos_top.TOP_ACTOR_ROLES:
                for p, hs, st, cf in itertools.product((False, True), repeat=4):
                    assert top_map[(act, ro, mu, role, p, hs, st, cf)] == eos_top.evaluate_top_action_gate(
                        act, ro, mu, role, p, hs, st, cf
                    )

    fin_txt = (lean_dir / "FinopsAttributionGateMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "private_card_on_public_share_always_redacts",
        "rework_attempt_never_counts_as_verified",
        "unverified_card_never_counts_as_verified",
        "missing_card_uid_never_counts_as_verified",
        "attribute_verified_iff",
        "gate_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", fin_txt)

    fin_arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*FinopsAttributionDecision\.(\w+)\s*$",
        fin_txt,
        flags=re.MULTILINE,
    )
    assert len(fin_arms) == 64
    fin_map = {
        (a == "true", b == "true", c == "true", d == "true", e == "true", f == "true"): dec
        for a, b, c, d, e, f, dec in fin_arms
    }
    for tup in itertools.product((False, True), repeat=6):
        assert fin_map[tup] == eos_finops.evaluate_finops_attribution_gate(*tup)

    assert export_eos_tables_to_lean.check_lean_files() == []


def test_top_finops_ast_and_privacy_ratchets_reject_violations(tmp_path: Path) -> None:
    assert "eos://finops" in check_eos_invariants._MCP_PRIVATE_SENSITIVE_RESOURCES
    assert "_read_resource_finops" in check_eos_invariants._MCP_RESOURCE_READER_FNS

    bad_repo = tmp_path / "bad_top_finops"
    (bad_repo / "framework").mkdir(parents=True, exist_ok=True)
    (bad_repo / "framework" / "eos_top.py").write_text(
        "import textual\n"
        "def render_status_line(s):\n"
        "    return str(s)\n",
        encoding="utf-8",
    )
    (bad_repo / "framework" / "eos_finops.py").write_text(
        "import httpx\n",
        encoding="utf-8",
    )
    (bad_repo / "framework" / "eos_site.py").write_text(
        "def export_public_progress():\n"
        "    return '/api/finops/leaderboard'\n",
        encoding="utf-8",
    )
    errs: list[str] = []
    check_eos_invariants.check_v150_worktree_rewind_top_finops_ratchets(
        errs,
        repo_root=bad_repo,
        tracked_files=[".eos-local/finops_rollup.json", ".eos-local/usage_ledger.json"],
    )
    joined = "\n".join(errs)
    assert "textual" in joined
    assert "httpx" in joined
    assert "sanitize_terminal_text" in joined
    assert "finops_rollup.json" in joined
    assert "/api/finops/" in joined


# ---------------------------------------------------------------------------
# 2. Truncated / Corrupted JSONL Transcripts & Symlink Escape Fuzzing
# ---------------------------------------------------------------------------


def test_seeded_fuzz_truncated_corrupted_jsonl_and_symlink_escapes(tmp_path: Path) -> None:
    rng = random.Random(20261210)
    repo, _ep_dir = _init_repo(tmp_path, "parser_chaos")

    claude_root = tmp_path / "claude_sessions"
    codex_root = tmp_path / "codex_sessions"
    claude_root.mkdir()
    codex_root.mkdir()

    outside_file = tmp_path / "outside_secret.jsonl"
    outside_file.write_text(
        json.dumps({"type": "assistant", "message": {"usage": {"input_tokens": 99999, "output_tokens": 1}}}) + "\n",
        encoding="utf-8",
    )
    outside_dir = tmp_path / "outside_dir"
    outside_dir.mkdir()
    (outside_dir / "nested.jsonl").write_text(outside_file.read_text(encoding="utf-8"), encoding="utf-8")

    # Symlink escape probes (both file and dir symlinks)
    (claude_root / "escape.jsonl").symlink_to(outside_file)
    (codex_root / "escape_dir").symlink_to(outside_dir)

    # Fuzz corrupted, non-object, negative, boolean, and valid lines + partial trailing EOF write
    claude_log = claude_root / "session_fuzz.jsonl"
    corrupt_fragments: list[bytes] = [
        b"{not valid json\n",
        b"[1, 2, 3]\n",
        b'{"type":"assistant","message":{"usage":{"input_tokens":-5,"output_tokens":10}}}\n',
        b'{"type":"assistant","message":{"usage":{"input_tokens":true,"output_tokens":10}}}\n',
        b"\xff\xfe\xfd\n",
        b"\n",
    ]
    valid_claude = [
        json.dumps({
            "type": "assistant",
            "sessionId": "cl-sess-1",
            "timestamp": "2026-12-08T12:00:00Z",
            "message": {"model": "claude-sonnet-4-5", "usage": {"input_tokens": 100 + i, "output_tokens": 50}},
        }).encode("utf-8")
        + b"\n"
        for i in range(6)
    ]
    chunks = corrupt_fragments + valid_claude
    rng.shuffle(chunks)
    partial_eof = b'{"type":"assistant","message":{"usage":{"input_tokens":999'
    claude_log.write_bytes(b"".join(chunks) + partial_eof)

    codex_log = codex_root / "rollout-fuzz.jsonl"
    codex_lines = [
        b'{"type":"session_meta","payload":{"id":"cx-sess-1","model":"gpt-5-codex"}}\n',
        b'{"type":"event_msg","payload":{"type":"token_count","info":{"last_token_usage":{"input_tokens":"bad"}}}}\n',
        b'{"type":"event_msg","payload":{"type":"token_count","info":{"last_token_usage":{"input_tokens":200,"output_tokens":40,"cached_input_tokens":10}}}}\n',
        b'{"type":"response.completed","response":{"model":"gpt-5-codex","usage":{"input_tokens":50}}}\n',
    ]
    codex_log.write_bytes(b"".join(codex_lines))

    # First parse of claude_log must NOT fabricate partial EOF line and must keep offset before partial_eof
    parsed_cl = eos_finops_parsers.parse_claude_jsonl(claude_log, allowed_root=claude_root)
    assert len(parsed_cl["events"]) == 6
    assert parsed_cl["new_offset"] == len(b"".join(chunks))

    # Completing the trailing partial line allows incremental parse of only the 7th event
    with claude_log.open("ab") as fh:
        fh.write(b',"output_tokens":10},"model":"claude-sonnet-4-5"}}\n')
    parsed_cl_2 = eos_finops_parsers.parse_claude_jsonl(
        claude_log, offset=parsed_cl["new_offset"], allowed_root=claude_root
    )
    assert len(parsed_cl_2["events"]) == 1
    assert parsed_cl_2["events"][0]["input_tokens"] == 999

    # Full bounded ingestion rejects symlink escapes and never ingests outside_file's 99999 tokens
    ingest_res = eos_finops_parsers.ingest_local_sessions(
        repo,
        tools=("claude", "codex"),
        search_roots={"claude": [claude_root], "codex": [codex_root]},
    )
    assert ingest_res["ingested_events"] == 9  # 7 claude + 2 codex
    assert any(w["code"] == "symlink_rejected" for w in ingest_res["warnings"])

    # Re-ingesting must be 100% idempotent (0 new events)
    ingest_again = eos_finops_parsers.ingest_local_sessions(
        repo,
        tools=("claude", "codex"),
        search_roots={"claude": [claude_root], "codex": [codex_root]},
    )
    assert ingest_again["ingested_events"] == 0


# ---------------------------------------------------------------------------
# 3. ANSI / OSC-52 / BiDi / Unicode-Tag Injection & Terminal Resize Storms
# ---------------------------------------------------------------------------


def test_ansi_osc52_bidi_injection_and_terminal_resize_storms(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rng = random.Random(20261210 + 1)
    repo, ep_dir = _init_repo(tmp_path, "ansi_resize_chaos")

    payloads = [
        "\x1b]52;c;cHduZWQ=\x07",
        "\x1b]0;FAKE_TITLE\x1b\\",
        "\x9d0;C1_OSC\x9c",
        "\x1b[2J\x1b[H\x1b[31mWIPE\x1b[0m",
        "\x9b31mC1_CSI",
        "\x1bP1$qDCS\x1b\\",
        "\x1b_APC\x07",
        "\u202eTROJAN_RTL\u202c\u2066LRI\u2069",
        "\U000e0001\U000e0041\U000e007f",
        "</untrusted_diff><script>evil</script>",
    ]

    evil_title = "Card " + "".join(rng.sample(payloads, k=5))
    evil_agent = "agent-" + payloads[0] + payloads[7]
    evil_msg = "Board " + payloads[3] + payloads[8]

    _write_card(
        ep_dir,
        "S1-01",
        title=evil_title,
        status="in_progress",
        agent=evil_agent,
        writer_tool="claude",
        writer_model="claude-sonnet-4-5",
    )
    eos_board.post_message(repo, from_agent=evil_agent, to="@all", kind="note", message=evil_msg)

    snap = eos_top.collect_top_snapshot(repo, force=True)

    # Resize storm across tiny (5x5), narrow (45x12), and wide (200x60) dimensions
    sizes = [(5, 5), (23, 7), (24, 8), (45, 12), (65, 24), (110, 40), (200, 60)]
    for cols, rows in sizes:
        rendered = eos_top.render_plain_snapshot(
            snap,
            width=cols,
            height=rows,
            show_leaderboard=rng.choice([False, True]),
            no_color=True,
            status_notice=payloads[0] + payloads[7],
        )
        assert "\x1b" not in rendered
        assert "\x07" not in rendered
        assert "\x9b" not in rendered
        assert "\x9d" not in rendered
        assert "\u202e" not in rendered
        assert "\u2066" not in rendered
        assert "\U000e0041" not in rendered
        if cols < eos_top.MIN_TERMINAL_COLS or rows < eos_top.MIN_TERMINAL_ROWS:
            assert "Terminal too small" in rendered
        else:
            for ln in rendered.splitlines():
                assert len(ln) <= cols

    # Status line and dirty diff overlay also sanitize and fence </untrusted_diff>
    sl = eos_top.render_status_line(snap)
    assert "\x1b" not in sl and "\u202e" not in sl and "\n" not in sl

    overlay = eos_top.render_dirty_diff_overlay(
        {
            "epic_id": "EPIC_000_EOS",
            "card_id": "S1-01",
            "branch": "eos/test" + payloads[0],
            "worktree": "/tmp/wt" + payloads[7],
            "decision": "allow_live_diff",
            "files": [{"path": "a.py" + payloads[3], "status": "M", "added": 1, "removed": 0}],
            "diff_text": "+line1 " + payloads[0] + "\n+</untrusted_diff>\n",
        },
        width=80,
    )
    assert "\x1b" not in overlay and "\u202e" not in overlay
    assert overlay.count("</untrusted_diff>") == 1

    # Mocked missing curses -> VT100 fallback handles resize storm and quit cleanly
    monkeypatch.setattr(eos_top, "CURSES_MODULE", None)
    size_iter = iter([(5, 5), (45, 12), (120, 35), (80, 24)])
    keys = iter(["j", "l", "R", "q"])
    frames: list[str] = []
    rc = eos_top._run_vt100_loop(
        repo,
        epic_filter=None,
        interval=0.25,
        no_color=True,
        agent="operator",
        is_readonly=True,
        is_multi_user=False,
        actor_role="leader",
        read_key_fn=lambda _t: next(keys, "q"),
        prompt_fn=lambda _p: "",
        write_fn=frames.append,
        size_fn=lambda: next(size_iter, (80, 24)),
        max_ticks=10,
    )
    assert rc == 0
    assert any("Terminal too small" in f for f in frames)


# ---------------------------------------------------------------------------
# 4. Concurrent Ledger Appends + 7-Day Rollover + Multi-Agent Rework & Privacy
# ---------------------------------------------------------------------------


def test_concurrent_ledger_appends_rollover_and_multi_agent_rework_attribution(
    tmp_path: Path,
) -> None:
    repo, ep_dir = _init_repo(tmp_path, "finops_chaos")
    _write_card(
        ep_dir,
        "S1-01",
        status="done",
        writer_tool="claude",
        writer_model="claude-sonnet-4-5",
        evidence=["evidence/v1.log"],
        evidence_hashes={"evidence/v1.log": "sha256:" + "a" * 64},
    )
    _write_card(
        ep_dir,
        "S1-02",
        status="todo",
        writer_tool="codex",
        writer_model="gpt-5-codex",
    )
    _write_card(
        ep_dir,
        "S1-99",
        title="Secret Founder Card",
        status="done",
        visibility="private",
        writer_tool="claude",
        writer_model="claude-opus-4-5",
        evidence=["evidence/priv.log"],
        evidence_hashes={"evidence/priv.log": "sha256:" + "b" * 64},
    )

    now_ep = 1_800_000_000.0
    old_ep = now_ep - (9 * 86400.0)

    # Seed >7-day events that will roll over into finops_rollup.json
    eos_device.record_usage_event(
        repo,
        kind="usage",
        card_uid="EPIC_000_EOS/S1-01",
        tokens=1500,
        cost_usd=0.15,
        tool="codex",
        model="gpt-5-codex",
        claim_epoch=1,
        attempt_outcome="rework_rewind",
        source_fingerprint="fp-old-rework-1",
        now_epoch=old_ep,
    )
    eos_device.record_usage_event(
        repo,
        kind="usage",
        card_uid="EPIC_000_EOS/S1-01",
        tokens=3000,
        cost_usd=0.30,
        tool="claude",
        model="claude-sonnet-4-5",
        claim_epoch=2,
        attempt_outcome="verified_done",
        source_fingerprint="fp-old-done-1",
        now_epoch=old_ep + 10.0,
    )

    # Concurrent multi-thread ledger appends under _usage_ledger_lock (triggers 7-day rollover)
    errors: list[Exception] = []

    def _worker(idx: int) -> None:
        try:
            eos_device.record_usage_event(
                repo,
                kind="usage",
                card_uid="EPIC_000_EOS/S1-02" if idx % 2 == 0 else "EPIC_000_EOS/S1-99",
                tokens=100 + idx,
                cost_usd=0.01 * (idx + 1),
                tool="codex" if idx % 2 == 0 else "claude",
                model="gpt-5-codex" if idx % 2 == 0 else "claude-opus-4-5",
                claim_epoch=1,
                attempt_outcome="rework_reclaim" if idx % 2 == 0 else "verified_done",
                source_fingerprint=f"fp-thread-{idx}",
                now_epoch=now_ep + idx,
            )
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=_worker, args=(i,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=15)
    assert errors == []

    # Verify rollup + live ledger hold all 10 unique events with 0o600 permissions
    rollup = eos_finops.load_finops_rollup(repo)
    assert rollup["archived_events_count"] == 2
    assert stat.S_IMODE(eos_finops.finops_rollup_path(repo).stat().st_mode) == 0o600
    assert len(eos_device.load_usage_ledger(repo)["events"]) == 8

    # Public leaderboard excludes private card S1-99 and attributes rework vs verified cleanly
    pub_lb = eos_finops.compute_finops_leaderboard(repo, include_private=False)
    assert pub_lb["summary"]["total_verified_cards"] == 1
    assert pub_lb["summary"]["verified_cost_usd"] == pytest.approx(0.30)
    assert pub_lb["summary"]["rework_cost_usd"] == pytest.approx(0.15 + 0.01 + 0.03 + 0.05 + 0.07)
    assert pub_lb["summary"]["redacted_private_cards"] == 1

    share_md = eos_finops.format_share_card(pub_lb, repo_root=repo, anonymize=True)
    assert "Secret Founder Card" not in share_md
    assert "S1-99" not in share_md
    assert "claude-opus-4-5" not in share_md
    assert str(repo) not in share_md
