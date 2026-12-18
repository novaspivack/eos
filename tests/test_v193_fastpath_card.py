"""Tests for EOS v1.9.3 S1-03: fast-path card creation, pure-stdlib YAML fallback, epic.py Seam #4, and lean cns-card skill."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK_DIR = ROOT / "framework"
if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))

import cns_privacy  # noqa: E402
import cns_yaml_fallback  # noqa: E402
import epic as epic_mod  # noqa: E402


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _load_script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _init_repo_with_private_stream(
    tmp_path: Path,
    *,
    stream_rel: str = ".cns-local/private/EPIC_900_INB_INBOX",
    stream_id: str = "private-inbox",
    gitignore_private: bool = True,
) -> tuple[Path, Path, Path]:
    repo = tmp_path / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")

    gi_lines = [".cns-site/", ".cns-board/", ".cns-chat/"]
    if gitignore_private:
        gi_lines.extend([".cns-local/", "internal/private/"])
    (repo / ".gitignore").write_text("\n".join(gi_lines) + "\n", encoding="utf-8")

    _load_script("install").install(repo, with_starter=False)

    pub_epic = repo / "specs" / "EPIC_001_PUB"
    epic_mod.init_epic(pub_epic, "EPIC_001_PUB", "Public Feature Epic", light=False, scope="Public tracked scope")

    priv_epic = repo / stream_rel
    epic_mod.init_epic(priv_epic, "EPIC_900_INB", "Private Inbox Stream", light=False, scope="Private inbox scope")

    streams_cfg = repo / ".cns-local" / "cns_local_streams.yaml"
    streams_cfg.parent.mkdir(parents=True, exist_ok=True)
    streams_cfg.write_text(
        f"streams:\n"
        f"  - id: {stream_id}\n"
        f"    title: Private Inbox\n"
        f"    kind: cns_epics\n"
        f"    category: inbox\n"
        f"    private: true\n"
        f"    paths:\n"
        f"      - {stream_rel}\n",
        encoding="utf-8",
    )

    _git(repo, "add", ".gitignore", "cns", "specs/EPIC_001_PUB")
    _git(repo, "commit", "-m", "init repo")
    return repo, pub_epic, priv_epic


# ---------------------------------------------------------------------------
# 1. Pure-stdlib YAML fallback tests
# ---------------------------------------------------------------------------


def test_cns_yaml_fallback_parses_and_dumps_eos_constructs() -> None:
    sample = """---
# Leading comment
id: S1-01
title: "Fix #123: https://example.com/a#frag"
enabled: true
disabled: false
empty_val: null
tilde_val: ~
count: 42
ratio: 3.14
tags: [ux, "fast-path", {nested: 1, flag: false}]
depends_on:
- S1-00
- "S1-00B"
items:
  - key: first
    note: 'it''s valid # inside quotes'
    meta:
      retries: 3
  - key: second
    multi_flow: [
      alpha,
      beta,
    ]
body_literal: |
  line one
  line two
body_folded: >
  folded
  paragraph

  second para
body_strip: |-
  no trailing newline
...
"""
    parsed = cns_yaml_fallback.safe_load(sample)
    assert isinstance(parsed, dict)
    assert parsed["id"] == "S1-01"
    assert parsed["title"] == "Fix #123: https://example.com/a#frag"
    assert parsed["enabled"] is True
    assert parsed["disabled"] is False
    assert parsed["empty_val"] is None
    assert parsed["tilde_val"] is None
    assert parsed["count"] == 42
    assert parsed["ratio"] == pytest.approx(3.14)
    assert parsed["tags"] == ["ux", "fast-path", {"nested": 1, "flag": False}]
    assert parsed["depends_on"] == ["S1-00", "S1-00B"]
    assert parsed["items"] == [
        {"key": "first", "note": "it's valid # inside quotes", "meta": {"retries": 3}},
        {"key": "second", "multi_flow": ["alpha", "beta"]},
    ]
    assert parsed["body_literal"] == "line one\nline two\n"
    assert parsed["body_folded"] == "folded paragraph\nsecond para\n"
    assert parsed["body_strip"] == "no trailing newline"

    dumped = cns_yaml_fallback.safe_dump(parsed, sort_keys=False)
    reloaded = cns_yaml_fallback.safe_load(dumped)
    assert reloaded == parsed

    # SafeLoader compatibility and unsafe loader refusal
    assert cns_yaml_fallback.load("a: 1\n", Loader=cns_yaml_fallback.SafeLoader) == {"a": 1}

    class _UnsafeLoader:
        pass

    with pytest.raises(cns_yaml_fallback.YAMLError):
        cns_yaml_fallback.load("a: 1\n", Loader=_UnsafeLoader)


def test_epic_cli_runs_without_pyyaml_via_stdlib_fallback(tmp_path: Path) -> None:
    repo, _pub_epic, priv_epic = _init_repo_with_private_stream(tmp_path)
    runner = tmp_path / "run_without_pyyaml.py"
    runner.write_text(
        "import importlib.abc, sys\n"
        "from pathlib import Path\n"
        "\n"
        "class _BlockPyYaml(importlib.abc.MetaPathFinder):\n"
        "    def find_spec(self, fullname, path, target=None):\n"
        "        if fullname == 'yaml' or fullname.startswith('yaml.'):\n"
        "            raise ModuleNotFoundError(\"No module named 'yaml'\")\n"
        "        return None\n"
        "\n"
        "sys.meta_path.insert(0, _BlockPyYaml())\n"
        f"sys.path.insert(0, {str(repo / 'cns')!r})\n"
        "import epic\n"
        "assert 'yaml' in sys.modules\n"
        "rc = epic.main([\n"
        "    'new', '--repo', sys.argv[1], '--private', '--auto-id',\n"
        "    '--title', 'No-PyYAML private card',\n"
        "    '--scope', 'Verify pure stdlib YAML fallback',\n"
        "    '--acceptance', 'Card validates cleanly without PyYAML',\n"
        "    '--json',\n"
        "])\n"
        "assert rc == 0\n"
        "rc_r = epic.main(['render', '--epic', sys.argv[2]])\n"
        "assert rc_r == 0\n"
        "rc_v = epic.main(['validate', '--strict', '--epic', sys.argv[2]])\n"
        "assert rc_v == 0\n",
        encoding="utf-8",
    )
    proc = subprocess.run(
        [sys.executable, str(runner), str(repo), str(priv_epic)],
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
    payload, _ = json.JSONDecoder().raw_decode(proc.stdout.lstrip())
    assert payload["ok"] is True
    assert len(payload["cards"]) == 1
    assert payload["rendered"] is True
    assert payload["validation"]["ok"] is True


# ---------------------------------------------------------------------------
# 2. Fast-path card creation (--private, --auto-id, --batch-json, --json, < 3s)
# ---------------------------------------------------------------------------


def test_fastpath_new_private_auto_id_single_call_under_3s(tmp_path: Path) -> None:
    repo, _pub_epic, priv_epic = _init_repo_with_private_stream(tmp_path)
    # Seed INB-008 so --auto-id increments to INB-009
    epic_mod.new_card(
        epic_mod.load_epic(priv_epic),
        "INB-008",
        "Existing private card",
        "INB",
        visibility="private",
        scope="Existing scope",
    )

    t0 = time.monotonic()
    proc = subprocess.run(
        [
            sys.executable,
            str(repo / "cns" / "epic.py"),
            "new",
            "--repo",
            str(repo),
            "--private",
            "--auto-id",
            "--title",
            "Follow up with partner",
            "--scope",
            "Draft outreach notes",
            "--acceptance",
            "Notes captured in private stream",
            "--json",
        ],
        capture_output=True,
        text=True,
        timeout=15,
    )
    wall = time.monotonic() - t0
    assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
    budget = 10.0 if os.environ.get("CI") else 3.0
    assert wall < budget, f"Fast-path single card took {wall:.2f}s (expected < {budget:.1f}s)"

    data = json.loads(proc.stdout)
    assert data["ok"] is True
    assert data["rendered"] is True
    assert data["validation"]["ok"] is True
    assert len(data["cards"]) == 1
    card_info = data["cards"][0]
    assert card_info["id"] == "INB-009"
    assert card_info["visibility"] in ("local_private", "private")
    card_path = repo / card_info["path"]
    assert card_path.is_file()
    assert card_path.resolve().parent == (priv_epic / "_cns" / "work").resolve()
    card_txt = card_path.read_text(encoding="utf-8")
    assert "Notes captured in private stream" in card_txt


def test_fastpath_batch_json_5_cards_single_call_under_3s(tmp_path: Path) -> None:
    repo, pub_epic, priv_epic = _init_repo_with_private_stream(tmp_path)
    batch = [
        {"title": f"Batch item {i}", "scope": f"Scope {i}", "acceptance": f"Check {i}"}
        for i in range(1, 6)
    ]

    t0 = time.monotonic()
    proc = subprocess.run(
        [
            sys.executable,
            str(repo / "cns" / "epic.py"),
            "card",
            "--repo",
            str(repo),
            "--private",
            "--auto-id",
            "--batch-json",
            json.dumps(batch),
            "--json",
        ],
        capture_output=True,
        text=True,
        timeout=15,
    )
    wall = time.monotonic() - t0
    assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
    budget = 10.0 if os.environ.get("CI") else 3.0
    assert wall < budget, f"Fast-path 5-card batch took {wall:.2f}s (expected < {budget:.1f}s)"

    data = json.loads(proc.stdout)
    assert data["ok"] is True
    assert data["rendered"] is True
    assert data["validation"]["ok"] is True
    assert len(data["cards"]) == 5
    ids = [c["id"] for c in data["cards"]]
    assert ids == ["INB-001", "INB-002", "INB-003", "INB-004", "INB-005"]
    for c in data["cards"]:
        assert (repo / c["path"]).is_file()
        assert (repo / c["path"]).resolve().is_relative_to(priv_epic.resolve())

    # File-based --batch-json on tracked public epic with --id-prefix S2
    batch_file = tmp_path / "batch.json"
    batch_file.write_text(
        json.dumps([
            {"title": "Track A", "stage": "S2", "scope": "S2 work A", "acceptance": "Done A"},
            {"title": "Track B", "stage": "S2", "depends_on": ["S2-01"], "scope": "S2 work B", "acceptance": "Done B"},
        ]),
        encoding="utf-8",
    )
    proc_pub = subprocess.run(
        [
            sys.executable,
            str(repo / "cns" / "epic.py"),
            "new",
            "--epic",
            str(pub_epic),
            "--auto-id",
            "--batch-json",
            str(batch_file),
            "--json",
        ],
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert proc_pub.returncode == 0, proc_pub.stderr
    pub_data = json.loads(proc_pub.stdout)
    assert [c["id"] for c in pub_data["cards"]] == ["S2-01", "S2-02"]
    assert pub_data["rendered"] is True
    assert pub_data["validation"]["ok"] is True


def test_fastpath_private_fails_closed_when_unignored(tmp_path: Path) -> None:
    repo, _pub_epic, _priv_epic = _init_repo_with_private_stream(
        tmp_path,
        stream_rel="unignored_priv/EPIC_900_INB_INBOX",
        gitignore_private=False,
    )
    proc = subprocess.run(
        [
            sys.executable,
            str(repo / "cns" / "epic.py"),
            "new",
            "--repo",
            str(repo),
            "--private",
            "--auto-id",
            "--title",
            "Should fail closed",
        ],
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert proc.returncode != 0
    assert "gitignore" in proc.stderr.lower() or "privacy" in proc.stderr.lower()


# ---------------------------------------------------------------------------
# 3. epic.py Privacy Seam #4 fixes (OWNER_INBOX, LEDGER/DAG, PRIV-06, CLI)
# ---------------------------------------------------------------------------


def test_seam4_owner_inbox_body_omitted_and_private_cards_excluded_from_tracked_renders(tmp_path: Path) -> None:
    repo, pub_epic, _priv_epic = _init_repo_with_private_stream(tmp_path)
    ep = epic_mod.load_epic(pub_epic)

    epic_mod.new_card(ep, "S1-01", "Public card title", "S1", scope="Public scope", acceptance="Public done")
    # Simulate a private card sitting in the epic before migration
    epic_mod.new_card(
        ep,
        "S1-99",
        "TOP SECRET PRIVATE CARD TITLE",
        "S1",
        scope="Secret",
        acceptance="Secret",
        visibility="public",
    )
    priv_card_path = ep.work / "S1-99.md"
    priv_card_path.write_text(
        priv_card_path.read_text(encoding="utf-8").replace("visibility: public", "visibility: private", 1),
        encoding="utf-8",
    )

    secret_inbox_msg = "CONFIDENTIAL_BOARD_DIRECTIVE_DO_NOT_LEAK_INTO_STATE_MD"
    entry = epic_mod.append_owner_inbox(ep, message=secret_inbox_msg, kind="directive", card_id="S1-01")
    cards, _ = epic_mod.load_cards(ep)

    state_auto = epic_mod.render_state_auto(ep, cards)
    assert "Pending Owner Inbox (1)" in state_auto
    assert entry["id"] in state_auto
    assert secret_inbox_msg not in state_auto

    ledger_md = epic_mod.render_ledger(ep, cards)
    dag_md = epic_mod.render_dag(ep, cards)
    assert "S1-01" in ledger_md and "Public card title" in ledger_md
    assert "S1-99" not in ledger_md and "TOP SECRET PRIVATE CARD TITLE" not in ledger_md
    assert "1 private card(s) omitted" in ledger_md
    assert "S1-01" in dag_md and "Public card title" in dag_md
    assert "S1-99" not in dag_md and "TOP SECRET PRIVATE CARD TITLE" not in dag_md
    assert "1 private card(s) omitted" in dag_md


def test_validate_wires_priv06_and_privacy_cli_subcommands(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    # Raw private IDs are asserted below: pin local (non-CI) mode so CI=true redaction does not apply.
    monkeypatch.delenv("CI", raising=False)
    repo, pub_epic, priv_epic = _init_repo_with_private_stream(tmp_path)
    ep = epic_mod.load_epic(pub_epic)
    epic_mod.new_card(
        ep,
        "S1-01",
        "Public card leaking private ref",
        "S1",
        scope="References private epic EPIC_900_INB",
        acceptance="Done",
    )
    epic_mod.render_epic(ep)

    # Real validate() must detect PRIV-06 without any mock on check_priv06_references
    rep = epic_mod.validate(ep, strict=True)
    assert any("PRIV-06" in err and "EPIC_900_INB" in err for err in rep.errors), rep.errors

    # Private epic card referencing public epic (Private -> Public) must remain valid
    priv_ep = epic_mod.load_epic(priv_epic)
    epic_mod.new_card(
        priv_ep,
        "INB-001",
        "Private companion",
        "INB",
        visibility="private",
        scope="Companion for EPIC_001_PUB",
        acceptance="Done",
    )
    priv_rep = epic_mod.validate(priv_ep, strict=True)
    assert not any("PRIV-06" in err for err in priv_rep.errors), priv_rep.errors

    # Wire privacy posture & exception & audit-public CLI dispatch
    monkeypatch.setattr(
        cns_privacy,
        "resolve_repo_posture",
        lambda repo_root: {"ok": True, "repo_posture": "public", "source": "config"},
        raising=False,
    )
    rc_pos = epic_mod.main(["privacy", "posture", "--repo", str(repo), "--json"])
    assert rc_pos == 0
    assert json.loads(capsys.readouterr().out)["repo_posture"] == "public"

    monkeypatch.setattr(
        cns_privacy,
        "list_privacy_exceptions",
        lambda repo_root, include_expired=False: [{"id": "EXC-01", "rule_code": "PRIV-WARN", "rel_path": "README.md"}],
        raising=False,
    )
    rc_exc = epic_mod.main(["privacy", "exception", "list", "--repo", str(repo), "--json"])
    assert rc_exc == 0
    assert json.loads(capsys.readouterr().out)[0]["id"] == "EXC-01"

    fake_audit_mod = type(sys)("cns_publish_audit")
    setattr(
        fake_audit_mod,
        "run_publish_audit",
        lambda repo_root, max_blobs=None: {
            "ok": True,
            "counts": {"P0": 0, "P1": 0, "P2": 0},
            "report_path": str(repo / ".eos-local" / "publish_audit_test.md"),
        },
    )
    monkeypatch.setitem(sys.modules, "cns_publish_audit", fake_audit_mod)
    rc_aud = epic_mod.main(["audit-public", "--repo", str(repo), "--json"])
    assert rc_aud == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True

    rc_aud_alias = epic_mod.main(["privacy", "audit-publish", "--repo", str(repo), "--json"])
    assert rc_aud_alias == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True


def test_privacy_posture_and_exception_cli_end_to_end(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo, _pub_epic, _priv_epic = _init_repo_with_private_stream(tmp_path)
    readme = repo / "README.md"
    readme.write_text("# Sample Project\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-m", "add README")

    cns_home = tmp_path / "isolated_eos_home"
    monkeypatch.setenv("CNS_HOME", str(cns_home))

    # P0 #6: non-JSON `privacy posture` must render banner without TypeError
    rc_banner = epic_mod.main(["privacy", "posture", "--repo", str(repo)])
    assert rc_banner == 0
    out_banner = capsys.readouterr().out
    assert "SwarmCNS Privacy Posture:" in out_banner

    # P1 #11: `privacy posture --set public` syncs cns_repo_config.yaml AND pins out-of-band
    rc_set = epic_mod.main(["privacy", "posture", "--repo", str(repo), "--set", "public", "--by", "nova"])
    assert rc_set == 0
    out_set = capsys.readouterr().out
    assert "SwarmCNS Privacy Posture: public" in out_set
    assert "Pin: pinned" in out_set

    cfg_doc = cns_yaml_fallback.safe_load((repo / "cns" / "cns_repo_config.yaml").read_text(encoding="utf-8"))
    assert cfg_doc["privacy"]["repo_posture"] == "public"
    pin_status = cns_privacy.verify_repo_privacy_pin(repo)
    assert pin_status["pinned"] is True
    assert pin_status["valid"] is True
    assert pin_status["repo_posture"] == "public"

    # P1 #11: non-TTY `privacy exception add` must fail closed (human-only wall)
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
    rc_nontty = epic_mod.main(
        [
            "privacy",
            "exception",
            "add",
            "--repo",
            str(repo),
            "--path",
            "README.md",
            "--rule",
            "confidential_prose",
            "--reason",
            "Automated agent attempt",
            "--by",
            "agent-bot",
        ]
    )
    assert rc_nontty == 1
    err_nontty = capsys.readouterr().err
    assert "human-only" in err_nontty or "cli_non_tty" in err_nontty
    assert cns_privacy.list_privacy_exceptions(repo) == []

    # Subprocess with stdin=DEVNULL also fails closed
    proc_nontty = subprocess.run(
        [
            sys.executable,
            str(ROOT / "framework" / "epic.py"),
            "privacy",
            "exception",
            "add",
            "--repo",
            str(repo),
            "--path",
            "README.md",
            "--rule",
            "confidential_prose",
            "--reason",
            "Subprocess non-tty attempt",
        ],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        env={**os.environ, "CNS_HOME": str(cns_home)},
        timeout=15,
    )
    assert proc_nontty.returncode == 1
    assert "human-only" in proc_nontty.stderr or "cli_non_tty" in proc_nontty.stderr

    # P1 #11: interactive TTY `privacy exception add` records `--by` as `granted_by`
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    rc_add = epic_mod.main(
        [
            "privacy",
            "exception",
            "add",
            "--repo",
            str(repo),
            "--path",
            "README.md",
            "--rule",
            "confidential_prose",
            "--reason",
            "Reviewed by human maintainer",
            "--by",
            "alice_human",
            "--json",
        ]
    )
    assert rc_add == 0
    exc_rec = json.loads(capsys.readouterr().out)
    assert exc_rec["granted_by"] == "alice_human"
    assert exc_rec["caller_surface"] == "cli_tty"
    exc_id = exc_rec["id"]

    # P0 #6: `privacy exception revoke` revokes without TypeError
    rc_rev = epic_mod.main(["privacy", "exception", "revoke", exc_id, "--repo", str(repo), "--json"])
    assert rc_rev == 0
    rev_payload = json.loads(capsys.readouterr().out)
    assert rev_payload["revoked"] is True
    assert cns_privacy.list_privacy_exceptions(repo) == []

    rc_rev_missing = epic_mod.main(["privacy", "exception", "revoke", "exc_missing", "--repo", str(repo)])
    assert rc_rev_missing == 0
    assert '"revoked": false' in capsys.readouterr().out.lower()


# ---------------------------------------------------------------------------
# 4. Installer packaging, global Python selection, and lean cns-card skill
# ---------------------------------------------------------------------------


def test_installer_packaging_and_global_python_selection(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    install_mod = _load_script("install")
    assert "cns_yaml_fallback.py" in install_mod.REQUIRED_PACKAGED_RUNTIME_ASSETS
    assert (FRAMEWORK_DIR / "cns_yaml_fallback.py").is_file()

    dest = tmp_path / "consumer"
    target = install_mod.install(dest, with_starter=True, modules=["releases"])
    assert (target / "cns_yaml_fallback.py").is_file()

    install_global_mod = _load_script("install_global")
    selected = install_global_mod._select_global_python(None)
    assert selected and Path(selected).exists()

    # Fallback when no candidate imports yaml cleanly
    monkeypatch.setattr(
        install_global_mod.subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args[0], 1, stdout="", stderr="No module named yaml"),
    )
    fallback_py = install_global_mod._select_global_python(None)
    assert fallback_py


def test_lean_eos_card_skill_fast_path() -> None:
    skill_path = ROOT / "plugins" / "antigravity-swarmcns" / "skills" / "cns-card" / "SKILL.md"
    assert skill_path.is_file()
    text = skill_path.read_text(encoding="utf-8")
    assert text.startswith("---\n")
    fm_end = text.find("\n---\n", 4)
    assert fm_end != -1
    fm = cns_yaml_fallback.safe_load(text[4:fm_end])
    assert fm["name"] == "cns-card"
    assert isinstance(fm["description"], str) and fm["description"].strip()
    assert "\n" not in fm["description"].strip()

    body = text[fm_end + 5 :]
    assert "--private" in body
    assert "--auto-id" in body
    assert "--batch-json" in body
    assert "fast plumbing, smart thinking" in body.lower()
    assert "mode 1" in body.lower() and "quick inbox capture" in body.lower()
    assert "mode 2" in body.lower() and "thoughtful scoped card" in body.lower()
    assert "inbox-to-stream promotion enrichment" in body.lower()
    assert "think first" in body.lower() and "bias toward safe action" in body.lower()
    assert "priv-06" in body.lower()
    assert "epic.py dag" not in text
    assert len(text.splitlines()) <= 50


def test_stream_enrichment_policy_and_auto_link_priv06_isolation(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Verify policy-driven idempotent enrichment hints and PRIV-06-safe $0 --auto-link ('see also')."""
    import cns_config

    # 1. Pure policy evaluation: defaults off, creator/stage/entity filters, strict idempotency
    assert cns_config.evaluate_card_enrichment_policy({})["enrichment_needed"] is False

    comp_policy = {
        "enrichment": {
            "mode": "background_agent",
            "trigger_for_creators": ["owner", "user"],
            "trigger_for_stages": ["WCH"],
            "trigger_for_entity_types": ["competitor"],
        }
    }
    hit = cns_config.evaluate_card_enrichment_policy(
        comp_policy,
        created_by="owner",
        stage="WCH",
        entity_type="competitor",
        external_refs=["https://example.org/tool"],
    )
    assert hit["enrichment_needed"] is True
    assert hit["mode"] == "background_agent"
    assert "local_related_links" in hit["steps"]
    assert "web_research_teardown" in hit["steps"]

    # Agent-created card excluded when trigger_for_creators is [owner, user]
    agent_skip = cns_config.evaluate_card_enrichment_policy(
        comp_policy,
        created_by="agent",
        stage="WCH",
        entity_type="competitor",
        external_refs=["https://example.org/tool"],
    )
    assert agent_skip["enrichment_needed"] is False
    assert agent_skip["reason"] == "creator_agent_excluded"

    # Idempotency: skips if already enriched via enriched_at, enrichment_status=done, or existing spec report
    assert (
        cns_config.evaluate_card_enrichment_policy(
            comp_policy,
            created_by="owner",
            stage="WCH",
            entity_type="competitor",
            enriched_at="2026-12-11T05:00:00Z",
        )["enrichment_needed"]
        is False
    )
    assert (
        cns_config.evaluate_card_enrichment_policy(
            comp_policy,
            created_by="owner",
            stage="WCH",
            entity_type="competitor",
            spec=["reports/already-done.md"],
        )["already_enriched"]
        is True
    )
    assert (
        cns_config.evaluate_card_enrichment_policy(
            comp_policy,
            created_by="owner",
            stage="WCH",
            entity_type="competitor",
            no_enrich=True,
        )["reason"]
        == "disabled_by_flag"
    )

    # 2. End-to-end CLI --auto-link + PRIV-06 isolation (public card NEVER links private card)
    repo, pub_epic, priv_epic = _init_repo_with_private_stream(tmp_path)
    pub_ep = epic_mod.load_epic(pub_epic)
    priv_ep = epic_mod.load_epic(priv_epic)
    epic_mod.new_card(
        pub_ep,
        "S1-01",
        "Distributed quantum scheduler architecture",
        "S1",
        scope="Public distributed quantum scheduler benchmark",
        acceptance="Done",
    )
    epic_mod.new_card(
        priv_ep,
        "INB-001",
        "Secret quantum scheduler pricing dossier",
        "INB",
        visibility="private",
        scope="Private quantum scheduler pricing notes",
        acceptance="Done",
    )
    epic_mod.render_epic(pub_ep)
    epic_mod.render_epic(priv_ep)

    rc_pub = epic_mod.main(
        [
            "new",
            "--repo",
            str(repo),
            "--epic",
            str(pub_epic),
            "--auto-id",
            "--stage",
            "S1",
            "--title",
            "Quantum scheduler latency optimization",
            "--scope",
            "Optimize distributed quantum scheduler throughput",
            "--auto-link",
            "--json",
        ]
    )
    assert rc_pub == 0
    pub_out = json.loads(capsys.readouterr().out)
    pub_card = pub_out["cards"][0]
    assert "S1-01" in pub_card["related"]
    assert all("INB-001" not in r and "EPIC_900_INB" not in r for r in pub_card["related"])
    assert pub_card["enrichment_hint"]["mode"] == "off"

    # Private card --auto-link can link private & public matches without violating PRIV-06
    rc_priv = epic_mod.main(
        [
            "new",
            "--repo",
            str(repo),
            "--private",
            "--auto-id",
            "--title",
            "Quantum scheduler competitor pricing follow-up",
            "--scope",
            "Compare quantum scheduler pricing",
            "--auto-link",
            "--enrich",
            "--json",
        ]
    )
    assert rc_priv == 0
    priv_out = json.loads(capsys.readouterr().out)
    priv_card = priv_out["cards"][0]
    assert priv_card["enrichment_hint"]["enrichment_needed"] is True
    assert any("INB-001" in r or "S1-01" in r for r in priv_card["related"])
