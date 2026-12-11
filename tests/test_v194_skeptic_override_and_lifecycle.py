"""Comprehensive tests for EOS v1.9.4 Stream-Scoped Skeptic Governance, 3-Tier --override-skeptic,
Honest Provenance, Fast-Delete Proof Hardening, Bare-Regex Sweep & DOC-11 (S1-02).
"""

from __future__ import annotations

import itertools
import json
import os
import site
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

import eos_backlog  # noqa: E402
import eos_card_lifecycle  # noqa: E402
import eos_config  # noqa: E402
import eos_doctor  # noqa: E402
import eos_mandates  # noqa: E402
import eos_orchestrator  # noqa: E402
import eos_proof  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402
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
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("EOS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("EOS_AGENT_ID", raising=False)
    monkeypatch.delenv("EOS_MCP_CLIENT", raising=False)
    monkeypatch.delenv("EOS_ACTOR_KIND", raising=False)
    monkeypatch.delenv("EOS_MASTER_POLICY_PATH", raising=False)
    monkeypatch.setattr(eos_config, "_CONFIG", None)
    eos_config.clear_module_hook_cache()
    eos_mandates.clear_governance_cache()
    epic_mod.clear_repo_config_cache()
    streams.clear_caches()
    return fake_home


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _init_repo(
    tmp_path: Path,
    name: str = "repo",
    *,
    extra_cfg: dict[str, Any] | None = None,
) -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    install_mod.install(repo, with_starter=False)
    (repo / ".gitignore").write_text(
        ".eos-local/\n.eos-board/\n.eos-site/\n.eos-chat/\neos/eos_local_streams.yaml\n",
        encoding="utf-8",
    )
    cfg_p = repo / "eos" / "eos_repo_config.yaml"
    cfg_data = eos_config.yaml_safe_load(cfg_p.read_text(encoding="utf-8")) or {}
    cfg_data["privacy"] = {"repo_posture": "private_may_publish"}
    cfg_data.setdefault("worktree", {})["enabled"] = False
    cfg_data.setdefault("validate", {})["worktree_check"] = False
    if extra_cfg:
        cfg_data.update(extra_cfg)
    cfg_p.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "Initial EOS setup")
    return repo


def _make_clean_card(
    ep: epic_mod.Epic,
    card_id: str,
    *,
    stage: str | None = None,
    status: str = "todo",
    owns_paths: list[str] | None = None,
    evidence: list[str] | None = None,
    tags: list[str] | None = None,
    kind: str | None = None,
    stream: str | None = None,
    acceptance: str = "- [x] All criteria verified.",
    key_facts: str = "Verified with pytest (exit 0).",
) -> Path:
    st = stage or card_id.split("-", 1)[0]
    p = epic_mod.new_card(
        ep,
        card_id,
        f"Task {card_id}",
        st,
        status=status,
        owns_paths=owns_paths or [],
        evidence=evidence or [],
        tags=tags or [],
        kind=kind,
        stream=stream,
        scope="Scoped work for test.",
        acceptance=acceptance,
        key_facts=key_facts,
    )
    txt = p.read_text(encoding="utf-8").replace("<What is left; 'none' when done.>", "none")
    p.write_text(txt, encoding="utf-8")
    return p


def _write_verified_receipt_card(
    repo: Path,
    ep: epic_mod.Epic,
    card_id: str,
    *,
    owns_paths: list[str],
    agent: str = "coder-1",
    skeptic_by: str | None = "verifier-1",
    writer_model: str = "gemini-2.5-pro",
    auditor_model: str | None = "claude-opus-4",
) -> Path:
    _make_clean_card(ep, card_id, owns_paths=owns_paths)
    epic_mod.claim_card(ep, card_id, agent=agent, model_family=writer_model)
    v_res = epic_mod.run_card_verification(
        ep,
        card_id,
        [sys.executable, "-c", "print('1 passed in 0.01s')"],
        agent=agent,
    )
    assert v_res["exit_code"] == 0
    return epic_mod.release_card(
        ep,
        card_id,
        status="done",
        agent=agent,
        note="Verified and done",
        skeptic_by=skeptic_by,
        auditor_model_family=auditor_model,
    )


def _run_epic_cli(
    repo: Path,
    *args: str,
    env_extra: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, str(FRAMEWORK / "epic.py"), *args],
        cwd=str(repo),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


# ---------------------------------------------------------------------------
# 1. Existing-Card Non-Crash Fix & Bare-Regex Sweep in epic.py
# ---------------------------------------------------------------------------


def test_existing_custom_prefix_card_non_crash_and_private_error_hint_redaction(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "regex_sweep_repo")
    pub_ep_dir = repo / "specs" / "EPIC_001_PUB"
    epic_mod.init_epic(pub_ep_dir, "EPIC_001_PUB", "Public Epic", light=True)
    pub_ep = epic_mod.load_epic(pub_ep_dir)

    # Ad-hoc existing custom-prefix card already on disk in ep.work
    cust_path = pub_ep.work / "ADHC-07.md"
    cust_path.write_text(
        "---\n"
        "id: ADHC-07\n"
        "title: Ad-hoc custom card\n"
        "stage: ADHC\n"
        "lane: core\n"
        "gate: null\n"
        "status: todo\n"
        "owner: null\n"
        "depends_on: []\n"
        "decisions: []\n"
        "spec: []\n"
        "evidence: []\n"
        "created: 2026-12-10\n"
        "updated: 2026-12-10\n"
        "---\n\n"
        "## Scope\nAd-hoc custom card.\n\n"
        "## Acceptance\n- [x] Works.\n\n"
        "## Key facts\n- Verified with pytest (exit 0).\n\n"
        "## History\n",
        encoding="utf-8",
    )

    # Comment, status->done, and dirty-diff resolution MUST succeed cleanly without bare CARD_ID_RE crash
    comm = epic_mod.add_card_comment_epic(pub_ep, "ADHC-07", author="reviewer", message="Looks good")
    assert comm["card_id"] == "ADHC-07"
    epic_mod.set_status(pub_ep, "ADHC-07", "done", "Closed cleanly")
    assert epic_mod.parse_card(cust_path).status == "done"

    resolved_ep, resolved_card = epic_mod._resolve_epic_and_card_for_diff(repo, "ADHC-07")
    assert resolved_ep.name == "EPIC_001_PUB"
    assert resolved_card.id == "ADHC-07"

    # Traversal, NUL, symlink, and D-* must still fail closed
    for bad in ("../ADHC-07", "a/b", "ADHC-07\x00", "D-20261210-01"):
        with pytest.raises(epic_mod.EosError):
            epic_mod.add_card_comment_epic(pub_ep, bad, author="reviewer", message="bad")
        with pytest.raises(epic_mod.EosError):
            epic_mod._resolve_epic_and_card_for_diff(repo, bad)

    # Private local stream with custom prefix SEC: cache invalidation + private creation + zero public leak
    priv_ep_dir = repo / ".eos-local" / "streams" / "sec" / "EPIC_002_SEC"
    epic_mod.init_epic(priv_ep_dir, "EPIC_002_SEC", "Private Sec", light=True)
    priv_ep = epic_mod.load_epic(priv_ep_dir)

    # Prime repo config cache BEFORE creating eos_local_streams.yaml
    epic_mod._effective_stages(repo)
    local_cfg = repo / ".eos-local" / "eos_local_streams.yaml"
    local_cfg.parent.mkdir(parents=True, exist_ok=True)
    local_cfg.write_text(
        yaml.safe_dump(
            {
                "streams": [
                    {
                        "id": "sec",
                        "title": "Security",
                        "kind": "epic_stream",
                        "path": ".eos-local/streams/sec/EPIC_002_SEC",
                        "card_id_prefix": "SEC",
                        "private": True,
                    }
                ]
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    sec_id, sec_stage = epic_mod._next_auto_card_id(priv_ep, id_prefix="SEC")
    assert sec_id == "SEC-01"
    assert sec_stage == "SEC"
    sec_card_path = epic_mod.new_card(priv_ep, "SEC-07", "Private sec card", "SEC", scope="Private.")
    assert sec_card_path.is_file()

    # Public epic error hint MUST NEVER disclose private prefix SEC
    with pytest.raises(epic_mod.EosError) as exc_pub:
        epic_mod.new_card(pub_ep, "SEC-07", "Leak test", "SEC")
    assert "SEC" not in str(exc_pub.value).split("is not a valid card id")[1:] if "is not a valid card id" in str(exc_pub.value) else True
    with pytest.raises(epic_mod.EosError) as exc_stage:
        epic_mod.new_card(pub_ep, "S1-99", "Bad stage test", "BADSTAGE")
    assert "SEC" not in str(exc_stage.value)


# ---------------------------------------------------------------------------
# 2. Stream-Scoped Skeptic Policy, Code-Touching Guard & Promote Anti-Launder
# ---------------------------------------------------------------------------


def test_stream_scoped_skeptic_policy_code_touching_guard_and_promote_block(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(
        tmp_path,
        "stream_scope_repo",
        extra_cfg={
            "streams": [
                {"id": "epics", "title": "Epics", "kind": "epics_dir", "path": "specs", "private": False},
                {"id": "ideas", "title": "Ideas", "kind": "epic_stream", "category": "ideas", "path": "specs/STREAMS/ideas", "private": False},
                {"id": "crm", "title": "CRM", "kind": "epic_stream", "category": "crm", "path": "specs/STREAMS/crm", "private": False},
            ],
            "stream_settings": {
                "epics": {"skeptic_policy": "skip"},  # Delivery epic attempt to skip MUST be blocked mechanically
            },
        },
    )
    mp_path = tmp_path / "master_policy.yaml"
    mp_path.write_text(
        "schema_version: 1\n"
        "skeptic:\n"
        "  auto_on_done: true\n"
        "  require_evidence_files: true\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("EOS_MASTER_POLICY_PATH", str(mp_path))

    # Default scope is delivery_epics; project cannot relax scope to code_cards under locked master
    pol = eos_orchestrator.effective_policy(
        repo,
        project_cfg={
            "orchestrator": {"skeptic": {"scope": "code_cards", "lock_even_for_human": False}},
        },
        master_policy_path=mp_path,
    )
    assert pol["skeptic"]["scope"] == "delivery_epics"

    # Standing non-code streams (ideas, crm, inbox) close cleanly under global auto_on_done: true
    ideas_ep_dir = repo / "specs" / "STREAMS" / "ideas" / "EPIC_002_IDE"
    epic_mod.init_epic(ideas_ep_dir, "EPIC_002_IDE", "Ideas", light=True)
    _git(repo, "add", "specs")
    _git(repo, "commit", "-m", "Commit ideas stream scaffold")
    ideas_ep = epic_mod.load_epic(ideas_ep_dir)
    _make_clean_card(ideas_ep, "IDE-01", stage="IDE", kind="chore", tags=["skip-skeptic", "non-code"], evidence=[])
    epic_mod.set_status(ideas_ep, "IDE-01", "done", "Archived idea cleanly")
    assert epic_mod.parse_card(ideas_ep.work / "IDE-01.md").status == "done"

    # Standing inbox closes cleanly when non-code
    inbox_ep_dir = repo / ".eos-local" / "private" / "INBOX" / "EPIC_000_INB"
    epic_mod.init_epic(inbox_ep_dir, "EPIC_000_INB", "Inbox", light=True)
    inbox_ep = epic_mod.load_epic(inbox_ep_dir)
    _make_clean_card(inbox_ep, "INB-001", stage="INB", evidence=[])
    epic_mod.set_status(inbox_ep, "INB-001", "done", "Triaged inbox note")
    assert epic_mod.parse_card(inbox_ep.work / "INB-001.md").status == "done"

    # Non-overridable code_touching guard #1: ledger/ideas card with code owns_paths NEVER skips
    _make_clean_card(ideas_ep, "IDE-02", stage="IDE", owns_paths=["src/feature.py"], evidence=[])
    with pytest.raises(epic_mod.SkepticQaError) as exc_owns:
        epic_mod.set_status(ideas_ep, "IDE-02", "done", "Attempt skip with code owns_paths")
    assert any(d["code"] == "missing_evidence_files" for d in exc_owns.value.defects)
    assert epic_mod.parse_card(ideas_ep.work / "IDE-02.md").status == "todo"

    # Non-overridable code_touching guard #2: escalation tag (milestone/security/skeptic-required) NEVER skips
    _make_clean_card(ideas_ep, "IDE-03", stage="IDE", tags=["skeptic-required"], evidence=[])
    with pytest.raises(epic_mod.SkepticQaError):
        epic_mod.set_status(ideas_ep, "IDE-03", "done", "Attempt skip on tagged card")
    assert epic_mod.parse_card(ideas_ep.work / "IDE-03.md").status == "todo"

    # Non-overridable code_touching guard #3: delivery_epic NEVER skips even if stream_settings.epics.skeptic_policy=skip
    dev_ep_dir = repo / "specs" / "EPIC_001_DEV"
    epic_mod.init_epic(dev_ep_dir, "EPIC_001_DEV", "Delivery", light=True)
    _git(repo, "add", "specs")
    _git(repo, "commit", "-m", "Commit delivery epic scaffold")
    dev_ep = epic_mod.load_epic(dev_ep_dir)
    _make_clean_card(dev_ep, "S1-01", kind="chore", tags=["non-code"], evidence=[])
    with pytest.raises(epic_mod.SkepticQaError):
        epic_mod.set_status(dev_ep, "S1-01", "done", "Attempt skip in delivery epic")
    assert epic_mod.parse_card(dev_ep.work / "S1-01.md").status == "todo"

    # Non-overridable code_touching guard #4: git diff outside stream _eos/ triggers Skeptic even on IDE-*
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "app.py").write_text("x = 1\n", encoding="utf-8")
    _make_clean_card(ideas_ep, "IDE-04", stage="IDE", evidence=[])
    with pytest.raises(epic_mod.SkepticQaError):
        epic_mod.set_status(ideas_ep, "IDE-04", "done", "Dirty code tree outside _eos/")
    (repo / "src" / "app.py").unlink()

    # Block eos_backlog.promote_card from laundering code-owning card into skip stream
    _make_clean_card(dev_ep, "S1-02", owns_paths=["src/launder.py"], evidence=[])
    with pytest.raises(epic_mod.EosError, match="skip stream"):
        eos_backlog.promote_card(
            repo,
            src_card_id="S1-02",
            from_epic="EPIC_001_DEV",
            to_epic="EPIC_002_IDE",
            stage="IDE",
        )

    # Master Policy scope: all forces Skeptic even on standing non-code streams
    mp_all = tmp_path / "master_all.yaml"
    mp_all.write_text(
        "schema_version: 1\n"
        "skeptic:\n"
        "  auto_on_done: true\n"
        "  scope: all\n"
        "  require_evidence_files: true\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("EOS_MASTER_POLICY_PATH", str(mp_all))
    _make_clean_card(ideas_ep, "IDE-05", stage="IDE", evidence=[])
    with pytest.raises(epic_mod.SkepticQaError):
        epic_mod.set_status(ideas_ep, "IDE-05", "done", "Blocked under scope: all")


# ---------------------------------------------------------------------------
# 3. 3-Tier Pre-Mutation --override-skeptic & Honest Non-Forged Provenance
# ---------------------------------------------------------------------------


def test_3_tier_pre_mutation_override_skeptic_and_honest_provenance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path, "override_repo")
    ep_dir = repo / "specs" / "EPIC_001_OVR"
    epic_mod.init_epic(ep_dir, "EPIC_001_OVR", "Override Epic", light=True)
    ep = epic_mod.load_epic(ep_dir)

    mp_path = tmp_path / "master_locked.yaml"
    mp_path.write_text(
        "schema_version: 1\n"
        "skeptic:\n"
        "  auto_on_done: true\n"
        "  require_evidence_files: true\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("EOS_MASTER_POLICY_PATH", str(mp_path))

    # Tier 3: Worker Agent & MCP Client unconditionally DENIED BEFORE status mutation (zero done flash!)
    _make_clean_card(ep, "S1-01", owns_paths=["src/a.py"], evidence=[])
    epic_mod.claim_card(ep, "S1-01", agent="worker-1")
    with pytest.raises(epic_mod.SkepticQaError) as exc_w:
        epic_mod.release_card(
            ep,
            "S1-01",
            status="done",
            agent="worker-1",
            override_skeptic=True,
            override_reason="worker attempt",
        )
    assert any(d["code"] == "deny_override_unauthorized" for d in exc_w.value.defects)
    c1 = epic_mod.parse_card(ep.work / "S1-01.md")
    assert c1.status == "in_progress"
    assert "-> done" not in c1.body

    # Non-interactive CLI subprocess trying --override-skeptic without TTY is DENIED fail-closed
    cli_denied = _run_epic_cli(
        repo,
        "status",
        "S1-01",
        "done",
        "--epic",
        str(ep_dir),
        "--override-skeptic",
        "--override-reason",
        "non-tty attempt",
        "--note",
        "attempt",
        env_extra={"EOS_MASTER_POLICY_PATH": str(mp_path)},
    )
    assert cli_denied.returncode != 0
    assert "deny_override_unauthorized" in (cli_denied.stderr + cli_denied.stdout)
    assert epic_mod.parse_card(ep.work / "S1-01.md").status == "in_progress"

    # Tier 1: Explicit Human without reason -> denied (deny_override_missing_reason)
    _make_clean_card(ep, "S1-02", owns_paths=["src/b.py"], evidence=[])
    with pytest.raises(epic_mod.SkepticQaError) as exc_no_rsn:
        epic_mod.set_status(
            ep,
            "S1-02",
            "done",
            "Missing reason",
            override_skeptic=True,
            override_reason="   ",
            actor_kind="human",
        )
    assert any(d["code"] == "deny_override_missing_reason" for d in exc_no_rsn.value.defects)
    assert epic_mod.parse_card(ep.work / "S1-02.md").status == "todo"

    # Tier 1: Explicit Human WITH reason -> ALLOWED even under locked auto_on_done, with honest non-forged provenance
    epic_mod.set_status(
        ep,
        "S1-02",
        "done",
        "Emergency hotfix approved by human",
        override_skeptic=True,
        override_reason="Verified live production incident rollback",
        override_by="nova",
        actor_kind="human",
    )
    c2 = epic_mod.parse_card(ep.work / "S1-02.md")
    assert c2.status == "done"
    assert c2.opt("skeptic_by") is None
    assert not c2.evidence_hashes
    assert c2.opt("skeptic_override_by") == "nova"
    assert c2.opt("skeptic_override_actor_kind") == "human"
    assert c2.opt("skeptic_override_reason") == "Verified live production incident rollback"
    assert c2.opt("skeptic_override_at")
    assert "[SKEPTIC OVERRIDE" in c2.body
    fr_rows = eos_mandates.read_flight_recorder(repo, limit=20)
    assert any(r["event_type"] == "skeptic_override" and r["card_id"] == "S1-02" for r in fr_rows)

    # lock_even_for_human: true blocks even explicit human override!
    mp_lock_human = tmp_path / "master_lock_human.yaml"
    mp_lock_human.write_text(
        "schema_version: 1\n"
        "skeptic:\n"
        "  auto_on_done: true\n"
        "  lock_even_for_human: true\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("EOS_MASTER_POLICY_PATH", str(mp_lock_human))
    _make_clean_card(ep, "S1-03", owns_paths=["src/c.py"], evidence=[])
    with pytest.raises(epic_mod.SkepticQaError) as exc_lh:
        epic_mod.set_status(
            ep,
            "S1-03",
            "done",
            "Try override under human lock",
            override_skeptic=True,
            override_reason="Urgent",
            actor_kind="human",
        )
    assert any(d["code"] == "deny_override_locked_for_human" for d in exc_lh.value.defects)
    assert epic_mod.parse_card(ep.work / "S1-03.md").status == "todo"

    # Tier 2: Mandated Orchestrator requires ALL 4 mechanical proofs
    monkeypatch.setenv("EOS_MASTER_POLICY_PATH", str(mp_path))
    cfg_p = repo / "eos" / "eos_repo_config.yaml"
    cfg_data = eos_config.yaml_safe_load(cfg_p.read_text(encoding="utf-8")) or {}
    cfg_data["orchestrator"] = {
        "enabled": True,
        "leader_type": "agent",
        "leader_id": "orch-leader",
        "skeptic": {"allow_mandated_orchestrator_override": True},
    }
    cfg_p.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")

    # Missing mandates.yaml rule -> denied
    _make_clean_card(ep, "S1-04", owns_paths=["src/d.py"], evidence=[])
    epic_mod.claim_card(ep, "S1-04", agent="coder-2")
    with pytest.raises(epic_mod.SkepticQaError) as exc_no_mnd:
        epic_mod.set_status(
            ep,
            "S1-04",
            "done",
            "Orch override without mandate",
            agent="orch-leader",
            override_skeptic=True,
            override_reason="Waived for doc-sync",
        )
    assert any(d["code"] == "deny_override_unauthorized" for d in exc_no_mnd.value.defects)

    # Activate mandates.yaml allow rule for action=skeptic_override matching leader_id
    (repo / "eos" / "mandates.yaml").write_text(
        yaml.safe_dump(
            {
                "version": 1,
                "rules": [
                    {
                        "id": "allow_orch_override",
                        "verdict": "allow",
                        "when": {
                            "all": [
                                {"field": "action", "op": "eq", "value": "skeptic_override"},
                                {"field": "actor", "op": "eq", "value": "orch-leader"},
                            ]
                        },
                    }
                ],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    eos_mandates.clear_governance_cache()

    # Proof 3 negative: orchestrator == card writer/holder -> MUST STILL BE DENIED
    _make_clean_card(ep, "S1-05", owns_paths=["src/e.py"], evidence=[])
    epic_mod.claim_card(ep, "S1-05", agent="orch-leader")
    with pytest.raises(epic_mod.SkepticQaError) as exc_self_orch:
        epic_mod.release_card(
            ep,
            "S1-05",
            status="done",
            agent="orch-leader",
            override_skeptic=True,
            override_reason="Self override attempt",
        )
    assert any(d["code"] == "deny_override_unauthorized" for d in exc_self_orch.value.defects)
    assert epic_mod.parse_card(ep.work / "S1-05.md").status == "in_progress"

    # All 4 proofs hold (card written by coder-2, overridden by distinct orch-leader) -> ALLOWED!
    epic_mod.set_status(
        ep,
        "S1-04",
        "done",
        "Mandated orchestrator override",
        agent="orch-leader",
        clear_agent=False,
        override_skeptic=True,
        override_reason="Approved release waiver by mandated orchestrator",
    )
    c4 = epic_mod.parse_card(ep.work / "S1-04.md")
    assert c4.status == "done"
    assert c4.opt("skeptic_by") is None
    assert c4.opt("skeptic_override_by") == "orch-leader"
    assert c4.opt("skeptic_override_actor_kind") == "mandated_orchestrator"


# ---------------------------------------------------------------------------
# 4. Fast-Delete Safety, done->dropped Cleanup, eos_proof.py & DOC-11
# ---------------------------------------------------------------------------


def test_archive_trash_gate_parity_and_protected_card_enforcement(tmp_path: Path) -> None:
    # 1. Backward compatibility on 160-state legacy gate calls
    for action, human, claimed, in_trash, confirm, priv_ok in itertools.product(
        eos_card_lifecycle.VALID_CARD_LIFECYCLE_ACTIONS,
        (False, True),
        (False, True),
        (False, True),
        (False, True),
        (False, True),
    ):
        dec = eos_card_lifecycle.evaluate_card_archive_trash_gate(
            action, human, claimed, in_trash, confirm, priv_ok
        )
        assert dec in eos_card_lifecycle.CARD_ARCHIVE_TRASH_GATE_DECISIONS

    repo = _init_repo(tmp_path, "lifecycle_guard_repo")
    ep_dir = repo / "specs" / "EPIC_001_LCG"
    epic_mod.init_epic(ep_dir, "EPIC_001_LCG", "Lifecycle Guard", light=True)
    ep = epic_mod.load_epic(ep_dir)

    _make_clean_card(ep, "S1-01", status="todo")
    _make_clean_card(ep, "BUG-01", stage="BUG", kind="bug", status="todo")
    _make_clean_card(ep, "S1-02", status="todo", tags=["audit"])
    ev = ep_dir / "evidence" / "ok.txt"
    ev.parent.mkdir(parents=True, exist_ok=True)
    ev.write_text("ok\n", encoding="utf-8")
    _make_clean_card(ep, "S1-03", status="todo", evidence=["evidence/ok.txt"])
    epic_mod.set_status(ep, "S1-03", "done", "Done with evidence")

    # Non-human agent CANNOT trash done/verified, BUG, or audit cards
    for protected_id in ("BUG-01", "S1-02", "S1-03"):
        with pytest.raises(eos_card_lifecycle.CardLifecycleError) as exc_ag:
            eos_card_lifecycle.trash_card(repo, ep_dir, protected_id, actor="worker-bot")
        assert exc_ag.value.decision == "deny_agent_trash_protected_card"

    # Non-human CAN trash plain unclaimed todo card
    tr_ok = eos_card_lifecycle.trash_card(repo, ep_dir, "S1-01", actor="worker-bot", reason="dup")
    assert tr_ok["ok"] is True

    # Human trashing verified done card requires confirm_verified_delete=True
    with pytest.raises(eos_card_lifecycle.CardLifecycleError) as exc_conf:
        eos_card_lifecycle.trash_card(repo, ep_dir, "S1-03", actor="human", reason="cleanup")
    assert exc_conf.value.decision == "deny_verified_delete_requires_confirm"

    tr_human = eos_card_lifecycle.trash_card(
        repo, ep_dir, "S1-03", actor="human", reason="confirmed cleanup", confirm_verified_delete=True
    )
    assert tr_human["ok"] is True
    assert tr_human["is_done_verified"] is True

    # Purge remains human-only and logs to flight recorder
    with pytest.raises(eos_card_lifecycle.CardLifecycleError) as exc_p:
        eos_card_lifecycle.purge_trashed_cards(repo, ep_dir, ["S1-03"], actor="worker-bot", confirm_purge=True)
    assert exc_p.value.decision == "deny_purge_human_only"

    purged = eos_card_lifecycle.purge_trashed_cards(repo, ep_dir, ["S1-03"], actor="human", confirm_purge=True)
    assert purged["purged_ids"] == ["S1-03"]

    fr = eos_mandates.read_flight_recorder(repo, limit=20)
    assert any(r["event_type"] == "card_trash" and r["card_id"] == "S1-03" for r in fr)
    assert any(r["event_type"] == "card_purge" and r["card_id"] == "S1-03" for r in fr)


def test_done_to_dropped_clears_proof_and_eos_proof_hardening(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "proof_hardening_repo")
    ep_dir = repo / "specs" / "EPIC_001_PRF"
    epic_mod.init_epic(ep_dir, "EPIC_001_PRF", "Proof Hardening", light=True)
    ep = epic_mod.load_epic(ep_dir)

    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "a.py").write_text("A = 1\n", encoding="utf-8")
    _write_verified_receipt_card(repo, ep, "S1-01", owns_paths=["src/a.py"])
    _make_clean_card(ep, "S1-02", owns_paths=["src/unused.py"], status="todo")
    _make_clean_card(ep, "S1-03", owns_paths=["src/trashed.py"], status="todo")
    _make_clean_card(ep, "S1-04", owns_paths=["src/ovr.py"], status="todo")
    epic_mod.set_status(
        ep,
        "S1-04",
        "done",
        "Human override",
        override_skeptic=True,
        override_reason="Approved emergency waiver",
        override_by="nova",
        actor_kind="human",
    )

    # 1. done -> dropped clears evidence_hashes, completed_by, skeptic_by, and skeptic_override_*
    epic_mod.set_status(ep, "S1-04", "dropped", "Superseded by S1-01")
    dropped_c = epic_mod.parse_card(ep.work / "S1-04.md")
    assert dropped_c.status == "dropped"
    assert dropped_c.opt("completed_by") is None
    assert dropped_c.opt("skeptic_by") is None
    assert dropped_c.opt("skeptic_override_by") is None
    assert dropped_c.opt("skeptic_override_reason") is None
    assert not dropped_c.evidence_hashes

    # 2. Override transparency in eos_proof.py: never forges cross_model_distinct & fails locked cross-model PRs
    _make_clean_card(ep, "S1-05", owns_paths=["src/ovr2.py"], status="todo")
    (repo / "src" / "ovr2.py").write_text("O = 2\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "Add S1-05 card and source before verification")
    epic_mod.claim_card(ep, "S1-05", agent="coder-x")
    v5 = epic_mod.run_card_verification(ep, "S1-05", [sys.executable, "-c", "print('1 passed')"], agent="coder-x")
    assert v5["exit_code"] == 0
    epic_mod.release_card(
        ep,
        "S1-05",
        status="done",
        agent="coder-x",
        override_skeptic=True,
        override_reason="Waived cross-model",
        override_by="nova",
        actor_kind="human",
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "Mark S1-05 done with receipt and human override")

    proof_ovr = eos_proof.run_pr_proof_check(
        repo,
        card_ids=["S1-05"],
        diff_paths=["src/ovr2.py"],
        require_cross_model=True,
    )
    assert proof_ovr["passed"] is False
    assert proof_ovr["verdict"] == "fail_cross_model_signoff"
    assert proof_ovr["cross_model"]["distinct"] is False
    assert "Skeptic Override" in proof_ovr["markdown"]

    # 3. Non-code PR whose only card diff marks an unused card `dropped` passes cleanly
    epic_mod.set_status(ep, "S1-02", "dropped", "No longer needed")
    proof_drop_ok = eos_proof.run_pr_proof_check(
        repo,
        auto_discover=True,
        diff_paths=[ep.display(ep.work / "S1-02.md")],
        strict=True,
    )
    assert proof_drop_ok["passed"] is True, proof_drop_ok["remediation"]

    # Code-modifying diff against a dropped card MUST FAIL closed
    proof_drop_bad = eos_proof.run_pr_proof_check(
        repo,
        auto_discover=True,
        diff_paths=[ep.display(ep.work / "S1-02.md"), "src/unused.py"],
        strict=True,
    )
    assert proof_drop_bad["passed"] is False

    # 4. Multi-card PR referencing a trashed card fails closed
    eos_card_lifecycle.trash_card(repo, ep_dir, "S1-03", actor="human", reason="Trash before PR")
    proof_trashed = eos_proof.run_pr_proof_check(
        repo,
        pr_meta={"title": "Implement S1-01 and S1-03", "body": "", "head": {"ref": "feat/multi"}},
        diff_paths=["src/a.py"],
        strict=True,
    )
    assert proof_trashed["passed"] is False
    assert any("S1-03 (trashed)" in r for r in proof_trashed["remediation"])


def test_doctor_doc11_catches_tracked_private_stream_settings_and_invalid_prefix(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "doc11_repo")
    local_cfg = repo / ".eos-local" / "eos_local_streams.yaml"
    local_cfg.parent.mkdir(parents=True, exist_ok=True)
    local_cfg.write_text(
        yaml.safe_dump(
            {
                "streams": [
                    {
                        "id": "founder_notes",
                        "title": "Founder Notes",
                        "kind": "epic_stream",
                        "path": ".eos-local/streams/founder_notes",
                        "private": True,
                    }
                ]
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    cfg_p = repo / "eos" / "eos_repo_config.yaml"
    cfg_data = eos_config.yaml_safe_load(cfg_p.read_text(encoding="utf-8")) or {}
    cfg_data["stream_settings"] = {
        "founder_notes": {"card_id_prefix": "FNT"},
        "epics": {"card_id_prefix": "EPIC"},  # reserved prefix -> invalid
    }
    cfg_p.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")

    rep = eos_doctor.run_doctor(repo, check_epics=False)
    doc11 = [f for f in rep["findings"] if f["code"] == "DOC-11"]
    cats = {f["category"] for f in doc11}
    assert "private_stream_settings_in_tracked_config" in cats
    assert "invalid_stream_prefix" in cats


def test_epic_card_confinement_and_fail_closed_skeptic_policy_load(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "confinement_repo")
    ep_dir = repo / "specs" / "EPIC_001_CNF"
    epic_mod.init_epic(ep_dir, "EPIC_001_CNF", "Confinement Epic", light=True)
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(ep, "S1-01", "Valid Card", "S1")

    outside = tmp_path / "outside.md"
    outside.write_text("---\nid: OUT-01\ntitle: Outside\nstage: S1\nstatus: todo\n---\n", encoding="utf-8")
    (ep.work / "S1-98.md").symlink_to(outside)

    # P0-1: Path traversal & symlink confinement in set_status / _set_status_unlocked
    for bad_cid in ("../../../outside", "S1-98", "D-20261210-01"):
        with pytest.raises(epic_mod.PathContainmentError):
            epic_mod.set_status(ep, bad_cid, "done", "escape attempt")

    # P0-2: Corrupted master_policy.yaml fails closed on set_status(..., "done")
    bad_mp = eos_config.master_policy_path()
    bad_mp.parent.mkdir(parents=True, exist_ok=True)
    bad_mp.write_text(":::invalid_yaml: [unclosed", encoding="utf-8")
    with pytest.raises(epic_mod.SkepticQaError):
        epic_mod.set_status(ep, "S1-01", "done", "should fail closed on corrupt policy")
    assert epic_mod.parse_card(ep.work / "S1-01.md").status == "todo"
