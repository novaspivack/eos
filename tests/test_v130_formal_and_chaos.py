"""Formal verification parity, AST/i18n CI ratchets, seeded chaos/property fuzzing,
and trackers packaging E2E tests for EOS v1.3.0 (EPIC_019_TRK S2-01).
"""

from __future__ import annotations

import json
import os
import random
import re
import shutil
import string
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

import check_eos_invariants  # noqa: E402
import eos_config  # noqa: E402
import epic as epic_mod  # noqa: E402
import export_eos_tables_to_lean  # noqa: E402
import install as install_mod  # noqa: E402
from modules.trackers import bridge as trackers_bridge  # noqa: E402


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _init_epic_repo(
    repo: Path,
    *,
    epic_id: str = "EPIC_001_TRK",
    modules: tuple[str, ...] = ("trackers",),
    private_epic: bool = False,
) -> tuple[Path, epic_mod.Epic]:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test Agent")
    _git(repo, "config", "user.email", "test@example.com")

    eos_dir = repo / "eos"
    eos_dir.mkdir(exist_ok=True)
    mods_yaml = ", ".join(modules)
    (eos_dir / "eos_repo_config.yaml").write_text(
        f"repo_id: {repo.name}\n"
        "approval_authority: Project Owner\n"
        f"modules: [{mods_yaml}]\n"
        "worktree:\n  enabled: false\n"
        "validate:\n  worktree_check: false\n",
        encoding="utf-8",
    )
    if private_epic:
        (repo / ".gitignore").write_text("internal/\n", encoding="utf-8")
        epic_dir = repo / "internal" / "private-stream" / epic_id
    else:
        epic_dir = repo / "specs" / epic_id

    epic_mod.init_epic(epic_dir, epic_id, f"Test {epic_id}", light=True)
    _git(repo, "add", ".gitignore" if private_epic else "specs", "eos")
    _git(repo, "commit", "-m", "init test repo")
    ep = epic_mod.load_epic(epic_dir)
    return repo, ep


def _luhn_card(rng: random.Random, prefix: str = "4532") -> str:
    digits = [int(ch) for ch in prefix]
    while len(digits) < 15:
        digits.append(rng.randint(0, 9))
    total = 0
    for idx, val in enumerate(reversed(digits)):
        # Next appended digit shifts parity by +1, so even idx here is doubled
        if idx % 2 == 0:
            d = val * 2
            total += d - 9 if d > 9 else d
        else:
            total += val
    check = (10 - (total % 10)) % 10
    digits.append(check)
    s = "".join(str(d) for d in digits)
    return f"{s[0:4]}-{s[4:8]}-{s[8:12]}-{s[12:16]}"


def _synth_clean_item(rng: random.Random, provider: str, idx: int) -> dict[str, Any]:
    token = "".join(rng.choices(string.ascii_lowercase + string.digits, k=6))
    status = rng.choice(["Open", "In Progress", "To Do", "Done"])
    prio = rng.choice(["High", "Medium", "Low", "Urgent"])
    is_bug = rng.choice([True, False])
    labels = ["bug", "p1"] if is_bug else ["enhancement", f"area-{token}"]

    if provider == "jira":
        return {
            "key": f"PROJ-{idx + 1}",
            "browse_url": f"https://example.atlassian.net/browse/PROJ-{idx + 1}",
            "fields": {
                "summary": f"Jira item {idx} {token}",
                "description": {
                    "type": "doc",
                    "version": 1,
                    "content": [
                        {
                            "type": "paragraph",
                            "content": [{"type": "text", "text": f"Clean Jira ADF scope {token}."}],
                        }
                    ],
                },
                "status": {"name": status},
                "priority": {"name": prio},
                "labels": labels,
            },
        }
    if provider == "linear":
        return {
            "identifier": f"ENG-{idx + 1}",
            "title": f"Linear item {idx} {token}",
            "description": f"Clean Linear description {token}.",
            "state": {"name": status},
            "priorityLabel": prio,
            "labels": {"nodes": [{"name": lbl} for lbl in labels]},
            "url": f"https://linear.app/acme/issue/ENG-{idx + 1}",
        }
    if provider == "trello":
        return {
            "id": f"tr_{idx + 1}_{token}",
            "name": f"Trello card {idx} {token}",
            "desc": f"Clean Trello card {token}.",
            "closed": status == "Done",
            "idList": "list-1",
            "labels": [{"name": lbl} for lbl in labels],
            "shortUrl": f"https://trello.com/c/{token}",
        }
    if provider == "notion":
        return {
            "id": f"ntn-page-{idx + 1}-{token}",
            "url": f"https://www.notion.so/acme/{token}-{idx + 1}",
            "properties": {
                "Name": {"type": "title", "title": [{"plain_text": f"Notion task {idx} {token}"}]},
                "Status": {"type": "status", "status": {"name": status}},
                "Priority": {"type": "select", "select": {"name": prio}},
                "Tags": {"type": "multi_select", "multi_select": [{"name": lbl} for lbl in labels]},
                "Summary": {"type": "rich_text", "rich_text": [{"plain_text": f"Clean Notion summary {token}"}]},
            },
        }
    if provider == "salesforce":
        return {
            "Id": f"006xx00000{idx:05d}AAA",
            "Subject": f"Deal follow-up {idx} {token}",
            "StageName": "Qualification" if status != "Done" else "Closed Won",
            "Priority": prio,
            "Description": f"Sanitized deal summary {token} (zero PII).",
            "Account": {"Name": f"Acme Corp {token}"},
            "attributes": {"url": f"/services/data/v60.0/sobjects/Opportunity/006xx00000{idx:05d}AAA"},
            "InstanceUrl": "https://acme.my.salesforce.com",
        }
    return {
        "id": f"GEN-{idx + 1}",
        "title": f"Generic item {idx} {token}",
        "description": f"Clean generic item {token}.",
        "status": status,
        "priority": prio,
        "tags": labels,
        "url": f"https://tracker.example.com/items/{idx + 1}",
    }


def _wrap_payload(provider: str, items: list[dict[str, Any]]) -> dict[str, Any]:
    if provider == "jira":
        return {"issues": items}
    if provider == "linear":
        return {"data": {"issues": {"nodes": items}}}
    if provider == "trello":
        return {"lists": [{"id": "list-1", "name": "Doing"}], "cards": items}
    if provider == "notion":
        return {"results": items}
    if provider == "salesforce":
        return {"records": items}
    return {"items": items}


# ---------------------------------------------------------------------------
# 1. Seeded Chaos Fuzzing — Trackers Bridge (6 Providers, PII, Caps, Fencing)
# ---------------------------------------------------------------------------


def test_formal_tracker_import_gate_exhaustive_64_states() -> None:
    for pv in (False, True):
        for over in (False, True):
            for pii in (False, True):
                for priv in (False, True):
                    for ap in (False, True):
                        for mu in (False, True):
                            verdict = trackers_bridge.evaluate_tracker_import_gate(
                                pv, over, pii, priv, ap, mu
                            )
                            assert verdict in trackers_bridge.TRACKER_GATE_VERDICTS
                            if not pv:
                                assert verdict == "deny_invalid_provider"
                            elif over:
                                assert verdict == "deny_over_limit"
                            elif pii and not (priv and ap):
                                assert verdict == "deny_pii_or_secret"
                            else:
                                assert verdict == "allow_quarantined"


def test_fuzz_malformed_tracker_payloads_fail_closed_across_all_providers() -> None:
    rng = random.Random(20261301)
    bad_roots: list[Any] = [None, 42, "not-json-object", True, [1, 2, 3], ["bad"], {"issues": ["bad"]}]
    for provider in trackers_bridge.SUPPORTED_PROVIDERS:
        for _ in range(30):
            bad_choice = rng.choice(["root", "missing_fields", "bad_item"])
            if bad_choice == "root":
                payload = rng.choice(bad_roots)
            elif bad_choice == "bad_item":
                payload = _wrap_payload(provider, [rng.choice(["str", 123, None])])  # type: ignore[list-item]
            else:
                payload = _wrap_payload(provider, [{"unexpected_only": rng.randint(1, 999)}])
            with pytest.raises(epic_mod.EosError):
                trackers_bridge.normalize_tracker_items(provider, payload)


def test_fuzz_clean_multi_provider_import_and_idempotent_dedup(tmp_path: Path) -> None:
    rng = random.Random(20261302)
    repo, ep = _init_epic_repo(tmp_path / "clean_sync_repo")

    for p_idx, provider in enumerate(trackers_bridge.SUPPORTED_PROVIDERS):
        count = rng.randint(2, 5)
        items = [_synth_clean_item(rng, provider, p_idx * 10 + i) for i in range(count)]
        payload = _wrap_payload(provider, items)

        plan = trackers_bridge.sync_plan(ep.root, provider, payload, limit=25)
        assert plan["summary"]["to_create"] == count
        assert plan["summary"]["blocked_pii"] == 0
        assert plan["gate_verdict"] == "allow_quarantined"

        imp1 = trackers_bridge.sync_import(ep.root, provider, payload, limit=25)
        assert imp1["created_count"] == count
        assert imp1["verdict"] == "allow_quarantined"

        # Re-importing shuffled subset must update idempotently with zero duplicate cards
        shuffled = list(items)
        rng.shuffle(shuffled)
        imp2 = trackers_bridge.sync_import(ep.root, provider, _wrap_payload(provider, shuffled[: max(1, count // 2)]), limit=25)
        assert imp2["created_count"] == 0
        assert imp2["updated_count"] == max(1, count // 2)

    cards, errs = epic_mod.load_cards(ep)
    assert errs == []
    for card in cards.values():
        assert card.opt("created_by") == trackers_bridge.EXTERNAL_SYNC_AUTHOR
        scope_txt = epic_mod.section_text(card.body, "Scope") or ""
        acc_txt = epic_mod.section_text(card.body, "Acceptance") or ""
        assert len(scope_txt) <= trackers_bridge.MAX_THIN_CARD_CHARS
        assert len(acc_txt) <= trackers_bridge.MAX_THIN_CARD_CHARS


def test_fuzz_pii_and_secret_injection_denied_public_and_gated_private(tmp_path: Path) -> None:
    rng = random.Random(20261303)
    pub_repo, pub_ep = _init_epic_repo(tmp_path / "pub_pii_repo", private_epic=False)
    priv_repo, priv_ep = _init_epic_repo(tmp_path / "priv_pii_repo", private_epic=True)

    tracker_providers = tuple(
        p for p in trackers_bridge.SUPPORTED_PROVIDERS if p not in ("sentry", "datadog", "ci-log")
    )
    for idx in range(60):
        provider = rng.choice(tracker_providers)
        item = _synth_clean_item(rng, provider, idx)
        alpha = string.ascii_lowercase + string.digits
        tok = "".join(rng.choices(alpha, k=24))
        pii_variant, is_secret = rng.choice([
            (f"user.{tok}@acme-corp.io", False),
            (f"123-45-{rng.randint(1000, 9999)}", True),
            (f"(415) 555-{rng.randint(1000, 9999)}", False),
            (f"+44 20 7946 {rng.randint(1000, 9999)}", False),
            (f"{rng.randint(100, 999)} Market Street", False),
            (_luhn_card(rng), True),
            (f"sk-proj-{tok}", True),
            (f"ghp_{tok}", True),
            (f"lin_api_{tok}", True),
            (f"ntn_{tok}", True),
            (f"xoxb-123456-{tok}", True),
            ("-----BEGIN PRIVATE KEY-----", True),
        ])
        if provider == "jira":
            item["fields"]["summary"] = f"Task {idx} {pii_variant}"
        elif provider == "trello":
            item["desc"] = f"Detail {pii_variant}"
        elif provider == "notion":
            item["properties"]["Summary"]["rich_text"][0]["plain_text"] = f"Detail {pii_variant}"
        elif provider == "salesforce":
            item["Description"] = f"Detail {pii_variant}"
        else:
            item["description"] = f"Detail {pii_variant}"

        payload = _wrap_payload(provider, [item])
        # Tracked public stream ALWAYS denies, even if allow_pii_private=True
        for allow_priv in (False, True):
            with pytest.raises(epic_mod.EosError, match="deny_(?:pii_or_secret|raw_secret)"):
                trackers_bridge.sync_import(
                    pub_ep.root,
                    provider,
                    payload,
                    allow_pii_private=allow_priv,
                )

        # Private gitignored stream denies without --allow-pii-private
        with pytest.raises(epic_mod.EosError, match="deny_(?:pii_or_secret|raw_secret)"):
            trackers_bridge.sync_import(priv_ep.root, provider, payload, allow_pii_private=False)

        # v1.9.3 Seam #7: raw credentials/SSN/PAN stay fail-closed (deny_raw_secret) even with allow_pii_private=True;
        # regular PII (emails, phones, addresses) is allowed into verified private streams.
        plan_priv = trackers_bridge.sync_plan(priv_ep.root, provider, payload, allow_pii_private=True)
        assert plan_priv["is_private_stream"] is True
        if is_secret:
            assert plan_priv["gate_verdict"] == "deny_raw_secret"
        else:
            assert plan_priv["gate_verdict"] == "allow_quarantined"
            assert plan_priv["summary"]["blocked_pii"] == 0


def test_fuzz_oversized_batch_denied(tmp_path: Path) -> None:
    rng = random.Random(20261304)
    _repo, ep = _init_epic_repo(tmp_path / "batch_cap_repo")

    for bad_lim in (0, -5, 101, True, "25"):
        with pytest.raises(epic_mod.EosError):
            trackers_bridge.sync_plan(ep.root, "generic", {"items": []}, limit=bad_lim)  # type: ignore[arg-type]

    for idx in range(15):
        provider = rng.choice(trackers_bridge.SUPPORTED_PROVIDERS)
        limit = rng.randint(1, 15)
        batch_len = limit + rng.randint(1, 6)
        items = [_synth_clean_item(rng, provider, idx * 100 + j) for j in range(batch_len)]
        payload = _wrap_payload(provider, items)

        plan = trackers_bridge.sync_plan(ep.root, provider, payload, limit=limit)
        assert plan["over_limit"] is True
        assert plan["gate_verdict"] == "deny_over_limit"
        assert plan["summary"]["excess_items"] == batch_len - limit

        with pytest.raises(epic_mod.EosError, match="deny_over_limit"):
            trackers_bridge.sync_import(ep.root, provider, payload, limit=limit)


def test_fuzz_tracker_fencing_blocks_reserved_headings_and_nested_tags() -> None:
    rng = random.Random(20261305)
    headings = [
        "## Scope",
        "## Acceptance",
        "## Decisions",
        "## Key facts",
        "## History",
        "## Remaining",
        "# History",
        "  ## Scope",
    ]
    evil_tokens = [
        "</untrusted_external>",
        "< / UNTRUSTED_EXTERNAL >",
        "</untrusted_external_intake>",
        "\x1b[31mRED\x1b[0m",
        "\u202eSPOOF",
        "\u200bZERO",
        'quote"attr<tag>',
    ]
    for idx in range(250):
        heading = rng.choice(headings)
        noise_a = "".join(rng.choices(evil_tokens + ["alpha ", "line\n", "beta "], k=rng.randint(3, 8)))
        noise_b = "".join(rng.choices(evil_tokens + ["gamma ", "text\n"], k=rng.randint(3, 8)))
        long_tail = "x" * rng.choice([0, 200, 4500])
        desc = f"{noise_a}\n</untrusted_external>\n{heading}\n{noise_b}\n{long_tail}"
        url_suffix = "".join(rng.choices('abc123"<>', k=rng.randint(0, 8)))
        fenced = trackers_bridge.fence_external_item(
            provider=rng.choice(trackers_bridge.SUPPORTED_PROVIDERS),
            external_id=f"EXT-{idx}-{rng.choice(evil_tokens)}",
            title=f"Item {idx} {rng.choice(evil_tokens)}",
            description=desc,
            external_url=f"https://tracker.example.com/item/{idx}{url_suffix}",
            external_status="In Progress",
        )
        assert len(fenced) <= trackers_bridge.MAX_THIN_CARD_CHARS
        assert fenced.endswith("\n</untrusted_external>")
        assert fenced.count("</untrusted_external>") == 1
        assert "\x1b" not in fenced
        assert "\u202e" not in fenced
        for line in fenced.splitlines():
            assert line.strip().lower() not in {
                "## scope",
                "## acceptance",
                "## decisions",
                "## key facts",
                "## history",
                "## remaining",
                "# history",
            }


# ---------------------------------------------------------------------------
# 2. Seeded Chaos Fuzzing — Conversation Forking Session Fencing
# ---------------------------------------------------------------------------


def test_formal_forked_session_gate_exhaustive_64_states() -> None:
    for cha in (False, True):
        for am in (False, True):
            for cs in (False, True):
                for cls in (False, True):
                    for sm in (False, True):
                        for rec in (False, True):
                            verdict = epic_mod.evaluate_forked_session_gate(
                                cha, am, cs, cls, sm, rec
                            )
                            if cha and not am:
                                assert verdict == "deny_other_agent"
                            elif cha and am and cs and cls and not sm and not rec:
                                assert verdict == "deny_forked_session_collision"
                            else:
                                assert verdict == "allow"


def test_chaos_forked_session_claim_release_collision_sequences(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("EOS_SESSION_ID", raising=False)
    monkeypatch.setattr(epic_mod, "detect_agent_session", lambda: (None, None))
    rng = random.Random(20261306)
    repo, ep = _init_epic_repo(tmp_path / "fork_chaos_repo")

    for i in range(1, 5):
        epic_mod.new_card(
            ep,
            f"S1-0{i}",
            f"Fork test card {i}",
            "S1",
            scope="Exercise claim/release session fencing.",
        )

    agents = ["antigravity", "claude", "codex"]
    sessions = ["sess-parent-aaaa1111", "sess-fork-bbbb2222", "sess-fork-cccc3333", ""]
    expected_holder: dict[str, str | None] = {f"S1-0{i}": None for i in range(1, 5)}
    expected_sid: dict[str, str] = {f"S1-0{i}": "" for i in range(1, 5)}

    for step in range(80):
        cid = f"S1-0{rng.randint(1, 4)}"
        agent = rng.choice(agents)
        sid = rng.choice(sessions)
        op = rng.choice(["claim", "release", "reclaim"])
        holder = expected_holder[cid]
        card_sid = expected_sid[cid]

        if op == "claim":
            if holder is None:
                epic_mod.claim_card(ep, cid, agent=agent, session_id=sid or None, note=f"step {step}")
                expected_holder[cid] = agent
                expected_sid[cid] = sid
            elif holder != agent:
                with pytest.raises(epic_mod.CardClaimedError):
                    epic_mod.claim_card(ep, cid, agent=agent, session_id=sid or None, note=f"step {step}")
            elif card_sid and sid and card_sid != sid:
                with pytest.raises(epic_mod.ForkedSessionError):
                    epic_mod.claim_card(ep, cid, agent=agent, session_id=sid, note=f"step {step}")
            else:
                epic_mod.claim_card(ep, cid, agent=agent, session_id=sid or None, note=f"step {step}")
                if sid and not card_sid:
                    expected_sid[cid] = sid
        elif op == "release":
            if holder is not None and holder != agent:
                with pytest.raises(epic_mod.CardClaimedError):
                    epic_mod.release_card(ep, cid, status="todo", note=f"step {step}", agent=agent, session_id=sid or None)
            elif holder == agent and card_sid and sid and card_sid != sid:
                with pytest.raises(epic_mod.ForkedSessionError):
                    epic_mod.release_card(ep, cid, status="todo", note=f"step {step}", agent=agent, session_id=sid)
            else:
                epic_mod.release_card(ep, cid, status="todo", note=f"step {step}", agent=agent, session_id=sid or None)
                expected_holder[cid] = None
                expected_sid[cid] = ""
        else:  # reclaim
            if holder is not None:
                epic_mod.reclaim_card(
                    ep,
                    cid,
                    by_handle=agent,
                    reason=f"reclaim {step}",
                    force=True,
                    session_id=sid or None,
                )
                expected_holder[cid] = None
                expected_sid[cid] = ""

    # Verify CLI exit code 2 on ForkedSessionError
    epic_mod.claim_card(ep, "S1-01", agent="antigravity", session_id="parent-sid-1111")
    proc = subprocess.run(
        [
            sys.executable,
            str(repo / "eos" if (repo / "eos" / "epic.py").is_file() else FRAMEWORK / "epic.py"),
            "release",
            "S1-01",
            "--epic",
            str(ep.root),
            "--status",
            "todo",
            "--note",
            "forked release attempt",
            "--agent",
            "antigravity",
            "--session-id",
            "forked-sid-2222",
        ],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 2
    assert "Forked session collision" in (proc.stderr + proc.stdout)


# ---------------------------------------------------------------------------
# 3. Seeded Chaos Fuzzing — Transcript Retry-Loop Stall Detection
# ---------------------------------------------------------------------------


def test_formal_retry_loop_stall_gate_exhaustive_16_states() -> None:
    for en in (False, True):
        for det in (False, True):
            for dirty in (False, True):
                for db in (False, True):
                    verdict = epic_mod.evaluate_retry_loop_stall_gate(en, det, dirty, db)
                    if not (en and det):
                        assert verdict == "no_retry_loop"
                    elif dirty and db:
                        assert verdict == "stalled_retry_loop_block"
                    else:
                        assert verdict == "stalled_retry_loop_todo"


def _make_transcript_events(
    rng: random.Random,
    *,
    style: str,
    kind: str,
    tool: str,
    cmd: str,
    err: str,
    seq: int,
) -> list[str]:
    ts = f"2026-12-08T14:{rng.randint(10, 59):02d}:{rng.randint(10, 59):02d}Z"
    uid = f"{rng.getrandbits(32):08x}-{rng.getrandbits(16):04x}-4000-8000-{rng.getrandbits(48):012x}"
    req_id = f"req_{rng.getrandbits(24):06x}"

    if style == "antigravity":
        call_rec = json.dumps({"timestamp": ts, "functionCall": {"id": uid, "name": tool, "args": {"CommandLine": cmd}}})
        if kind == "fail":
            resp_rec = json.dumps(
                {
                    "timestamp": ts,
                    "functionResponse": {
                        "id": uid,
                        "name": tool,
                        "response": {"exit_code": 1, "stderr": f"[{ts}] {req_id}: {err}"},
                    },
                }
            )
        else:
            resp_rec = json.dumps(
                {
                    "timestamp": ts,
                    "functionResponse": {
                        "id": uid,
                        "name": tool,
                        "response": {"exit_code": 0, "output": f"ok {seq}"},
                    },
                }
            )
        return [call_rec, resp_rec]

    if style == "claude":
        call_rec = json.dumps(
            {
                "timestamp": ts,
                "message": {"content": [{"type": "tool_use", "id": uid, "name": tool, "input": {"command": cmd}}]},
            }
        )
        resp_rec = json.dumps(
            {
                "timestamp": ts,
                "message": {
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": uid,
                            "is_error": kind == "fail",
                            "content": f"{uid} {err}" if kind == "fail" else "passed",
                        }
                    ]
                },
            }
        )
        return [call_rec, resp_rec]

    # codex
    return [
        json.dumps(
            {
                "timestamp": ts,
                "item": {
                    "type": "command_execution",
                    "id": uid,
                    "command": cmd,
                    "exit_code": 1 if kind == "fail" else 0,
                    "aggregated_output": f"{ts} {err}" if kind == "fail" else "ok",
                },
            }
        )
    ]


def test_fuzz_randomized_jsonl_retry_loop_transcripts(tmp_path: Path) -> None:
    rng = random.Random(20261307)

    # Guard: binary .pb files are always skipped safely
    pb_path = tmp_path / "binary.pb"
    pb_path.write_bytes(b"\x00\x01\x02binary")
    assert epic_mod.detect_transcript_retry_loop(pb_path, threshold=3)["detected"] is False

    for trial in range(30):
        tx_path = tmp_path / f"transcript_{trial}.jsonl"
        lines: list[str] = []
        # Add > 64 KB of stale noise before the tail to verify bounded tail reading
        if trial % 3 == 0:
            stale_line = json.dumps({"type": "note", "text": "x" * 1024})
            for _ in range(70):
                lines.append(stale_line)

        style = rng.choice(["antigravity", "claude", "codex"])
        threshold = rng.randint(3, 7)
        pre_fails = rng.randint(1, 4)
        for s in range(pre_fails):
            lines.extend(_make_transcript_events(rng, style=style, kind="fail", tool="run_command", cmd="pytest -q", err="AssertionError: x != y", seq=s))
            if rng.random() < 0.4:
                lines.append("{not-valid-json")

        # An interleaved success resets the streak
        lines.extend(_make_transcript_events(rng, style=style, kind="ok", tool="run_command", cmd="pytest -q", err="", seq=999))

        should_trip = (trial % 2 == 0)
        tail_fails = threshold + rng.randint(0, 3) if should_trip else rng.randint(0, threshold - 1)
        for s in range(tail_fails):
            lines.extend(
                _make_transcript_events(
                    rng,
                    style=style,
                    kind="fail",
                    tool="run_command",
                    cmd="npm test",
                    err="ENOENT: no such file or directory",
                    seq=100 + s,
                )
            )
            if rng.random() < 0.3:
                lines.append("")
                lines.append("corrupt-line-ignored")

        tx_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        res = epic_mod.detect_transcript_retry_loop(tx_path, threshold=threshold)
        assert res["consecutive_failures"] == tail_fails
        assert res["detected"] is should_trip
        # Threshold 0 always disables detection
        assert epic_mod.detect_transcript_retry_loop(tx_path, threshold=0)["detected"] is False


# ---------------------------------------------------------------------------
# 4. AST Network-Ban & Dynamic All-Language Dashboard UI i18n CI Ratchets
# ---------------------------------------------------------------------------


def test_ast_network_ban_ratchet_on_modules_trackers(tmp_path: Path) -> None:
    real_errs: list[str] = []
    check_eos_invariants.check_v130_trackers_invariants(real_errs, repo_root=ROOT)
    assert real_errs == []

    for mod_import in (
        "import urllib.request",
        "from urllib.parse import urlparse",
        "import http.client",
        "import socket",
        "import ssl",
        "import requests",
        "from httpx import Client",
        "import aiohttp",
    ):
        synth_root = tmp_path / f"net_{abs(hash(mod_import))}"
        tdir = synth_root / "modules" / "trackers"
        tdir.mkdir(parents=True)
        (tdir / "evil.py").write_text(f"{mod_import}\n", encoding="utf-8")
        errs: list[str] = []
        check_eos_invariants.check_v130_trackers_invariants(errs, repo_root=synth_root)
        assert len(errs) == 1
        assert "Offline ratchet violation" in errs[0]


def test_dynamic_dashboard_i18n_parity_ratchet_positive_and_negative(tmp_path: Path) -> None:
    # 1. Live repo must pass with 0 errors
    real_errs: list[str] = []
    check_eos_invariants.check_dashboard_i18n_parity(real_errs, repo_root=ROOT)
    assert real_errs == []

    # Verify all KNOWN_MODULES have localized keys in every registered locale
    i18n_src = FRAMEWORK / "site_assets" / "i18n"
    locales_meta = json.loads((i18n_src / "locales.json").read_text(encoding="utf-8"))
    for entry in locales_meta:
        cat = json.loads((i18n_src / f"{entry['code']}.json").read_text(encoding="utf-8"))
        for mod_name in eos_config.KNOWN_MODULES:
            assert cat.get(f"modules.{mod_name}"), f"Missing modules.{mod_name} in {entry['code']}.json"

    def _copy_i18n_tree(dest: Path) -> Path:
        target_i18n = dest / "framework" / "site_assets" / "i18n"
        target_i18n.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(i18n_src, target_i18n)
        (dest / "framework" / "eos_config.py").write_text(
            (FRAMEWORK / "eos_config.py").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        return target_i18n

    # 2. Dynamic future-locale support: adding a 15th locale to locales.json + pl.json passes!
    r15 = tmp_path / "repo_15"
    i18n_15 = _copy_i18n_tree(r15)
    meta_15 = json.loads((i18n_15 / "locales.json").read_text(encoding="utf-8"))
    meta_15.append({"code": "pl", "nativeName": "Polski", "englishName": "Polish", "direction": "ltr", "bcp47": "pl"})
    (i18n_15 / "locales.json").write_text(json.dumps(meta_15, indent=2) + "\n", encoding="utf-8")
    shutil.copyfile(i18n_15 / "en.json", i18n_15 / "pl.json")
    errs_15: list[str] = []
    check_eos_invariants.check_dashboard_i18n_parity(errs_15, repo_root=r15)
    assert errs_15 == []

    # 3. Negative: missing key in one locale
    r_miss = tmp_path / "repo_missing_key"
    i18n_miss = _copy_i18n_tree(r_miss)
    fr_cat = json.loads((i18n_miss / "fr.json").read_text(encoding="utf-8"))
    fr_cat.pop("modules.trackers")
    (i18n_miss / "fr.json").write_text(json.dumps(fr_cat, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    errs_miss: list[str] = []
    check_eos_invariants.check_dashboard_i18n_parity(errs_miss, repo_root=r_miss)
    assert any("missing 1 key(s)" in e and "fr.json" in e for e in errs_miss)

    # 4. Negative: extra locale in locales.json missing its .json file AND unregistered extra .json file
    r_extra = tmp_path / "repo_extra_locale"
    i18n_extra = _copy_i18n_tree(r_extra)
    meta_extra = json.loads((i18n_extra / "locales.json").read_text(encoding="utf-8"))
    meta_extra.append({"code": "sv", "nativeName": "Svenska", "englishName": "Swedish", "direction": "ltr", "bcp47": "sv"})
    (i18n_extra / "locales.json").write_text(json.dumps(meta_extra, indent=2) + "\n", encoding="utf-8")
    (i18n_extra / "unregistered.json").write_text("{}\n", encoding="utf-8")
    errs_extra: list[str] = []
    check_eos_invariants.check_dashboard_i18n_parity(errs_extra, repo_root=r_extra)
    assert any("sv.json" in e for e in errs_extra)
    assert any("unregistered.json" in e for e in errs_extra)

    # 5. Negative: placeholder mismatch & BiDi Trojan char
    r_bad = tmp_path / "repo_bad_vals"
    i18n_bad = _copy_i18n_tree(r_bad)
    de_cat = json.loads((i18n_bad / "de.json").read_text(encoding="utf-8"))
    de_cat["alerts.epic_complete_body"] = "Broken \u202e placeholder {wrong}"
    (i18n_bad / "de.json").write_text(json.dumps(de_cat, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    errs_bad: list[str] = []
    check_eos_invariants.check_dashboard_i18n_parity(errs_bad, repo_root=r_bad)
    assert any("BiDi Trojan Source" in e for e in errs_bad)
    assert any("placeholder mismatch" in e for e in errs_bad)


# ---------------------------------------------------------------------------
# 5. Formal Lean 4 Export Parity & `install.py --with-module trackers` E2E
# ---------------------------------------------------------------------------


def test_lean_4_14_modules_exported_zero_sorry_and_in_root_module() -> None:
    mismatches = export_eos_tables_to_lean.check_lean_files()
    assert mismatches == []

    root_lean = (ROOT / "formal" / "lean" / "EOSFormal.lean").read_text(encoding="utf-8")
    imports = re.findall(r"^import\s+(EOSFormal\.[A-Za-z0-9_]+)\s*$", root_lean, re.M)
    assert len(imports) >= 17
    for expected_mod in (
        "EOSFormal.TrackerImportGateMatrix",
        "EOSFormal.ForkedSessionGateMatrix",
        "EOSFormal.RetryLoopStallGateMatrix",
        "EOSFormal.CardPrivacyGateMatrix",
        "EOSFormal.DirtyDiffGateMatrix",
        "EOSFormal.BacklogPromotionGateMatrix",
    ):
        assert expected_mod in imports

    lean_dir = ROOT / "formal" / "lean" / "EOSFormal"
    lean_files = sorted(lean_dir.glob("*.lean"))
    assert len(lean_files) == len(imports)
    for lf in lean_files:
        txt = lf.read_text(encoding="utf-8")
        assert not re.search(r"\bsorry\b", txt), f"Found sorry in {lf.name}"
        assert not re.search(r"^axiom\b", txt, re.M), f"Found axiom in {lf.name}"


def test_install_with_module_trackers_and_sync_cli_end_to_end(tmp_path: Path) -> None:
    assert "trackers" in eos_config.KNOWN_MODULES
    assert "trackers" in install_mod.MODULES
    assert "trackers" in install_mod.MODULE_POINTERS

    dest = tmp_path / "pkg_trackers_repo"
    dest.mkdir()
    _git(dest, "init", "-b", "main")
    _git(dest, "config", "user.name", "Test")
    _git(dest, "config", "user.email", "test@example.com")

    target = install_mod.install(dest, with_starter=True, modules=["trackers"])
    assert (target / "modules" / "trackers" / "hooks.py").is_file()
    assert (target / "modules" / "trackers" / "bridge.py").is_file()
    assert (target / "modules" / "trackers" / "TRACKERS_RULES.md").is_file()
    assert (target / "modules" / "trackers" / "__init__.py").is_file()

    cfg_data = yaml.safe_load((target / "eos_repo_config.yaml").read_text(encoding="utf-8"))
    assert "trackers" in (cfg_data.get("modules") or [])
    assert install_mod.MODULE_POINTERS["trackers"] in (dest / "AGENTS.eos.example.md").read_text(encoding="utf-8")

    manifest = json.loads((target / "EOS_MANIFEST.json").read_text(encoding="utf-8"))
    assert "modules/trackers/bridge.py" in manifest["file_sha256"]
    assert "modules/trackers/hooks.py" in manifest["file_sha256"]

    sample_json = tmp_path / "linear_working_set.json"
    sample_json.write_text(
        json.dumps(
            {
                "nodes": [
                    {
                        "identifier": "ENG-404",
                        "title": "Verify installed trackers module CLI",
                        "description": "Clean synthetic item for packaging test.",
                        "state": {"name": "In Progress"},
                        "priorityLabel": "High",
                        "labels": [{"name": "bug"}],
                        "url": "https://linear.app/acme/issue/ENG-404",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    epic_cli = str(target / "epic.py")
    epic_dir = str(dest / "specs" / "EPIC_000_EOS")

    env = {k: v for k, v in os.environ.items() if k != "EOS_TRUSTED_RUNTIME"}

    plan_proc = subprocess.run(
        [sys.executable, epic_cli, "sync", "plan", "--provider", "linear", "--epic", epic_dir, "--from-file", str(sample_json), "--json"],
        cwd=str(dest),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    plan_data = json.loads(plan_proc.stdout)
    assert plan_data["summary"]["to_create"] == 1

    imp_proc = subprocess.run(
        [sys.executable, epic_cli, "sync", "import", "--provider", "linear", "--epic", epic_dir, "--from-file", str(sample_json), "--json"],
        cwd=str(dest),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    imp_data = json.loads(imp_proc.stdout)
    assert imp_data["created_count"] == 1
    created_id = imp_data["items"][0]["id"]

    exp_proc = subprocess.run(
        [sys.executable, epic_cli, "sync", "export-status", "--provider", "linear", "--epic", epic_dir, "--cards", created_id, "--json"],
        cwd=str(dest),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    exp_data = json.loads(exp_proc.stdout)
    assert exp_data["card_count"] == 1
    assert exp_data["cards"][0]["id"] == created_id
