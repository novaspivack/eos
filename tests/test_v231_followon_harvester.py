"""Unit and integration tests for SwarmCNS v2.3.1 Follow-On Harvester, Stop Hook, and PreInvocation Radar (S47-02)."""

from __future__ import annotations

import ast
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import time

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
FRAMEWORK_DIR = REPO_ROOT / "framework"
HOOKS_DIR = REPO_ROOT / "plugins" / "antigravity-swarmcns" / "hooks"
HOOKS_JSON = REPO_ROOT / "plugins" / "antigravity-swarmcns" / "hooks.json"
HARVEST_HOOK = HOOKS_DIR / "cns_followon_harvest.py"
POLL_HOOK = HOOKS_DIR / "cns_board_poll.py"

for _p in (REPO_ROOT, FRAMEWORK_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import cns_board  # noqa: E402
import cns_followon  # noqa: E402
import cns_mcp  # noqa: E402
import epic as epic_mod  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _init_git_repo(tmp_path: Path, *, name: str = "repo", strict_stop_hook: bool = False) -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "-C", str(repo), "init", "-b", "main"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test User"], check=True, capture_output=True)
    (repo / ".gitignore").write_text(
        ".cns-board/\n.cns-local/\n.eos-board/\n.eos-local/\ninternal/private/\n",
        encoding="utf-8",
    )
    (repo / "cns").mkdir(exist_ok=True)
    strict_line = "strict_stop_hook: true\n" if strict_stop_hook else ""
    (repo / "cns" / "cns_repo_config.yaml").write_text(
        "schema_version: 1\n"
        f"{strict_line}"
        "streams:\n"
        "  - id: core\n"
        "    path: specs/EPIC_001_COR\n"
        "    private: false\n",
        encoding="utf-8",
    )
    ep_dir = repo / "specs" / "EPIC_001_COR"
    epic_mod.init_epic(ep_dir, "EPIC_001_COR", "Core Test Epic", light=False)
    ep = epic_mod.load_epic(ep_dir, repo_root=repo)
    epic_mod.new_card(
        ep,
        "S1-01",
        "Initial card",
        "S1",
        None,
        None,
        None,
        None,
        [],
        [],
        [],
        [],
        "Baseline card.",
        acceptance=["- [x] Ready"],
    )
    (repo / ".cns-board").mkdir(parents=True, exist_ok=True)
    (repo / ".cns-board" / "messages.jsonl").write_text("", encoding="utf-8")
    subprocess.run(
        ["git", "-C", str(repo), "add", ".gitignore", "cns/cns_repo_config.yaml", "specs/EPIC_001_COR"],
        check=True,
        capture_output=True,
    )
    subprocess.run(["git", "-C", str(repo), "commit", "-m", "init"], check=True, capture_output=True)
    return repo


def _run_hook(
    script: Path,
    payload: dict | str,
    *,
    cwd: Path | None = None,
    env_extra: dict[str, str] | None = None,
) -> tuple[int, dict, float]:
    raw_in = payload if isinstance(payload, str) else json.dumps(payload)
    env = dict(os.environ)
    if env_extra:
        env.update(env_extra)
    t0 = time.monotonic()
    proc = subprocess.run(
        [sys.executable, str(script)],
        input=raw_in,
        capture_output=True,
        text=True,
        cwd=str(cwd) if cwd is not None else None,
        env=env,
        check=False,
    )
    elapsed_ms = (time.monotonic() - t0) * 1000.0
    parsed = json.loads(proc.stdout) if proc.stdout.strip() else {}
    return proc.returncode, parsed, elapsed_ms


# ---------------------------------------------------------------------------
# 1. Markdown & Fenced-Block Extraction + SHA-256 Harvest Dedup
# ---------------------------------------------------------------------------


def test_extract_followons_from_text_parses_markdown_and_fenced_and_skips_noise() -> None:
    sample = """
Here is the summary.

## Follow-on tasks (explicit + implied)

- **Explicit:** Wire `--followon` flag into release CLI
* **Optional (if needed):** Run full regression suite on staging
1. **Bug:** Fix race condition when ledger rotates
2. **Decision:** Choose default retention window (30d vs 90d)
- Review S47-01 acceptance criteria in dashboard
- **Implied:** None — checked and found no follow-ons.
- N/A
- No follow-ons
- FO-20261215-001: Already tracked item
- Update docs (filed as S47-03)
- Triage inbox spike carded as INB-012
- Fix regression (filed as BUG-004)
- Roadmapping item (carded as RDM-007)
- Run migration script after deploy:
  ```bash
  cns migrate --apply
  - this is inside bash and must NOT be extracted
  # neither should this heading
  ```

### Follow-on tasks
- **Explicit:** Verify Windows fallback lock path

## Other Section
- Not a follow-on bullet

```cns-followons
[
  {"kind": "bug", "severity": "P0", "title": "Fix token leak in logs", "owns_paths": ["framework/cns_followon.py"]},
  {"kind": "explicit", "severity": "P1", "title": "Wire `--followon` flag into release CLI"}
]
```
"""
    extracted = cns_followon.extract_followons_from_text(sample)
    titles = [it["title"] for it in extracted]

    # Fenced block P0 bug extracted
    assert "Fix token leak in logs" in titles
    # Deduped shared title keeps fenced high-fidelity entry
    assert titles.count("Wire `--followon` flag into release CLI") == 1
    assert "Run full regression suite on staging" in titles
    assert "Fix race condition when ledger rotates" in titles
    assert "Choose default retention window (30d vs 90d)" in titles
    assert "Review S47-01 acceptance criteria in dashboard" in titles
    assert "Run migration script after deploy" in titles
    assert "Verify Windows fallback lock path" in titles

    # Skipped items
    assert not any("none" in t.lower() for t in titles)
    assert not any("n/a" in t.lower() for t in titles)
    assert not any("no follow-ons" in t.lower() for t in titles)
    assert not any("FO-20261215-001" in t for t in titles)
    assert not any("S47-03" in t for t in titles)
    assert not any("INB-012" in t for t in titles)
    assert not any("BUG-004" in t for t in titles)
    assert not any("RDM-007" in t for t in titles)
    assert not any("inside bash" in t for t in titles)
    assert not any("Not a follow-on bullet" in t for t in titles)

    by_title = {it["title"]: it for it in extracted}
    assert by_title["Fix token leak in logs"]["kind"] == "bug"
    assert by_title["Fix token leak in logs"]["severity"] == "P0"
    assert by_title["Run full regression suite on staging"]["kind"] == "implied"
    assert by_title["Fix race condition when ledger rotates"]["kind"] == "bug"
    assert by_title["Choose default retention window (30d vs 90d)"]["kind"] == "decision"
    assert by_title["Review S47-01 acceptance criteria in dashboard"]["kind"] == "implied"


def test_harvest_followons_from_text_idempotent_sha256_and_0600(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    text = """
## Follow-on tasks (explicit + implied)
- **Explicit:** Add retry metrics to webhook worker
- **Bug:** Handle empty JSONL line in /Users/alice/secret/log.txt
"""
    res1 = cns_followon.harvest_followons_from_text(
        repo,
        text,
        source_session="conv-s47",
        source_agent="worker-harvester",
        source_epic="EPIC_001_COR",
        source_card="S1-01",
        now_ts=1765800000.0,
    )
    assert res1["ok"] is True
    assert res1["added"] == 2
    assert res1["skipped_duplicate"] == 0
    assert len(res1["items"]) == 2

    ledger_path = repo / ".cns-board" / "followons.json"
    assert ledger_path.is_file()
    if os.name != "nt":
        assert stat.S_IMODE(ledger_path.stat().st_mode) == 0o600

    first_item = res1["items"][0]
    expected_hk = hashlib.sha256(
        b"conv-s47|add retry metrics to webhook worker"
    ).hexdigest()[:24]
    assert first_item["harvest_key"] == expected_hk
    assert "/Users/alice" not in res1["items"][1]["title"]

    # Repeat scan -> 100% idempotent (0 added, 2 skipped_duplicate)
    res2 = cns_followon.harvest_followons_from_text(
        repo,
        text,
        source_session="conv-s47",
        source_agent="worker-harvester",
        source_epic="EPIC_001_COR",
        source_card="S1-01",
    )
    assert res2["ok"] is True
    assert res2["added"] == 0
    assert res2["skipped_duplicate"] == 2
    assert res2["items"] == []

    # Even after resolving an item, re-scanning the same session text does NOT re-add it
    cns_followon.resolve_followon(
        repo,
        first_item["id"],
        action="done",
        resolution="Done",
        post_to_board=False,
    )
    res3 = cns_followon.harvest_followons_from_text(
        repo,
        text,
        source_session="conv-s47",
        source_agent="worker-harvester",
    )
    assert res3["added"] == 0
    assert res3["skipped_duplicate"] == 2


# ---------------------------------------------------------------------------
# 2. Pure-Stdlib Stop Hook (cns_followon_harvest.py) + hooks.json Wiring
# ---------------------------------------------------------------------------


def test_stop_hook_static_hygiene_and_hooks_json_wiring() -> None:
    assert HARVEST_HOOK.is_file()
    assert HARVEST_HOOK.stat().st_mode & 0o111, "cns_followon_harvest.py must be executable"
    tree = ast.parse(HARVEST_HOOK.read_text(encoding="utf-8"), filename=str(HARVEST_HOOK))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    banned = {"yaml", "urllib", "http", "socket", "ssl", "requests", "httpx", "aiohttp", "subprocess"}
    assert not (imported & banned), f"Banned imports in cns_followon_harvest.py: {imported & banned}"

    hooks_cfg = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))
    # Existing hooks preserved
    assert "eos-live-board-directives" in hooks_cfg
    assert "cns-card-creation-guard" in hooks_cfg
    assert "cns-ambient-edit-guard" in hooks_cfg
    # New Stop hook wired cleanly
    assert "cns-followon-harvest" in hooks_cfg
    stop_hooks = hooks_cfg["cns-followon-harvest"]["Stop"]
    assert isinstance(stop_hooks, list) and len(stop_hooks) == 1
    assert stop_hooks[0] == {
        "type": "command",
        "command": "python3 ./hooks/cns_followon_harvest.py",
        "timeout": 3,
    }


def test_stop_hook_auto_harvest_strict_mode_and_fail_open(tmp_path: Path) -> None:
    # 1. Fail-open on empty / malformed / non-CNS workspace
    rc_bad, out_bad, _ = _run_hook(HARVEST_HOOK, "{invalid")
    assert rc_bad == 0 and out_bad == {}

    plain_dir = tmp_path / "plain_ws"
    plain_dir.mkdir()
    rc_plain, out_plain, _ = _run_hook(
        HARVEST_HOOK,
        {"cwd": str(plain_dir), "last_assistant_message": "## Follow-on tasks\n- Something"},
    )
    assert rc_plain == 0 and out_plain == {}

    # 2. Default auto_harvest mode: ingests into 0o600 followons.json & returns {}
    repo = _init_git_repo(tmp_path, name="hook_auto_repo")
    msg = (
        "All done.\n\n"
        "## Follow-on tasks (explicit + implied)\n"
        "- **Explicit:** Add telemetry counter for cache hits\n"
        "- **Implied:** None — checked and found no follow-ons\n"
    )
    rc1, out1, _ = _run_hook(
        HARVEST_HOOK,
        {"cwd": str(repo), "conversationId": "conv-auto-1", "last_assistant_message": msg},
    )
    assert rc1 == 0 and out1 == {}

    ledger_path = repo / ".cns-board" / "followons.json"
    assert ledger_path.is_file()
    if os.name != "nt":
        assert stat.S_IMODE(ledger_path.stat().st_mode) == 0o600

    items = cns_followon.list_followons(repo)
    assert len(items) == 1
    assert items[0]["title"] == "Add telemetry counter for cache hits"
    assert items[0]["kind"] == "explicit"

    # Repeat invocation is idempotent
    rc2, out2, _ = _run_hook(
        HARVEST_HOOK,
        {"cwd": str(repo), "conversationId": "conv-auto-1", "last_assistant_message": msg},
    )
    assert rc2 == 0 and out2 == {}
    assert len(cns_followon.list_followons(repo)) == 1

    # 3. JSONL transcript fallback ignores SYSTEM/USER lines and harvests last assistant message
    tx_file = tmp_path / "stop_transcript.jsonl"
    tx_lines = [
        {"source": "SYSTEM", "type": "SYSTEM_MESSAGE", "content": "## Follow-on tasks\n- System prompt noise"},
        {"source": "USER", "type": "USER_INPUT", "content": "## Follow-on tasks\n- User prompt noise"},
        {
            "source": "MODEL",
            "type": "PLANNER_RESPONSE",
            "content": "Done.\n\n## Follow-on tasks\n- **Bug:** Fix empty header parse\n",
        },
    ]
    tx_file.write_text("\n".join(json.dumps(x) for x in tx_lines) + "\n", encoding="utf-8")
    rc_tx, out_tx, _ = _run_hook(
        HARVEST_HOOK,
        {"cwd": str(repo), "conversation_id": "conv-auto-2", "transcript_path": str(tx_file)},
    )
    assert rc_tx == 0 and out_tx == {}
    titles_after_tx = [it["title"] for it in cns_followon.list_followons(repo)]
    assert "Fix empty header parse" in titles_after_tx
    assert "System prompt noise" not in titles_after_tx
    assert "User prompt noise" not in titles_after_tx

    # 4. Strict mode (CNS_FOLLOWON_STRICT=1): single-shot block when stop_hook_active=False, never loops when True
    strict_repo = _init_git_repo(tmp_path, name="hook_strict_repo")
    strict_payload = {
        "cwd": str(strict_repo),
        "conversation_id": "conv-strict-1",
        "stop_hook_active": False,
        "last_assistant_message": "## Follow-on tasks\n- Update CHANGELOG before release\n",
    }
    rc_s1, out_s1, _ = _run_hook(
        HARVEST_HOOK,
        strict_payload,
        env_extra={"CNS_FOLLOWON_STRICT": "1"},
    )
    assert rc_s1 == 0
    assert out_s1["decision"] == "block"
    assert "Update CHANGELOG before release" in out_s1["reason"]

    # When stop_hook_active=True -> allows cleanly (no infinite loop!)
    rc_s2, out_s2, _ = _run_hook(
        HARVEST_HOOK,
        {**strict_payload, "stop_hook_active": True},
        env_extra={"CNS_FOLLOWON_STRICT": "1"},
    )
    assert rc_s2 == 0 and out_s2 == {}

    # Strict mode via repo config (strict_stop_hook: true) also blocks once unlogged items exist
    cfg_strict_repo = _init_git_repo(tmp_path, name="cfg_strict_repo", strict_stop_hook=True)
    rc_cs, out_cs, _ = _run_hook(
        HARVEST_HOOK,
        {
            "cwd": str(cfg_strict_repo),
            "conversation_id": "conv-cfg-strict",
            "last_assistant_message": "## Follow-on tasks\n- Unlogged config-strict item\n",
        },
    )
    assert rc_cs == 0 and out_cs["decision"] == "block"


# ---------------------------------------------------------------------------
# 3. PreInvocation Hook (cns_board_poll.py): Peer Tags, Incremental Sweeper & Radar
# ---------------------------------------------------------------------------


def test_board_poll_peer_activity_tags_sweeper_and_followon_radar(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, name="poll_repo")
    plugin_data = tmp_path / "plugin_data"
    env_pd = {"PLUGIN_DATA": str(plugin_data)}

    # Seed ambient sessions + leases + presence.json for 3 peers: running, editing, idle
    now = time.time()
    now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now))
    ambient_doc = {
        "schema_version": 1,
        "updated_at": now_iso,
        "next_conflict_seq": 1,
        "sessions": {
            "sid-run": {
                "session_id": "sid-run",
                "agent": "worker-run",
                "tool": "antigravity",
                "paths": ["framework/a.py"],
                "created_ts": now - 30,
                "last_seen_ts": now,
                "ttl_seconds": 900,
                "expires_at_ts": now + 900,
            },
            "sid-edit": {
                "session_id": "sid-edit",
                "agent": "worker-edit",
                "tool": "claude",
                "paths": ["src/app.py"],
                "created_ts": now - 20,
                "last_seen_ts": now,
                "ttl_seconds": 900,
                "expires_at_ts": now + 900,
            },
            "sid-idle": {
                "session_id": "sid-idle",
                "agent": "chat-idle",
                "tool": "cursor",
                "paths": [],
                "created_ts": now - 10,
                "last_seen_ts": now,
                "ttl_seconds": 900,
                "expires_at_ts": now + 900,
            },
        },
        "leases": {
            "sid-edit": {
                "session_id": "sid-edit",
                "paths": ["src/app.py"],
                "ttl_seconds": 600,
                "expires_at_ts": now + 600,
            }
        },
        "conflicts": {},
    }
    (repo / ".cns-board" / "ambient.json").write_text(json.dumps(ambient_doc), encoding="utf-8")

    cns_board.record_presence(
        repo,
        agent="worker-run",
        session_id="sid-run",
        role="worker",
        epic="EPIC_001_COR",
        card="S1-01",
        status="active",
    )

    # Create a transcript with 0 follow-ons first -> [CNS FOLLOW-ONS] MUST be omitted!
    tx_path = tmp_path / "live_transcript.jsonl"
    tx_path.write_text(
        json.dumps({"source": "USER", "type": "USER_INPUT", "content": "## Follow-on tasks\n- Ignored"}) + "\n",
        encoding="utf-8",
    )

    rc1, out1, _ = _run_hook(
        POLL_HOOK,
        {
            "cwd": str(repo),
            "conversationId": "sid-observer",
            "agent": "observer",
            "transcriptPath": str(tx_path),
        },
        env_extra=env_pd,
    )
    assert rc1 == 0
    msg1 = out1["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert "Peers(3):" in msg1
    assert "worker-run(antigravity):[running:S1-01]" in msg1
    assert "worker-edit(claude):[editing:src/app.py]" in msg1
    assert "chat-idle(cursor):[idle]" in msg1
    assert "(1 running, 1 editing)" in msg1
    assert "[CNS FOLLOW-ONS]" not in msg1

    # Append a new assistant message to transcript with 2 follow-ons (1 P0 fenced, 1 implied markdown)
    new_turns = [
        {
            "source": "MODEL",
            "type": "PLANNER_RESPONSE",
            "content": (
                "Finished step.\n\n"
                "## Follow-on tasks (explicit + implied)\n"
                "- **Implied:** Check edge case in parser\n\n"
                "```cns-followons\n"
                '[{"kind": "bug", "severity": "P0", "title": "Fix P0 crash in lock"}]\n'
                "```\n"
            ),
        }
    ]
    with tx_path.open("a", encoding="utf-8") as fh:
        for row in new_turns:
            fh.write(json.dumps(row) + "\n")

    rc2, out2, elapsed_ms = _run_hook(
        POLL_HOOK,
        {
            "cwd": str(repo),
            "conversationId": "sid-observer",
            "agent": "observer",
            "transcriptPath": str(tx_path),
        },
        env_extra=env_pd,
    )
    assert rc2 == 0
    # Verify incremental cursor was saved and sweep stayed fast
    cursor_file = plugin_data / "harvest_cursor_sid-observer.json"
    assert cursor_file.is_file()
    cursor_data = json.loads(cursor_file.read_text(encoding="utf-8"))
    assert cursor_data["offset"] == tx_path.stat().st_size

    msg2 = out2["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert "[CNS FOLLOW-ONS] open=2 (high=1)" in msg2

    # Verify followons.json has both harvested items and subsequent poll is idempotent
    fo_items = cns_followon.list_followons(repo)
    assert len(fo_items) == 2
    assert elapsed_ms < 2000  # generous subprocess budget; in-process sweep itself is <50ms

    rc3, out3, _ = _run_hook(
        POLL_HOOK,
        {
            "cwd": str(repo),
            "conversationId": "sid-observer",
            "agent": "observer",
            "transcriptPath": str(tx_path),
        },
        env_extra=env_pd,
    )
    assert rc3 == 0
    assert len(cns_followon.list_followons(repo)) == 2
    msg3 = out3["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert "[CNS FOLLOW-ONS] open=2 (high=1)" in msg3


def test_board_poll_inprocess_sweep_under_50ms_and_zero_noise_when_solo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location("cns_board_poll_testmod", POLL_HOOK)
    assert spec and spec.loader
    poll_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(poll_mod)

    repo = _init_git_repo(tmp_path, name="solo_poll_repo")
    plugin_data = tmp_path / "pd_fast"
    monkeypatch.setenv("PLUGIN_DATA", str(plugin_data))

    tx_path = tmp_path / "fast_tx.jsonl"
    tx_path.write_text(
        json.dumps(
            {
                "source": "MODEL",
                "type": "PLANNER_RESPONSE",
                "content": "## Follow-on tasks\n- **Explicit:** Fast sweep follow-on\n",
            }
        )
        + "\n",
        encoding="utf-8",
    )

    payload = json.dumps(
        {
            "cwd": str(repo),
            "conversationId": "conv-fast",
            "agent": "solo-agent",
            "transcriptPath": str(tx_path),
        }
    )
    t0 = time.perf_counter()
    res1 = poll_mod.run_hook(payload)
    dt1_ms = (time.perf_counter() - t0) * 1000.0
    assert dt1_ms < 50.0, f"Incremental sweep took {dt1_ms:.2f}ms (expected <50ms)"
    assert "[CNS FOLLOW-ONS] open=1 (high=0)" in res1["injectSteps"][0]["systemMessage"]["systemMessage"]

    # Resolve item -> radar disappears completely and solo chat returns {}
    fo = cns_followon.list_followons(repo)[0]
    cns_followon.resolve_followon(repo, fo["id"], action="done", resolution="Fixed", post_to_board=False)

    t1 = time.perf_counter()
    res2 = poll_mod.run_hook(payload)
    dt2_ms = (time.perf_counter() - t1) * 1000.0
    assert dt2_ms < 50.0
    assert res2 == {}


# ---------------------------------------------------------------------------
# 4. MCP cns_release with followons + CORE_PROFILE_TOOLS == 20
# ---------------------------------------------------------------------------


def test_mcp_cns_release_with_followons_and_core_count_unchanged(tmp_path: Path) -> None:
    assert len(cns_mcp.CORE_PROFILE_TOOLS) == 20
    assert len(cns_mcp.TOOL_REGISTRY) == 86

    repo = _init_git_repo(tmp_path, name="mcp_release_repo")
    srv = cns_mcp.EosMcpServer(repo, profile="core", agent="worker-mcp")

    # Claim S1-01 first
    claim_resp = srv.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "cns_claim", "arguments": {"card_id": "S1-01", "epic": "EPIC_001_COR"}},
        }
    )
    assert claim_resp is not None and not claim_resp["result"].get("isError")

    # Release S1-01 with mixed string and object followons
    rel_resp = srv.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "cns_release",
                "arguments": {
                    "card_id": "S1-01",
                    "epic": "EPIC_001_COR",
                    "status": "done",
                    "followons": [
                        "bug: Fix edge case discovered during release",
                        {
                            "kind": "explicit",
                            "severity": "P1",
                            "title": "Add follow-on CLI documentation",
                            "owns_paths": ["docs/CLI.md"],
                        },
                    ],
                },
            },
        }
    )
    assert rel_resp is not None
    assert not rel_resp["result"].get("isError"), rel_resp["result"]
    rel_payload = json.loads(rel_resp["result"]["content"][0]["text"])
    assert rel_payload["ok"] is True
    assert rel_payload["status"] == "done"
    assert rel_payload["harvested_followons"]["count"] == 2
    assert len(rel_payload["harvested_followons"]["ids"]) == 2

    stored = cns_followon.list_followons(repo)
    assert len(stored) == 2
    titles = {it["title"]: it for it in stored}
    assert titles["Fix edge case discovered during release"]["kind"] == "bug"
    assert titles["Add follow-on CLI documentation"]["severity"] == "P1"
    assert titles["Add follow-on CLI documentation"]["source_card"] == "S1-01"

    # Invalid followons array element type is rejected by schema validation
    bad_resp = srv.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "cns_release",
                "arguments": {
                    "card_id": "S1-01",
                    "epic": "EPIC_001_COR",
                    "followons": [12345],
                },
            },
        }
    )
    assert bad_resp is not None
    assert bad_resp["result"].get("isError") is True


def test_cli_release_followon_flag_ingests_items(tmp_path: Path) -> None:
    repo = tmp_path / "cli_rel_repo"
    repo.mkdir()
    (repo / ".git").mkdir()
    epic_dir = repo / "specs" / "EPIC_001_COR"
    epic_dir.mkdir(parents=True)

    env = dict(os.environ)
    env["PYTHONPATH"] = str(FRAMEWORK_DIR)

    def _run_epic(*argv: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(FRAMEWORK_DIR / "epic.py"), *argv],
            cwd=str(repo),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    assert _run_epic("init-epic", "--epic", str(epic_dir), "--id", "EPIC_001_COR", "--title", "Core").returncode == 0
    assert _run_epic(
        "new", "S1-01", "--epic", str(epic_dir), "--title", "Release CLI test", "--stage", "S1", "--severity", "P1"
    ).returncode == 0
    assert _run_epic(
        "claim", "S1-01", "--epic", str(epic_dir), "--agent", "worker-1", "--owns", "framework/a.py"
    ).returncode == 0

    rel = _run_epic(
        "release",
        "S1-01",
        "--epic",
        str(epic_dir),
        "--agent",
        "worker-1",
        "--status",
        "done",
        "--note",
        "Completed",
        "--followon",
        "bug: Check sibling surface after release",
        "--followon",
        "explicit: Update handbook examples",
        "--json",
    )
    assert rel.returncode == 0, rel.stderr
    payload = json.loads(rel.stdout)
    assert payload["ok"] is True
    assert payload["harvested_followons"]["count"] == 2
    assert len(payload["harvested_followons"]["ids"]) == 2

    stored = cns_followon.list_followons(repo)
    assert len(stored) == 2
    by_title = {it["title"]: it for it in stored}
    assert by_title["Check sibling surface after release"]["kind"] == "bug"
    assert by_title["Update handbook examples"]["kind"] == "explicit"
    assert by_title["Update handbook examples"]["source_card"] == "S1-01"
    assert by_title["Update handbook examples"]["source_epic"] == "EPIC_001_COR"


def test_board_poll_expired_lease_classified_as_idle_and_cold_start_tail_seeks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """P2-1 + P3 regression: expired lease does not stay [editing] and >64KB cold transcript tail-seeks."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("cns_board_poll_p2_reg", str(POLL_HOOK))
    assert spec is not None and spec.loader is not None
    poll_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(poll_mod)

    repo = tmp_path / "poll_reg_repo"
    repo.mkdir()
    (repo / ".git").mkdir()
    (repo / ".cns-board").mkdir()

    # P2-1: peerA acquires a 10s lease while session TTL is 900s; after lease expires, peerA is [idle].
    now = time.time()
    import cns_ambient

    cns_ambient.acquire_ambient_lease(
        repo,
        session_id="peer-expired-lease",
        agent="peerA",
        paths=["src/app.py"],
        tool="antigravity",
        ttl_seconds=10,
        now_ts=now - 30,
    )
    # Keep session alive, lease already expired (-20s)
    radar, _ = poll_mod._ambient_heartbeat_and_inspect(
        repo,
        session_id="peer-self",
        agent="self",
        tool="antigravity",
        seen_set=set(),
    )
    assert "peerA(antigravity):[idle]" in radar
    assert "(0 running, 0 editing)" in radar

    # P3: Cold-start sweep on >64KB transcript tail-seeks directly to the latest turn
    tx = tmp_path / "large_transcript.jsonl"
    padding_line = json.dumps({"role": "assistant", "text": "x" * 1024}) + "\n"
    final_turn = json.dumps(
        {
            "role": "assistant",
            "text": "## Follow-on tasks (explicit + implied)\n- Capture tail-seek follow-on item cleanly\n",
        }
    ) + "\n"
    tx.write_text(padding_line * 80 + final_turn, encoding="utf-8")
    assert tx.stat().st_size > 65536

    monkeypatch.setenv("PLUGIN_DATA", str(tmp_path / "plugin_data"))
    poll_mod._sweep_transcript_incremental(
        repo,
        {"transcript_path": str(tx)},
        session_id="cold-tail-sess",
        agent="antigravity-cold",
    )
    stored = cns_followon.list_followons(repo)
    titles = [it["title"] for it in stored]
    assert "Capture tail-seek follow-on item cleanly" in titles


def test_extract_followons_skips_informational_status_and_meta_choice_noise() -> None:
    """EPIC_042_SWX/BUG-03: skip status/meta-choice noise while preserving real actionable follow-ons."""
    sample = """
## Follow-on tasks (explicit + implied)
- No workspace git changes: working tree clean.
- No git changes in this session.
- **Status:** Working tree clean (no modified files).
- Workspace is clean.
- Nothing left to commit on main.
- Pending your choice above: push now or hold for release gate.
- Awaiting your choice on retention window.
- Waiting for your decision above before deploying.
- See the Decisions for you section above.
- **Explicit:** Add preflight CLI wiring to epic.py
- **Decision:** Choose default retention window (30d vs 90d)
- **Bug:** Fix git changes diff truncation on empty commits
- Verify working tree clean check in doctor command
- Pending review of PR #42 before merge
"""
    extracted = cns_followon.extract_followons_from_text(sample)
    titles = [it["title"] for it in extracted]
    assert titles == [
        "Add preflight CLI wiring to epic.py",
        "Choose default retention window (30d vs 90d)",
        "Fix git changes diff truncation on empty commits",
        "Verify working tree clean check in doctor command",
        "Pending review of PR #42 before merge",
    ]
    by_title = {it["title"]: it for it in extracted}
    assert by_title["Add preflight CLI wiring to epic.py"]["kind"] == "explicit"
    assert by_title["Choose default retention window (30d vs 90d)"]["kind"] == "decision"
    assert by_title["Fix git changes diff truncation on empty commits"]["kind"] == "bug"


