"""Tests for EOS v1.9.0 Two-Tier Firewall (PRIV-05), Zero-False-Positive Privacy,
Cloudflare Worker HMAC/replay/SPF-DKIM-DMARC, Zero-PII Ship-to-Notify,
$0 Recall Draft Reply, and Git-Base acceptance_sha256 / Constitutional PR Proof Guards.
"""

from __future__ import annotations

import hashlib
import hmac
import importlib.util
import json
import os
import stat
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
FRAMEWORK_DIR = REPO_ROOT / "framework"
if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))

import cns_config  # noqa: E402
import cns_intake  # noqa: E402
import cns_mandates  # noqa: E402
import cns_privacy  # noqa: E402
import cns_proof  # noqa: E402
import cns_recall  # noqa: E402
import cns_security  # noqa: E402


def _load_epic_mod() -> Any:
    import epic  # noqa: E402

    return epic


def _load_install_mod() -> Any:
    spec = importlib.util.spec_from_file_location(
        "cns_install_for_inb008",
        REPO_ROOT / "scripts" / "install.py",
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["cns_install_for_inb008"] = mod
    spec.loader.exec_module(mod)
    return mod


epic_mod = _load_epic_mod()
install_mod = _load_install_mod()


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=False,
    )
    if check and proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr or proc.stdout}")
    return proc


def _init_git_repo(repo: Path) -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / ".gitignore").write_text(
        ".eos-local/\n.eos-board/\n.eos-site/\n**/.eos.lock\n__pycache__/\n*.py[cod]\n",
        encoding="utf-8",
    )
    install_mod.install(repo)
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "initial commit")
    return repo


def _sign_cf_envelope(
    payload_bytes: bytes,
    *,
    secret: str,
    ts: int,
    nonce: str,
) -> str:
    msg = f"{ts}.{nonce}.".encode("utf-8") + payload_bytes
    digest = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


# ---------------------------------------------------------------------------
# 1. Zero-False-Positive Privacy Defaults & Monotonic Master Policy Clamping
# ---------------------------------------------------------------------------


def test_zero_false_positive_privacy_defaults_and_department_scoping(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path / "priv_repo")
    policy = cns_privacy.load_privacy_policy(repo)

    assert "crm" in cns_privacy.DEFAULT_FORCE_PRIVATE_CATEGORIES
    assert "salesforce" in cns_privacy.DEFAULT_FORCE_PRIVATE_TAGS
    assert cns_privacy.SCOPED_PRIVATE_DEPARTMENTS == frozenset({"ops", "support", "crisis"})

    # Normal OSS cards tagged [support], [ops], or [crisis] MUST NOT be hijacked into private mode.
    for benign_tag in ("support", "ops", "crisis"):
        oss_card = {
            "id": "S1-01",
            "title": f"Fix {benign_tag} CLI formatting",
            "tags": [benign_tag, "cli"],
            "visibility": "public",
        }
        matched = cns_privacy.card_matches_private_policy(card_meta=oss_card, policy=policy)
        assert matched is False, f"False positive on tag {benign_tag!r}"
        gate = cns_privacy.evaluate_card_privacy_gate(
            matched,
            False,
            False,
            True,
            bool(policy.get("auto_redirect_enabled", False)),
        )
        assert gate == "allow_tracked"

    # Explicit private department, private_email source_visibility, or unconditional CRM/security tags ARE private.
    pub_ep = repo / "specs" / "EPIC_001_TST"
    epic_mod.init_epic(pub_ep, "EPIC_001_TST", "Public Test Epic", light=True)
    for label, priv_card in (
        ("department_support", {"id": "S1-02", "department": "support", "visibility": "public"}),
        ("department_ops", {"id": "S1-03", "department": "ops", "visibility": "public"}),
        ("department_crisis", {"id": "S1-04", "department": "crisis", "visibility": "public"}),
        ("source_private_email", {"id": "S1-05", "source_visibility": "private_email", "visibility": "public"}),
        ("tag_crm", {"id": "S1-06", "tags": ["crm"], "visibility": "public"}),
        ("tag_salesforce", {"id": "S1-07", "tags": ["salesforce"], "visibility": "public"}),
        ("tag_security_disclosure", {"id": "S1-08", "tags": ["security-disclosure"], "visibility": "public"}),
    ):
        matched = cns_privacy.card_matches_private_policy(card_meta=priv_card, policy=policy)
        assert matched is True, f"Expected private policy match for {label}"
        with pytest.raises(cns_privacy.PrivacyPolicyError):
            cns_privacy.enforce_card_write_privacy(
                repo,
                epic_root=pub_ep,
                card_id=str(priv_card["id"]),
                visibility="public",
                department=priv_card.get("department"),
                source_visibility=priv_card.get("source_visibility"),
                tags=priv_card.get("tags"),
            )


def test_master_policy_clamps_privacy_monotonically(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _init_git_repo(tmp_path / "master_clamp_repo")
    fake_home = tmp_path / "fake_home"
    (fake_home / ".eos").mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)

    # Repo tries to disable built-in privacy categories; built-ins + master policy remain enforced.
    (repo / "cns_repo_config.yaml").write_text(
        yaml.safe_dump(
            {
                "privacy": {
                    "force_private_categories": [],
                    "force_private_tags": [],
                }
            }
        ),
        encoding="utf-8",
    )
    (fake_home / ".eos" / "master_policy.yaml").write_text(
        yaml.safe_dump(
            {
                "schema_version": 1,
                "privacy": {
                    "force_private_categories": ["crm", "custom_vip_tier"],
                    "force_private_tags": ["partner-nda"],
                    "private_departments": ["executive-comms"],
                },
            }
        ),
        encoding="utf-8",
    )
    pol = cns_privacy.load_privacy_policy(repo)
    assert "crm" in pol["builtin_force_private_categories"]
    assert "crm" in pol["force_private_categories"]
    assert "custom_vip_tier" in pol["force_private_categories"]
    assert "partner-nda" in pol["force_private_tags"]
    assert "executive-comms" in pol["private_departments"]
    assert cns_privacy.card_matches_private_policy(card_meta={"tags": ["crm"]}, policy=pol) is True
    assert cns_privacy.card_matches_private_policy(card_meta={"tags": ["partner-nda"]}, policy=pol) is True
    assert cns_privacy.card_matches_private_policy(card_meta={"department": "executive-comms"}, policy=pol) is True


# ---------------------------------------------------------------------------
# 2. PRIV-05 Tracked PII / Private-Policy Detection, Hooks & SRE Templates
# ---------------------------------------------------------------------------


def test_priv05_detects_tracked_pii_and_private_policies_and_hooks(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path / "priv05_repo")
    ep_dir = repo / "specs" / "EPIC_001_PUB"
    epic_mod.init_epic(ep_dir, "EPIC_001_PUB", "Public Engineering Epic", light=True)

    # Track a public card illegally carrying private_email source_visibility and sender_email PII.
    bad_card = ep_dir / "_eos" / "work" / "S1-09.md"
    bad_card.parent.mkdir(parents=True, exist_ok=True)
    bad_card.write_text(
        "---\n"
        "id: S1-09\n"
        'title: "Bug report"\n'
        "stage: S1\n"
        "status: todo\n"
        "visibility: public\n"
        "source_visibility: private_email\n"
        "sender_email: alice@example.com\n"
        "reply_to: alice@example.com\n"
        "---\n\n# Bug report\n",
        encoding="utf-8",
    )
    _git(repo, "add", str(bad_card.relative_to(repo)))

    report = cns_privacy.check_privacy(repo, strict=True)
    rules = {f["code"] for f in report["findings"]}
    assert "PRIV-05" in rules
    assert any("sender_email" in f["reason"] or "private_email" in f["reason"] for f in report["findings"] if f["code"] == "PRIV-05")

    # Install hooks and verify both pre-commit and pre-push advertise PRIV-01..PRIV-05.
    hook_res = cns_privacy.install_privacy_hooks(repo, pre_commit=True, pre_push=True)
    assert hook_res["ok"] is True
    for name in ("pre-commit", "pre-push"):
        hook_txt = (repo / ".git" / "hooks" / name).read_text(encoding="utf-8")
        assert "PRIV-01..PRIV-05" in hook_txt

    # Clean up card PII, then test private_department: true & tracked .eos-local/private/policies/ detection.
    bad_card.write_text(
        "---\n"
        "id: S1-09\n"
        'title: "Department card"\n'
        "stage: S1\n"
        "status: todo\n"
        "visibility: public\n"
        "private_department: true\n"
        "---\n\n# Department card\n",
        encoding="utf-8",
    )
    _git(repo, "add", str(bad_card.relative_to(repo)))
    priv_pol = repo / ".eos-local" / "private" / "policies" / "crm.yaml"
    priv_pol.parent.mkdir(parents=True, exist_ok=True)
    priv_pol.write_text("private_department: true\n", encoding="utf-8")
    _git(repo, "add", "-f", str(priv_pol.relative_to(repo)))

    report2 = cns_privacy.check_privacy(repo, strict=True)
    priv05_msgs = [f["reason"] for f in report2["findings"] if f["code"] == "PRIV-05"]
    assert any("private_department: true" in m for m in priv05_msgs)
    assert any(".eos-local/private/policies/" in m for m in priv05_msgs)


def test_sre_and_security_templates_align_with_priv05_zero_false_positives() -> None:
    sre_tpl = yaml.safe_load(
        (REPO_ROOT / "framework" / "cns_templates" / "cards" / "sre-ops-round.yaml").read_text(encoding="utf-8")
    )
    sec_tpl = yaml.safe_load(
        (REPO_ROOT / "framework" / "cns_templates" / "cards" / "security-audit-sweep.yaml").read_text(encoding="utf-8")
    )
    bp_tpl = yaml.safe_load(
        (REPO_ROOT / "framework" / "cns_templates" / "blueprints" / "incident-postmortem-loop.yaml").read_text(encoding="utf-8")
    )

    assert sre_tpl["department"] == "sre-operations"
    assert sec_tpl["department"] == "security-appsec"
    assert bp_tpl["department"] == "sre-operations"
    repo_pol = cns_privacy.load_privacy_policy(REPO_ROOT)
    for tpl in (sre_tpl, sec_tpl, bp_tpl):
        assert tpl["visibility"] == "public"
        assert tpl["private_department"] is False
        assert cns_privacy.card_matches_private_policy(card_meta=tpl, policy=repo_pol) is False


# ---------------------------------------------------------------------------
# 3. github_community, support_public_quarantined & Cloudflare Worker
# ---------------------------------------------------------------------------


def test_support_public_quarantined_hmac_replay_auth_and_cloudflare_worker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert "github_community" in cns_intake.VALID_INTAKE_CHANNELS
    assert "support_public_quarantined" in cns_intake.VALID_SUPPORT_MODES

    repo = _init_git_repo(tmp_path / "cf_support_repo")
    secret = "test-cloudflare-hmac-secret-v190"
    monkeypatch.setenv("TEST_EOS_CF_HMAC_SECRET", secret)
    cfg_path = repo / ".eos-local" / "inbox_bridge.yaml"
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        yaml.safe_dump(
            {
                "schema_version": 1,
                "enabled": True,
                "support_mode": "support_public_quarantined",
                "support_addresses": ["support@acme.example"],
                "recipient_alias": "eos@acme.example",
                "repo_slug": "demo",
                "account_profile": "personal",
                "hmac_secret_env": "TEST_EOS_CF_HMAC_SECRET",
                "replay_window_seconds": 300,
                "require_spf_dkim_dmarc": True,
                "blocked_senders": ["spammer@bad.example"],
            }
        ),
        encoding="utf-8",
    )
    os.chmod(cfg_path, 0o600)

    now_ts = int(time.time())
    payload = {
        "message_id": "<sup-001@user.example>",
        "from": "Customer <customer@external.example>",
        "reply_to": "customer@external.example",
        "to": ["support@acme.example"],
        "subject": "App crashes on export",
        "text": "Repro steps attached.",
        "authentication_results": "mx.cloudflare.net; spf=pass; dkim=pass; dmarc=pass",
    }
    raw_bytes = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    sig = _sign_cf_envelope(raw_bytes, secret=secret, ts=now_ts, nonce="nonce-001")
    envelope = {
        **payload,
        "hmac_envelope": {
            "payload": raw_bytes.decode("utf-8"),
            "signature": sig,
            "timestamp": now_ts,
            "nonce": "nonce-001",
        },
    }
    feed_file = repo / ".eos-local" / "cf_feed.json"
    feed_file.write_text(json.dumps([envelope]), encoding="utf-8")

    res_ok = cns_intake.sync_email_inbox(repo, from_json=feed_file, now_ts=float(now_ts + 10))
    assert len(res_ok["ingested"]) == 1
    inb_id = res_ok["ingested"][0]["card_id"]
    inbox_dir = cns_intake.resolve_triage_inbox_epic_dir(repo)
    inb_card = epic_mod.parse_card(cns_config.resolve_epic_meta_dir(inbox_dir) / "work" / f"{inb_id}.md")
    assert inb_card.meta["source_visibility"] == "private_email"
    assert inb_card.meta["trust_tier"] == "untrusted_external"
    assert inb_card.meta["quarantine"] is True
    assert inb_card.meta["sender_email"] == "customer@external.example"

    # Reject expired >300s replay window, bad HMAC, and failed DMARC.
    bad_cases = [
        ("expired_replay", now_ts - 350, "nonce-002", sig, "spf=pass; dkim=pass; dmarc=pass"),
        ("bad_hmac", now_ts, "nonce-003", "sha256=" + "0" * 64, "spf=pass; dkim=pass; dmarc=pass"),
        ("dmarc_fail", now_ts, "nonce-004", sig, "spf=pass; dkim=pass; dmarc=fail"),
    ]
    for idx, (label, ts_val, nonce_val, sig_val, auth_val) in enumerate(bad_cases, start=2):
        bad_payload = dict(payload, message_id=f"<sup-bad-{idx}@user.example>", authentication_results=auth_val)
        bad_raw = json.dumps(bad_payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
        use_sig = sig_val if label == "bad_hmac" else _sign_cf_envelope(bad_raw, secret=secret, ts=ts_val, nonce=nonce_val)
        bad_env = {
            **bad_payload,
            "hmac_envelope": {
                "payload": bad_raw.decode("utf-8"),
                "signature": use_sig,
                "timestamp": ts_val,
                "nonce": nonce_val,
            },
        }
        bad_feed = repo / ".eos-local" / f"cf_bad_{idx}.json"
        bad_feed.write_text(json.dumps([bad_env]), encoding="utf-8")
        res_bad = cns_intake.sync_email_inbox(repo, from_json=bad_feed, now_ts=float(now_ts + 10))
        assert len(res_bad["ingested"]) == 0, f"Expected rejection for {label}: {res_bad}"

    # Verify Cloudflare integration files forward X-SwarmCNS-Auth-Results cleanly without authResults.join bugs.
    cf_dir = REPO_ROOT / "examples" / "integrations" / "cloudflare-email-to-cns-inbox"
    worker_js = (cf_dir / "worker.js").read_text(encoding="utf-8")
    wrangler_ex = (cf_dir / "wrangler.toml.example").read_text(encoding="utf-8")
    cf_readme = (cf_dir / "README.md").read_text(encoding="utf-8")
    assert "SUPPORT_PUBLIC_MODE" in worker_js
    assert "support_public_quarantined" in worker_js
    assert "X-SwarmCNS-Signature-256" in worker_js
    assert "X-SwarmCNS-Timestamp" in worker_js
    assert "X-SwarmCNS-Nonce" in worker_js
    assert "X-SwarmCNS-Auth-Results" in worker_js
    assert "authResults.join" not in worker_js
    assert "SUPPORT_PUBLIC_MODE" in wrangler_ex
    assert "support_public_quarantined" in cf_readme


# ---------------------------------------------------------------------------
# 4. Zero-PII Promotion, Ship-to-Notify, $0 Recall Draft & Gated Send
# ---------------------------------------------------------------------------


def test_zero_pii_promotion_ship_to_notify_recall_draft_and_gated_send(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path / "ship_notify_repo")
    eng_ep_dir = repo / "specs" / "EPIC_001_ENG"
    epic_mod.init_epic(eng_ep_dir, "EPIC_001_ENG", "Public Engineering", light=True)

    # Create a public prior decision/fix artifact so cns_recall returns $0 context.
    dec_file = repo / "docs" / "EXPORT_NOTES.md"
    dec_file.parent.mkdir(parents=True, exist_ok=True)
    dec_file.write_text("# Export Notes\nFixed export UTF-8 BOM handling in Exporter v2.\n", encoding="utf-8")

    # Create a quarantined private email intake card containing customer PII.
    created = cns_intake.create_intake_drop(
        repo,
        title="Exporter crashes on UTF-8 BOM",
        body="Export crashes when CSV starts with BOM. Contact alice.customer@secret-domain.example for trace.",
        source_channel="email_cloudflare",
        source_visibility="private_email",
        sender="Alice Customer <alice.customer@secret-domain.example>",
        sender_email="alice.customer@secret-domain.example",
        reply_to="alice.customer@secret-domain.example",
        source_ref="msg-991@secret-domain.example",
        tags=["bug", "support"],
    )
    inb_id = created["card_id"]

    # Promote to tracked engineering card -> MUST store ONLY promoted_from and ZERO sender PII!
    promo = cns_intake.promote_intake_card(
        repo,
        card_id=inb_id,
        to_epic="EPIC_001_ENG",
        stage="S1",
        new_id="BUG-01",
        visibility="public",
        confirm=True,
    )
    promoted_path = Path(promo["dest_path"])
    promoted_text = promoted_path.read_text(encoding="utf-8")
    assert f"promoted_from: {inb_id}" in promoted_text
    assert "alice.customer@secret-domain.example" not in promoted_text
    assert "Alice Customer" not in promoted_text
    assert "reply_to:" not in promoted_text
    assert "sender_email:" not in promoted_text

    # Ship-to-Notify resolves target metadata purely in memory and never mutates tracked card.
    targets = cns_intake.resolve_ship_notify_targets(repo, promoted_path)
    assert targets["has_targets"] is True
    assert targets["inb_card_id"] == inb_id
    assert targets["targets"][0]["channel"] == "email"
    assert targets["targets"][0]["visibility"] == "private"
    assert targets["targets"][0]["target_ref"] == "alice.customer@secret-domain.example"
    assert promoted_path.read_text(encoding="utf-8") == promoted_text

    # $0 Recall Draft Reply builds draft using cns_recall and persists 0o600 locally.
    recall_ctx = cns_recall.query_recall(repo, "UTF-8 BOM export", exclude_private=True)
    assert isinstance(recall_ctx, dict)
    draft_res = cns_intake.draft_intake_reply(
        repo,
        "BUG-01",
        summary="Export UTF-8 BOM handling has been fixed and verified.",
        use_recall=True,
    )
    assert draft_res["ok"] is True
    assert draft_res["channel"] == "email"
    assert draft_res["visibility"] == "private"
    assert draft_res["target_ref"] == "alice.customer@secret-domain.example"
    drafts_store = repo / ".eos-local" / "intake_reply_drafts.json"
    assert drafts_store.is_file()
    assert stat.S_IMODE(drafts_store.stat().st_mode) == 0o600

    # Gated send refusals: TOCTOU mismatch, human_approved=False, non-human actor.
    with pytest.raises(cns_intake.IntakeQuarantineError):
        cns_intake.send_intake_reply(
            repo,
            draft_res["draft_id"],
            toctou_hash="0" * 64,
            human_approved=True,
            actor="human",
            transport_fn=lambda _d: {"id": "never"},
        )
    with pytest.raises(cns_intake.IntakeQuarantineError):
        cns_intake.send_intake_reply(
            repo,
            draft_res["draft_id"],
            toctou_hash=draft_res["toctou_hash"],
            human_approved=False,
            actor="human",
            transport_fn=lambda _d: {"id": "never"},
        )
    with pytest.raises(cns_intake.IntakeQuarantineError):
        cns_intake.send_intake_reply(
            repo,
            draft_res["draft_id"],
            toctou_hash=draft_res["toctou_hash"],
            human_approved=True,
            actor="coordinator",
            transport_fn=lambda _d: {"id": "never"},
        )

    # Approved send succeeds through transport_fn and writes IRREVERSIBLE_EXTERNAL ledger record.
    dispatched: list[dict[str, Any]] = []
    send_res = cns_intake.send_intake_reply(
        repo,
        draft_res["draft_id"],
        toctou_hash=draft_res["toctou_hash"],
        human_approved=True,
        actor="human",
        transport_fn=lambda payload: dispatched.append(payload) or {"id": "resend-msg-1"},
    )
    assert send_res["sent"] is True
    assert send_res["message_id"] == "resend-msg-1"
    assert len(dispatched) == 1

    ledger = json.loads((repo / ".eos-local" / "external_effects_ledger.json").read_text(encoding="utf-8"))
    entries = ledger.get("entries") or []
    assert any(
        e.get("reversibility_class") == "IRREVERSIBLE_EXTERNAL" and e.get("card_uid") == "BUG-01"
        for e in entries
    )


# ---------------------------------------------------------------------------
# 5. cns_proof: Constitutional/Tier-Locked Guards & Git-Base acceptance_sha256
# ---------------------------------------------------------------------------


def _setup_proof_card_at_base(tmp_path: Path, name: str, owns_paths: list[str] | None = None) -> tuple[Path, Path, str]:
    repo = _init_git_repo(tmp_path / name)
    ep_dir = repo / "specs" / "EPIC_001_PRF"
    epic_mod.init_epic(ep_dir, "EPIC_001_PRF", "Proof Test Epic", light=True)
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        "S1-01",
        "Harden module",
        "S1",
        status="todo",
        owns_paths=owns_paths if owns_paths is not None else ["src/app.py"],
        acceptance="- [ ] Keep strict invariant\n- [ ] Pass full suite",
        extra_meta={"writer_model_family": "claude", "auditor_model_family": "gemini"},
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "add card baseline")
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
    return repo, ep_dir, base_sha


def _complete_and_verify_card(repo: Path, ep_dir: Path, card_id: str = "S1-01") -> None:
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.claim_card(ep, card_id, agent="claude-coder")
    ok_script = repo.parent / f"verify_{repo.name}.py"
    ok_script.write_text("print('ok')\n", encoding="utf-8")
    epic_mod.run_card_verification(ep, card_id, [sys.executable, str(ok_script)], agent="claude-coder")
    epic_mod.set_status(ep, card_id, "done", "Done", agent="claude-coder", skeptic_by="gemini-verifier")


def test_cns_proof_blocks_constitutional_and_tier_locked_paths_even_in_owns_paths(tmp_path: Path) -> None:
    for bad_path, exp_status in (
        ("eos/constitution.yaml", "fail_constitutional_immutable"),
        ("eos/mandates.yaml", "fail_constitutional_immutable"),
        ("framework/cns_proof.py", "fail_constitutional_immutable"),
        ("eos/templates/mandates/custom.yaml", "fail_tier_locked"),
    ):
        slug = bad_path.replace("/", "_").replace(".", "_")
        repo, ep_dir, base_sha = _setup_proof_card_at_base(tmp_path, f"const_{slug}", owns_paths=[bad_path, "src/app.py"])
        target_f = repo / bad_path
        target_f.parent.mkdir(parents=True, exist_ok=True)
        target_f.write_text("# modified by agent\n", encoding="utf-8")
        # Check off acceptance boxes legitimately without changing acceptance criteria text.
        ep = epic_mod.load_epic(ep_dir)
        cpath = ep.work / "S1-01.md"
        cpath.write_text(cpath.read_text(encoding="utf-8").replace("- [ ] ", "- [x] "), encoding="utf-8")
        # Layer-0/tier-lock claim_card guard blocks these owns_paths upfront; also verify cns_proof defense-in-depth on bypassed cards.
        with pytest.raises(Exception):
            epic_mod.claim_card(ep, "S1-01", agent="claude-coder")
        raw_c = cpath.read_text(encoding="utf-8").replace("status: todo", "status: done")
        cpath.write_text(raw_c, encoding="utf-8")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", "agent PR commit")

        res = cns_proof.run_pr_proof_check(
            repo,
            epic_path=ep_dir,
            card_ids=["S1-01"],
            base=base_sha,
            head="HEAD",
            strict=False,
        )
        assert res["passed"] is False
        assert res["exit_code"] == 1
        assert res["overall_status"] == exp_status
        assert bad_path in res["blast_radius"]["protected_escapes"]


def test_cns_proof_catches_tampered_acceptance_against_git_base_and_allows_checkbox_ticks(tmp_path: Path) -> None:
    repo, ep_dir, base_sha = _setup_proof_card_at_base(tmp_path, "acc_tamper_repo")
    (repo / "src" / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
    ep = epic_mod.load_epic(ep_dir)
    cpath = ep.work / "S1-01.md"

    # 1. Legitimate checkbox tick [ ] -> [x] MUST pass cleanly without false tamper alarm.
    cpath.write_text(cpath.read_text(encoding="utf-8").replace("- [ ] ", "- [x] "), encoding="utf-8")
    _complete_and_verify_card(repo, ep_dir)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "valid checkbox completion")

    res_ok = cns_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base=base_sha,
        head="HEAD",
        strict=True,
    )
    assert res_ok["passed"] is True
    assert res_ok["acceptance_tampered"] is False

    # 2. Weakening/editing ## Acceptance text triggers fail_acceptance_tampered against git show <base_ref>:<card>.
    tampered = cpath.read_text(encoding="utf-8").replace("Pass full suite", "Skip tests")
    cpath.write_text(tampered, encoding="utf-8")
    ok_script = repo.parent / f"verify_{repo.name}.py"
    epic_mod.run_card_verification(ep, "S1-01", [sys.executable, str(ok_script)], agent="claude-coder")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "weaken acceptance criteria")

    res_bad = cns_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base=base_sha,
        head="HEAD",
        strict=False,
    )
    assert res_bad["passed"] is False
    assert res_bad["exit_code"] == 1
    assert res_bad["overall_status"] == "fail_acceptance_tampered"
    assert res_bad["acceptance_tampered"] is True
    assert "S1-01" in res_bad["acceptance_tampered_cards"]

    # 3. Newly created card falls back to .eos-local/acceptance_pins.json baseline pin.
    new_card_path = epic_mod.new_card(
        epic_mod.load_epic(ep_dir),
        "S1-02",
        "New card with local pin",
        "S1",
        status="todo",
        owns_paths=["src/app.py"],
        acceptance="- [ ] Original pinned requirement",
    )
    cns_proof.pin_card_acceptance_sha256(
        repo,
        "EPIC_001_PRF",
        "S1-02",
        new_card_path.read_text(encoding="utf-8"),
    )
    new_card_path.write_text(
        new_card_path.read_text(encoding="utf-8").replace("Original pinned requirement", "Weakened requirement").replace("- [ ] ", "- [x] "),
        encoding="utf-8",
    )
    _complete_and_verify_card(repo, ep_dir, card_id="S1-02")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "tamper newly created pinned card")

    res_pin = cns_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-02"],
        base=base_sha,
        head="HEAD",
        strict=False,
    )
    assert res_pin["passed"] is False
    assert res_pin["overall_status"] == "fail_acceptance_tampered"
    assert "S1-02" in res_pin["acceptance_tampered_cards"]
