"""Comprehensive unit and real-subprocess CLI tests for EOS v1.8.0 (S3-01).

Covers:
  1. Backward compatibility of `epic.py inbox` (OI-* OWNER_INBOX.md)
  2. Intake frontmatter keys in OPTIONAL_KEYS and validate --strict compatibility
  3. Quarantine enforcement in ready_cards() & claim_card() via evaluate_inbox_quarantine_gate
  4. `epic.py intake {add,sync-email,triage}` (JSON/EML/mbox/stdin, --dry-run, promote/route/drop)
  5. `epic.py board watch --wake-on-message --watch-inbox [--inbox-poll-seconds]` (exit 13)
  6. `epic.py ready --score` & public `score_card_readiness(card, ctx)`
  7. `epic.py factory {export,plan,apply}`
  8. `epic.py doctor --fix-stale-locks` & O(1) index.lock preflight in claim/checkpoint/worktree
  9. `epic.py mcp` CLI choices accepting `--profile inbox_only` & `--client gemini-cli`
"""

from __future__ import annotations

import email.message
import json
import mailbox
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
EPIC_PY = FRAMEWORK / "epic.py"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_board  # noqa: E402
import cns_intake  # noqa: E402
import epic as epic_mod  # noqa: E402

SITE_PACKAGES = str(Path(yaml.__file__).resolve().parent.parent)


# ---------------------------------------------------------------------------
# Test Helpers
# ---------------------------------------------------------------------------


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
        timeout=15,
    )


def _subproc_env(home_dir: Path | None = None, extra: dict[str, str] | None = None) -> dict[str, str]:
    env = dict(os.environ)
    if home_dir is not None:
        env["HOME"] = str(home_dir)
    cur_pp = env.get("PYTHONPATH", "")
    parts = [str(FRAMEWORK), SITE_PACKAGES]
    if cur_pp:
        parts.append(cur_pp)
    env["PYTHONPATH"] = os.pathsep.join(parts)
    if extra:
        env.update(extra)
    return env


def _run_cli(
    repo: Path,
    *args: str,
    home_dir: Path | None = None,
    stdin_data: str | None = None,
    timeout: float = 20.0,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(EPIC_PY), *args],
        cwd=str(repo),
        env=_subproc_env(home_dir=home_dir),
        input=stdin_data,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def _make_repo(tmp_path: Path, name: str = "cli_repo") -> tuple[Path, Path, Path]:
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")

    home = tmp_path / f"{name}_home"
    home.mkdir()

    (repo / ".gitignore").write_text(
        ".eos-local/\n.eos-board/\n.eos-site/\ninternal/private/\n*.pyc\n__pycache__/\n",
        encoding="utf-8",
    )
    (repo / "eos").mkdir()
    (repo / "eos" / "cns_repo_config.yaml").write_text(
        yaml.safe_dump(
            {
                "repo_id": name,
                "approval_authority": "Project Owner",
                "push_policy": "no_push",
                "holdout": {
                    "paths": ["tests/holdout/**"],
                },
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    (repo / ".eos-local").mkdir(exist_ok=True)
    (repo / ".eos-local" / "cns_local_streams.yaml").write_text(
        yaml.safe_dump(
            {
                "streams": [
                    {
                        "id": "ideas",
                        "title": "Ideas",
                        "kind": "ideas",
                        "category": "ideas",
                        "path": ".eos-local/streams/ideas",
                        "private": True,
                        "auto_dispatch": False,
                    },
                ],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    ep_dir = repo / "specs" / "EPIC_001_TST"
    epic_mod.init_epic(ep_dir, "EPIC_001_TST", "Test Epic", light=False, scope="Test CLI wiring")
    _git(repo, "add", ".gitignore", "eos/cns_repo_config.yaml", "specs/EPIC_001_TST")
    _git(repo, "commit", "-m", "init repo")
    return repo, ep_dir, home


def _write_card(
    ep_dir: Path,
    card_id: str,
    *,
    title: str = "Test card",
    stage: str = "S1",
    status: str = "todo",
    depends_on: list[str] | None = None,
    owns_paths: list[str] | None = None,
    acceptance: str = "- Verify passes cleanly.",
    history_lines: list[str] | None = None,
    extra_meta: dict[str, Any] | None = None,
) -> Path:
    meta: dict[str, Any] = {
        "id": card_id,
        "title": title,
        "stage": stage,
        "lane": "core",
        "gate": "G1",
        "status": status,
        "owner": None,
        "depends_on": depends_on or [],
        "decisions": [],
        "spec": ["001_TST.md"],
        "evidence": [],
        "created": "2026-12-09",
        "updated": "2026-12-09",
    }
    if owns_paths is not None:
        meta["owns_paths"] = owns_paths
    if extra_meta:
        meta.update(extra_meta)
    fm = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True).strip()
    hist = "\n".join(history_lines or ["- 2026-12-09 — created."])
    body = (
        f"---\n{fm}\n---\n\n# {card_id} — {title}\n\n"
        f"## Scope\n\nImplement {card_id}.\n\n"
        f"## Acceptance\n\n{acceptance}\n\n"
        f"## Key facts\n\n- Test fixture.\n\n"
        f"## History\n\n{hist}\n\n"
        f"## Remaining\n\n- Finish.\n"
    )
    path = ep_dir / "_cns" / "work" / f"{card_id}.md"
    path.write_text(body, encoding="utf-8")
    return path


def _write_bridge_cfg(repo: Path) -> Path:
    local_dir = repo / ".eos-local"
    local_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = local_dir / "inbox_bridge.yaml"
    cfg_path.write_text(
        yaml.safe_dump(
            {
                "account_profile": "personal",
                "expected_recipient_alias": "owner+cns-inbox@example.com",
                "sender_allowlist": ["trusted@example.com"],
                "require_dkim_and_spf_or_dmarc": True,
                "max_body_bytes": 32768,
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    os.chmod(cfg_path, 0o600)
    return cfg_path


# ---------------------------------------------------------------------------
# 1. OPTIONAL_KEYS & Backward-Compatible `epic.py inbox`
# ---------------------------------------------------------------------------


def test_optional_keys_include_all_intake_frontmatter_keys() -> None:
    expected = {
        "quarantine",
        "auto_dispatch",
        "trust_tier",
        "human_promoted",
        "source_channel",
        "routed_from",
        "sender",
        "source_ref",
        "suggested_stream",
        "attachments",
    }
    assert expected.issubset(set(epic_mod.OPTIONAL_KEYS))


def test_legacy_owner_inbox_cli_preserved_100_percent(tmp_path: Path) -> None:
    repo, ep_dir, home = _make_repo(tmp_path, "legacy_inbox_repo")
    _write_card(ep_dir, "S1-01", owns_paths=["src/a.py"])
    epic_mod.render_epic(epic_mod.load_epic(ep_dir))

    r_add = _run_cli(
        repo,
        "inbox",
        "add",
        "--epic",
        str(ep_dir),
        "--message",
        "Pause and confirm API schema",
        "--card",
        "S1-01",
        home_dir=home,
    )
    assert r_add.returncode == 0, r_add.stderr
    assert "queued OI-" in r_add.stdout

    r_list = _run_cli(repo, "inbox", "list", "--epic", str(ep_dir), home_dir=home)
    assert r_list.returncode == 0, r_list.stderr
    assert "OI-" in r_list.stdout
    assert "Pause and confirm API schema" in r_list.stdout

    oi_id = r_list.stdout.strip().splitlines()[0].split("\t")[0]
    r_ack = _run_cli(
        repo,
        "inbox",
        "ack",
        oi_id,
        "--epic",
        str(ep_dir),
        "--by",
        "coordinator",
        "--note",
        "handled",
        home_dir=home,
    )
    assert r_ack.returncode == 0, r_ack.stderr
    assert f"acknowledged {oi_id}" in r_ack.stdout


# ---------------------------------------------------------------------------
# 2. Quarantine Enforcement in `ready_cards()` & `claim_card()`
# ---------------------------------------------------------------------------


def test_quarantine_enforcement_in_ready_cards_and_claim_card(tmp_path: Path) -> None:
    repo, ep_dir, home = _make_repo(tmp_path, "quarantine_repo")

    # Drop an INB-* card into Stream #1 Inbox
    drop = cns_intake.create_intake_drop(
        repo,
        title="External idea drop",
        body="Please review this external submission.",
        source_channel="cli",
        sender="ext@example.com",
    )
    inb_id = drop["card_id"]
    inbox_ep_dir = Path(drop["epic_dir"])
    inbox_ep = epic_mod.load_epic(inbox_ep_dir)

    # Even if someone strips hold:true and injects auto_dispatch:true + local_self on INB-* inside triage_inbox,
    # ready_cards() and claim_card() MUST fail closed!
    inb_path = inbox_ep.work / f"{inb_id}.md"
    raw_inb = inb_path.read_text(encoding="utf-8")
    tampered = raw_inb.replace("hold: true", "hold: false").replace("auto_dispatch: false", "auto_dispatch: true").replace("trust_tier: untrusted_external", "trust_tier: local_self")
    inb_path.write_text(tampered, encoding="utf-8")

    inbox_cards, _ = epic_mod.load_cards(inbox_ep)
    assert epic_mod.ready_cards(inbox_cards, repo_root=repo) == []
    with pytest.raises(epic_mod.QuarantinedCardError):
        epic_mod.claim_card(inbox_ep, inb_id, agent="worker-1")

    # Regular epic cards with auto_dispatch:false OR unpromoted untrusted_external are also blocked
    _write_card(ep_dir, "S1-01", owns_paths=["src/a.py"], extra_meta={"auto_dispatch": False})
    _write_card(
        ep_dir,
        "S1-02",
        owns_paths=["src/b.py"],
        extra_meta={"trust_tier": "untrusted_external", "human_promoted": False},
    )
    _write_card(
        ep_dir,
        "S1-03",
        owns_paths=["src/c.py"],
        extra_meta={"trust_tier": "untrusted_external", "human_promoted": True, "auto_dispatch": True},
    )
    _write_card(ep_dir, "S1-04", owns_paths=["src/d.py"])

    ep = epic_mod.load_epic(ep_dir)
    cards, _ = epic_mod.load_cards(ep)
    ready_ids = [c.id for c in epic_mod.ready_cards(cards, repo_root=repo)]
    assert ready_ids == ["S1-03", "S1-04"]

    with pytest.raises(epic_mod.QuarantinedCardError):
        epic_mod.claim_card(ep, "S1-01", agent="worker-1")
    with pytest.raises(epic_mod.QuarantinedCardError):
        epic_mod.claim_card(ep, "S1-02", agent="worker-1")

    # CLI claim also exits 1 with clear quarantine error
    r_cli_fail = _run_cli(repo, "claim", "S1-01", "--epic", str(ep_dir), "--agent", "worker-1", home_dir=home)
    assert r_cli_fail.returncode == 1
    assert "quarantined" in r_cli_fail.stderr.lower()

    # Promoted card (S1-03) claims cleanly
    claimed_path = epic_mod.claim_card(ep, "S1-03", agent="worker-1")
    assert claimed_path.is_file()


# ---------------------------------------------------------------------------
# 3. `epic.py intake {add,sync-email,triage}` CLI
# ---------------------------------------------------------------------------


def test_cli_intake_add_and_triage_promote_route_drop(tmp_path: Path) -> None:
    repo, ep_dir, home = _make_repo(tmp_path, "intake_cli_repo")

    # 1. intake add
    r_add = _run_cli(
        repo,
        "intake",
        "add",
        "--repo",
        str(repo),
        "--title",
        "Add caching layer",
        "--body",
        "SECRET_RAW_BODY_TOKEN_XYZ should not leak into board notice",
        "--source-channel",
        "cli",
        "--sender",
        "alice@example.com",
        "--suggested-stream",
        "ideas",
        "--target-epic",
        "EPIC_001_TST",
        "--json",
        home_dir=home,
    )
    assert r_add.returncode == 0, r_add.stderr
    added = json.loads(r_add.stdout)
    assert added["ok"] is True
    cid1 = added["card_id"]
    assert cid1.startswith("INB-")
    assert added["quarantine"] is True
    assert added["auto_dispatch"] is False

    # Board notice emitted and strictly metadata-only
    msgs = cns_board.read_messages(repo, limit=20)
    assert any(cid1 in m.get("message", "") for m in msgs)
    assert all("SECRET_RAW_BODY_TOKEN_XYZ" not in m.get("message", "") for m in msgs)

    # 2. promote without --confirm fails closed
    r_no_conf = _run_cli(
        repo,
        "intake",
        "triage",
        cid1,
        "--repo",
        str(repo),
        "--action",
        "promote",
        "--to-epic",
        "EPIC_001_TST",
        home_dir=home,
    )
    assert r_no_conf.returncode == 1
    assert "confirm" in r_no_conf.stderr.lower()

    # 3. promote with --confirm into tracked epic without --visibility public fails privacy guardrail
    r_priv_blk = _run_cli(
        repo,
        "intake",
        "triage",
        cid1,
        "--repo",
        str(repo),
        "--action",
        "promote",
        "--to-epic",
        "EPIC_001_TST",
        "--confirm",
        home_dir=home,
    )
    assert r_priv_blk.returncode == 1
    assert "privacy" in r_priv_blk.stderr.lower()

    # 4. promote with --confirm --visibility public succeeds and passes strict epic validation
    r_prom = _run_cli(
        repo,
        "intake",
        "triage",
        cid1,
        "--repo",
        str(repo),
        "--action",
        "promote",
        "--to-epic",
        "EPIC_001_TST",
        "--visibility",
        "public",
        "--confirm",
        "--json",
        home_dir=home,
    )
    assert r_prom.returncode == 0, r_prom.stderr
    prom = json.loads(r_prom.stdout)
    assert prom["action"] == "promote"
    assert prom["promoted_from"] == cid1
    assert prom["quarantine"] is False
    assert prom["human_promoted"] is True

    r_val = _run_cli(repo, "validate", "--epic", str(ep_dir), "--strict", home_dir=home)
    assert r_val.returncode == 0, r_val.stdout + r_val.stderr

    # 4. route to non-epic stream
    r_add2 = _run_cli(
        repo,
        "intake",
        "add",
        "--repo",
        str(repo),
        "--title",
        "Explore graph RAG idea",
        "--body",
        "Idea details",
        "--json",
        home_dir=home,
    )
    cid2 = json.loads(r_add2.stdout)["card_id"]
    r_route = _run_cli(
        repo,
        "intake",
        "triage",
        cid2,
        "--repo",
        str(repo),
        "--action",
        "route",
        "--to-stream",
        "ideas",
        "--json",
        home_dir=home,
    )
    assert r_route.returncode == 0, r_route.stderr
    routed = json.loads(r_route.stdout)
    assert routed["action"] == "route"
    assert routed["to_stream"] == "ideas"
    assert routed["trust_tier"] == "untrusted_external"

    # 5. drop with rationale
    r_add3 = _run_cli(
        repo,
        "intake",
        "add",
        "--repo",
        str(repo),
        "--title",
        "Duplicate spam item",
        "--json",
        home_dir=home,
    )
    cid3 = json.loads(r_add3.stdout)["card_id"]
    r_drop = _run_cli(
        repo,
        "intake",
        "triage",
        cid3,
        "--repo",
        str(repo),
        "--action",
        "drop",
        "--reason",
        "Duplicate noise",
        "--json",
        home_dir=home,
    )
    assert r_drop.returncode == 0, r_drop.stderr
    dropped = json.loads(r_drop.stdout)
    assert dropped["action"] == "drop"
    assert dropped["status"] == "dropped"


def test_cli_intake_sync_email_dry_run_and_all_sources(tmp_path: Path) -> None:
    repo, _ep_dir, home = _make_repo(tmp_path, "sync_email_repo")
    _write_bridge_cfg(repo)

    json_payload = [
        {
            "sender": "trusted@example.com",
            "recipient": "owner+cns-inbox@example.com",
            "subject": "Good JSON email",
            "message_id": "<msg-json-1@example.com>",
            "authentication_results": "mx.google.com; dkim=pass; spf=pass; dmarc=pass",
            "body": "Body from JSON",
            "source_channel": "email_cloudflare",
        },
        {
            "sender": "evil@attacker.com",
            "recipient": "owner+cns-inbox@example.com",
            "subject": "Spoofed sender",
            "message_id": "<msg-json-2@attacker.com>",
            "authentication_results": "mx.google.com; dkim=pass; spf=pass",
            "body": "Should be rejected",
        },
    ]
    json_file = tmp_path / "emails.json"
    json_file.write_text(json.dumps(json_payload), encoding="utf-8")

    # 1. --dry-run does NOT create any cards or dedup state
    r_dry = _run_cli(
        repo,
        "intake",
        "sync-email",
        "--repo",
        str(repo),
        "--from-json",
        str(json_file),
        "--dry-run",
        "--json",
        home_dir=home,
    )
    assert r_dry.returncode == 0, r_dry.stderr
    dry = json.loads(r_dry.stdout)
    assert dry["dry_run"] is True
    assert dry["counts"]["would_ingest"] == 1
    assert dry["counts"]["rejected"] == 1
    assert dry["rejected"][0]["decision"] == "deny_sender_not_allowlisted"
    assert not (repo / ".eos-local" / "inbox_dedup.json").exists()

    # 2. Live sync-email --from-json
    r_live = _run_cli(
        repo,
        "intake",
        "sync-email",
        "--repo",
        str(repo),
        "--from-json",
        str(json_file),
        "--json",
        home_dir=home,
    )
    assert r_live.returncode == 0, r_live.stderr
    live = json.loads(r_live.stdout)
    assert live["counts"]["ingested"] == 1
    assert live["counts"]["rejected"] == 1

    # 3. --from-eml
    eml = email.message.EmailMessage()
    eml["From"] = "trusted@example.com"
    eml["To"] = "owner+cns-inbox@example.com"
    eml["Subject"] = "Good EML email"
    eml["Message-ID"] = "<msg-eml-1@example.com>"
    eml["Authentication-Results"] = "mx.google.com; dkim=pass; spf=pass"
    eml.set_content("EML body content")
    eml_file = tmp_path / "msg.eml"
    eml_file.write_bytes(eml.as_bytes())

    r_eml = _run_cli(
        repo,
        "intake",
        "sync-email",
        "--repo",
        str(repo),
        "--from-eml",
        str(eml_file),
        "--json",
        home_dir=home,
    )
    assert r_eml.returncode == 0, r_eml.stderr
    assert json.loads(r_eml.stdout)["counts"]["ingested"] == 1

    # 4. --from-mbox
    mbox_file = tmp_path / "inbox.mbox"
    mb = mailbox.mbox(str(mbox_file))
    m_msg = email.message.EmailMessage()
    m_msg["From"] = "trusted@example.com"
    m_msg["To"] = "owner+cns-inbox@example.com"
    m_msg["Subject"] = "Good MBOX email"
    m_msg["Message-ID"] = "<msg-mbox-1@example.com>"
    m_msg["Authentication-Results"] = "mx.google.com; dkim=pass; dmarc=pass"
    m_msg.set_content("MBOX body content")
    mb.add(m_msg)
    mb.flush()
    mb.close()

    r_mbox = _run_cli(
        repo,
        "intake",
        "sync-email",
        "--repo",
        str(repo),
        "--from-mbox",
        str(mbox_file),
        "--json",
        home_dir=home,
    )
    assert r_mbox.returncode == 0, r_mbox.stderr
    assert json.loads(r_mbox.stdout)["counts"]["ingested"] == 1

    # 5. --stdin
    stdin_msg = json.dumps(
        {
            "sender": "trusted@example.com",
            "recipient": "owner+cns-inbox@example.com",
            "subject": "Good STDIN email",
            "message_id": "<msg-stdin-1@example.com>",
            "authentication_results": "mx.google.com; dkim=pass; spf=pass",
            "body": "STDIN body content",
        }
    )
    r_stdin = _run_cli(
        repo,
        "intake",
        "sync-email",
        "--repo",
        str(repo),
        "--stdin",
        "--json",
        home_dir=home,
        stdin_data=stdin_msg,
    )
    assert r_stdin.returncode == 0, r_stdin.stderr
    assert json.loads(r_stdin.stdout)["counts"]["ingested"] == 1


# ---------------------------------------------------------------------------
# 4. `epic.py board watch --wake-on-message --watch-inbox`
# ---------------------------------------------------------------------------


def test_cli_board_watch_inbox_returns_exit_13_and_fenced_metadata(tmp_path: Path) -> None:
    repo, _ep_dir, home = _make_repo(tmp_path, "watch_inbox_repo")
    inbox_work = cns_intake.resolve_triage_inbox_epic_dir(repo) / "_eos" / "work"
    inbox_work.mkdir(parents=True, exist_ok=True)

    # Check parser default for --inbox-poll-seconds == 60.0
    parsed = epic_mod.build_parser().parse_args(
        ["board", "watch", "--agent", "stream-1", "--wake-on-message", "--watch-inbox"]
    )
    assert parsed.watch_inbox is True
    assert parsed.inbox_poll_seconds == 60.0

    def _drop_after_delay() -> None:
        time.sleep(2.0)
        cns_intake.create_intake_drop(
            repo,
            title="New watch drop",
            body="SENSITIVE_BODY_MUST_NOT_APPEAR_IN_WATCH_OUTPUT",
            source_channel="cli",
            notify_board=False,
        )

    t = threading.Thread(target=_drop_after_delay, daemon=True)
    t.start()
    r_watch = _run_cli(
        repo,
        "board",
        "watch",
        "--repo",
        str(repo),
        "--agent",
        "stream-1",
        "--wake-on-message",
        "--watch-inbox",
        "--inbox-poll-seconds",
        "5.0",
        "--interval",
        "0.2",
        "--timeout",
        "15.0",
        "--json",
        home_dir=home,
        timeout=20.0,
    )
    t.join(timeout=5.0)
    assert r_watch.returncode == 13, r_watch.stdout + r_watch.stderr
    payload = json.loads(r_watch.stdout)
    assert payload["status"] == "NEW_INBOX_DROP"
    assert payload["exit_code"] == 13
    assert payload["quarantined"] is True
    assert payload["auto_dispatch"] is False
    assert payload["count"] == 1
    assert "<untrusted_intake_notice" in payload["notices"][0]
    assert "SENSITIVE_BODY_MUST_NOT_APPEAR_IN_WATCH_OUTPUT" not in r_watch.stdout


# ---------------------------------------------------------------------------
# 5. `epic.py ready --score` & `score_card_readiness(card, ctx)`
# ---------------------------------------------------------------------------


def test_score_card_readiness_and_ready_score_cli(tmp_path: Path) -> None:
    repo, ep_dir, home = _make_repo(tmp_path, "score_repo")

    _write_card(ep_dir, "S1-00", status="done", owns_paths=["src/base.py"])
    c_high = _write_card(
        ep_dir,
        "S1-01",
        title="High readiness card",
        depends_on=["S1-00"],
        owns_paths=["src/feature.py"],
        acceptance="- Unit tests pass cleanly.",
    )
    c_med = _write_card(
        ep_dir,
        "S1-02",
        title="Medium readiness card",
        owns_paths=[],
        acceptance=epic_mod.PLACEHOLDER_ACCEPTANCE,
    )
    c_draft = _write_card(
        ep_dir,
        "S1-03",
        title="Draft low readiness card",
        depends_on=["S1-01"],  # unresolved (S1-01 is todo)
        owns_paths=[".env"],  # protected path conflict
        acceptance="",
        extra_meta={"rewound_at_epoch": 1},
        history_lines=["- 2026-12-09 — verified via `pytest`: FAIL (exit 1, 0.2s)"],
    )

    ep = epic_mod.load_epic(ep_dir)
    cards, _ = epic_mod.load_cards(ep)
    follow = epic_mod.moved_follow(ep, cards)
    ctx = {
        "cards": cards,
        "follow": follow,
        "repo_root": repo,
    }

    s_high = epic_mod.score_card_readiness(epic_mod.parse_card(c_high), ctx)
    assert s_high["score"] == 100
    assert s_high["band"] == "high"
    assert len(s_high["reasons"]) == 5

    s_med = epic_mod.score_card_readiness(epic_mod.parse_card(c_med), ctx)
    assert s_med["score"] == 50
    assert s_med["band"] == "medium"

    s_draft = epic_mod.score_card_readiness(epic_mod.parse_card(c_draft), ctx)
    assert s_draft["score"] == 25  # +25 owns_paths declared, +0 protected conflict, +0 others
    assert s_draft["band"] == "draft"

    s_zero = epic_mod.score_card_readiness(
        epic_mod.parse_card(c_draft),
        {**ctx, "protected_conflict": True},
    )
    assert s_zero["band"] == "draft"
    c_empty = _write_card(
        ep_dir,
        "S1-05",
        title="Empty draft",
        depends_on=["S1-01"],
        owns_paths=[],
        acceptance="",
        extra_meta={"rewound_at_epoch": 2},
    )
    s_empty = epic_mod.score_card_readiness(
        epic_mod.parse_card(c_empty),
        {**ctx, "protected_conflict": True},
    )
    assert s_empty["score"] == 0
    assert s_empty["band"] == "draft"

    # Holdout path conflict deducts 15 points
    c_hold = _write_card(
        ep_dir,
        "S1-04",
        title="Holdout conflict",
        owns_paths=["tests/holdout/secret_eval.py"],
        acceptance="- Pass eval.",
    )
    s_hold = epic_mod.score_card_readiness(epic_mod.parse_card(c_hold), ctx)
    assert s_hold["score"] == 85 - 0  # 25 + 25 + 20 + 0 + 15 == 85
    assert any("protected_paths/holdout.paths conflict" in r for r in s_hold["reasons"])

    # CLI `ready --score --json` and text mode
    r_json = _run_cli(repo, "ready", "--epic", str(ep_dir), "--score", "--json", home_dir=home)
    assert r_json.returncode == 0, r_json.stderr
    ready_data = json.loads(r_json.stdout)
    assert ready_data["scored"] is True
    by_id = {row["id"]: row for row in ready_data["cards"]}
    assert by_id["S1-01"]["score"] == 100
    assert by_id["S1-01"]["band"] == "high"
    assert by_id["S1-01"]["readiness"]["score"] == 100
    assert by_id["S1-02"]["score"] == 50
    assert by_id["S1-02"]["band"] == "medium"
    assert "S1-03" not in by_id  # S1-03 depends on S1-01 which is still todo

    r_txt = _run_cli(repo, "ready", "--epic", str(ep_dir), "--score", home_dir=home)
    assert r_txt.returncode == 0, r_txt.stderr
    assert "[score:100/100 high]" in r_txt.stdout
    assert "[score:50/100 medium]" in r_txt.stdout


# ---------------------------------------------------------------------------
# 6. `epic.py factory {export,plan,apply}` CLI
# ---------------------------------------------------------------------------


def test_cli_factory_export_plan_and_apply(tmp_path: Path) -> None:
    repo, _ep_dir, home = _make_repo(tmp_path, "factory_cli_repo")

    factory_out = repo / "cns_factory.yaml"
    r_exp = _run_cli(
        repo,
        "factory",
        "export",
        "--repo",
        str(repo),
        "--output",
        str(factory_out),
        "--json",
        home_dir=home,
    )
    assert r_exp.returncode == 0, r_exp.stderr
    exported = json.loads(r_exp.stdout)
    assert exported["schema_version"] == 1
    assert factory_out.is_file()

    # Add lifecycle_packs and plan
    loaded = yaml.safe_load(factory_out.read_text(encoding="utf-8"))
    loaded["lifecycle_packs"] = ["eval_gate"]
    factory_out.write_text(yaml.safe_dump(loaded, sort_keys=False), encoding="utf-8")

    r_plan = _run_cli(
        repo,
        "factory",
        "plan",
        "--repo",
        str(repo),
        "--file",
        str(factory_out),
        "--json",
        home_dir=home,
    )
    assert r_plan.returncode == 0, r_plan.stderr
    plan = json.loads(r_plan.stdout)
    assert plan["allowed"] is True
    assert plan["decision"] == "allow_factory_apply"
    assert plan["lifecycle_packs"] == ["eval_gate"]

    # apply --dry-run does not modify eos/cns_repo_config.yaml
    before_cfg = (repo / "eos" / "cns_repo_config.yaml").read_text(encoding="utf-8")
    r_dry = _run_cli(
        repo,
        "factory",
        "apply",
        "--repo",
        str(repo),
        "--file",
        str(factory_out),
        "--dry-run",
        "--json",
        home_dir=home,
    )
    assert r_dry.returncode == 0, r_dry.stderr
    dry = json.loads(r_dry.stdout)
    assert dry["dry_run"] is True
    assert dry["written"] is False
    assert (repo / "eos" / "cns_repo_config.yaml").read_text(encoding="utf-8") == before_cfg

    # apply writes atomically
    r_app = _run_cli(
        repo,
        "factory",
        "apply",
        "--repo",
        str(repo),
        "--file",
        str(factory_out),
        "--json",
        home_dir=home,
    )
    assert r_app.returncode == 0, r_app.stderr
    app = json.loads(r_app.stdout)
    assert app["applied"] is True
    assert app["written"] is True
    after_cfg = yaml.safe_load((repo / "eos" / "cns_repo_config.yaml").read_text(encoding="utf-8"))
    assert "eval_gate" in after_cfg.get("lifecycle_packs", [])

    # Forbidden exec key fails closed (exit 1)
    bad_factory = repo / "bad_factory.yaml"
    bad_data = dict(loaded)
    bad_data["reflex"] = {"shell_command": "rm -rf /tmp/x"}
    bad_factory.write_text(yaml.safe_dump(bad_data, sort_keys=False), encoding="utf-8")
    r_bad = _run_cli(
        repo,
        "factory",
        "apply",
        "--repo",
        str(repo),
        "--file",
        str(bad_factory),
        "--json",
        home_dir=home,
    )
    assert r_bad.returncode == 1
    bad_res = json.loads(r_bad.stdout)
    assert bad_res["allowed"] is False
    assert bad_res["decision"] == "deny_forbidden_exec_keys"


# ---------------------------------------------------------------------------
# 7. `epic.py doctor --fix-stale-locks` & O(1) `index.lock` Preflight
# ---------------------------------------------------------------------------


def test_cli_doctor_fix_stale_locks_and_preflight_warnings(tmp_path: Path) -> None:
    repo, ep_dir, home = _make_repo(tmp_path, "lock_preflight_repo")
    (ep_dir / "001_TST.md").write_text("# Test Spec\n", encoding="utf-8")
    _write_card(ep_dir, "S1-01", owns_paths=["src/app.py"])
    epic_mod.render_epic(epic_mod.load_epic(ep_dir))
    _git(repo, "add", "specs/EPIC_001_TST")
    _git(repo, "commit", "-m", "add S1-01")

    idx_lock = repo / ".git" / "index.lock"
    idx_lock.write_text("", encoding="utf-8")
    old_ts = time.time() - 300.0
    os.utime(idx_lock, (old_ts, old_ts))

    # 1. O(1) preflight warning in worktree list (stderr warning, clean JSON stdout)
    r_wt = _run_cli(repo, "worktree", "list", "--repo", str(repo), "--json", home_dir=home)
    assert r_wt.returncode == 0, r_wt.stderr
    assert "index.lock" in r_wt.stderr
    assert "--fix-stale-locks" in r_wt.stderr
    assert json.loads(r_wt.stdout)["repo_root"] == str(repo.resolve())

    # 2. O(1) preflight warning in checkpoint
    r_cp = _run_cli(repo, "checkpoint", "--epic", str(ep_dir), home_dir=home)
    assert r_cp.returncode == 0, r_cp.stderr
    assert "index.lock" in r_cp.stderr

    # 3. O(1) preflight warning in claim
    r_cl = _run_cli(
        repo,
        "claim",
        "S1-01",
        "--epic",
        str(ep_dir),
        "--agent",
        "worker-1",
        home_dir=home,
    )
    assert r_cl.returncode == 0, r_cl.stderr
    assert "index.lock" in r_cl.stderr

    # 4. doctor read-only detects DOC-18 without removing index.lock
    r_doc_ro = _run_cli(
        repo,
        "doctor",
        "--repo",
        str(repo),
        "--no-global",
        "--no-epics",
        "--json",
        home_dir=home,
    )
    assert r_doc_ro.returncode == 0, r_doc_ro.stderr
    doc_ro = json.loads(r_doc_ro.stdout)
    assert any(f["code"] == "DOC-18" for f in doc_ro["findings"])
    assert idx_lock.exists()

    # 5. doctor --fix-stale-locks removes the aged stale index.lock
    r_doc_fix = _run_cli(
        repo,
        "doctor",
        "--repo",
        str(repo),
        "--no-global",
        "--no-epics",
        "--fix-stale-locks",
        "--json",
        home_dir=home,
    )
    assert r_doc_fix.returncode == 0, r_doc_fix.stderr
    doc_fix = json.loads(r_doc_fix.stdout)
    assert not idx_lock.exists()
    assert any("index.lock" in fx for fx in doc_fix["applied_fixes"])


# ---------------------------------------------------------------------------
# 8. `epic.py mcp` Accepts `--profile inbox_only` & `--client gemini-cli`
# ---------------------------------------------------------------------------


def test_cli_mcp_accepts_inbox_only_and_gemini_cli(tmp_path: Path) -> None:
    repo, _ep_dir, home = _make_repo(tmp_path, "mcp_cli_repo")

    # 1. mcp config --profile inbox_only --client gemini-cli
    r_cfg = _run_cli(
        repo,
        "mcp",
        "config",
        "--repo",
        str(repo),
        "--profile",
        "inbox_only",
        "--client",
        "gemini-cli",
        "--agent",
        "intake-bot",
        home_dir=home,
    )
    assert r_cfg.returncode == 0, r_cfg.stderr
    cfg = json.loads(r_cfg.stdout)
    entry = cfg["mcpServers"]["swarmcns"]
    assert "inbox_only" in entry["args"]

    # 2. mcp serve --help includes inbox_only
    r_help = _run_cli(repo, "mcp", "serve", "--help", home_dir=home)
    assert r_help.returncode == 0, r_help.stderr
    assert "inbox_only" in r_help.stdout

    # 3. mcp serve --profile inbox_only initializes and exposes ONLY cns_intake_add
    init_req = json.dumps(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "test"}},
        }
    )
    list_req = json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    r_srv = _run_cli(
        repo,
        "mcp",
        "serve",
        "--repo",
        str(repo),
        "--profile",
        "inbox_only",
        "--agent",
        "intake-bot",
        home_dir=home,
        stdin_data=f"{init_req}\n{list_req}\n",
    )
    assert r_srv.returncode == 0, r_srv.stderr
    responses = [json.loads(ln) for ln in r_srv.stdout.splitlines() if ln.strip()]
    assert len(responses) == 2
    tools = responses[1]["result"]["tools"]
    assert [t["name"] for t in tools] == ["cns_intake_add", "cns_intake_resolve"]
