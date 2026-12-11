"""EOS v1.6.0 Formal Lean 4 Parity, AST/CI Ratchet & Seeded Chaos Fuzz Suite (S3-01)."""

from __future__ import annotations

import email.message
import hashlib
import http.client
import io
import itertools
import json
import os
import random
import re
import shutil
import site
import sqlite3
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
LEAN_DIR = ROOT / "formal" / "lean"

for _p in (ROOT, FRAMEWORK, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import check_eos_invariants  # noqa: E402
import eos_bakeoff  # noqa: E402
import eos_board  # noqa: E402
import eos_config  # noqa: E402
import eos_finops_parsers  # noqa: E402
import eos_orchestrator  # noqa: E402
import eos_proof  # noqa: E402
import eos_recall  # noqa: E402
import eos_site  # noqa: E402
import eos_triggers  # noqa: E402
import epic as epic_mod  # noqa: E402
import export_eos_tables_to_lean as exporter  # noqa: E402
import install as install_mod  # noqa: E402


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
    monkeypatch.setattr(eos_config, "_CONFIG", None)
    eos_board.clear_caches()
    epic_mod.clear_path_caches()
    return fake_home


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_repo(tmp_path: Path, name: str = "chaos_v160_repo") -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Chaos Tester")
    _git(repo, "config", "user.email", "chaos@example.com")
    install_mod.install(repo, with_starter=True)
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init eos repo")
    return repo, repo / "specs" / "EPIC_000_EOS"


def _write_card_md(
    ep_dir: Path,
    card_id: str,
    *,
    title: str | None = None,
    body: str = "Chaos fuzz card body.",
    status: str = "todo",
    stage: str = "S1",
    visibility: str | None = None,
    depends_on: list[str] | None = None,
    decisions: list[str] | None = None,
    spec: list[str] | None = None,
    owns_paths: list[str] | None = None,
    tags: list[str] | None = None,
    hold: bool | None = None,
    wake_on_raw: Any = None,
    kind: str | None = None,
    updated: str = "2026-12-09",
) -> Path:
    work_dir = ep_dir / "_eos" / "work"
    work_dir.mkdir(parents=True, exist_ok=True)
    meta: dict[str, Any] = {
        "id": card_id,
        "title": title if title is not None else f"Card {card_id}",
        "stage": stage,
        "status": status,
        "depends_on": depends_on or [],
        "decisions": decisions or [],
        "spec": spec or [],
        "owns_paths": owns_paths or [],
        "evidence": [],
        "tags": tags or [],
        "updated": updated,
    }
    if visibility is not None:
        meta["visibility"] = visibility
    if hold is not None:
        meta["hold"] = hold
    if wake_on_raw is not None:
        meta["wake_on"] = wake_on_raw
    if kind is not None:
        meta["kind"] = kind
    p = work_dir / f"{card_id}.md"
    p.write_text(
        f"---\n{yaml.safe_dump(meta, sort_keys=False)}---\n\n# {card_id}\n\n"
        f"## Scope\n{body}\n\n"
        "## Acceptance\n- [x] Verified\n\n"
        "## Key facts\nVerified fixture.\n\n"
        "## History\n- 2026-12-09 — created.\n",
        encoding="utf-8",
    )
    return p


# ---------------------------------------------------------------------------
# 1. Lean 4 31-Module Suite, 5 New Matrices Parity & Tamper Detection
# ---------------------------------------------------------------------------


def test_lean_31_modules_and_5_new_matrices_live_parity() -> None:
    root_lean = (LEAN_DIR / "EOSFormal.lean").read_text(encoding="utf-8")
    all_mods = sorted((LEAN_DIR / "EOSFormal").glob("*.lean"))
    assert len(all_mods) == 58
    assert len(exporter.generate_lean_files()) == 58

    new_mods = (
        "RecallPrivacyBridgeMatrix",
        "RecallEmbeddingSsrfMatrix",
        "WakeOnTriggerGateMatrix",
        "BakeoffDispatchGateMatrix",
        "OtlpReceiverGateMatrix",
    )
    for mod in new_mods:
        assert re.search(rf"^import\s+EOSFormal\.{mod}\s*$", root_lean, flags=re.MULTILINE)
        txt = (LEAN_DIR / "EOSFormal" / f"{mod}.lean").read_text(encoding="utf-8")
        assert not re.search(r"\bsorry\b", txt)
        assert not re.search(r"\baxiom\b", txt)

    # 1. RecallPrivacyBridgeMatrix (16 states)
    rec_vis_txt = (LEAN_DIR / "EOSFormal" / "RecallPrivacyBridgeMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "static_export_always_denied",
        "exclude_private_doc_always_denied",
        "exclude_private_bridge_hop_always_denied",
        "public_non_static_non_private_hop_allowed",
        "allow_public_iff",
        "allow_private_local_iff",
        "gate_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{thm}\b", rec_vis_txt)
    vis_arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*RecallVisibilityDecision\.(\w+)\s*$",
        rec_vis_txt,
        flags=re.MULTILINE,
    )
    assert len(vis_arms) == 16
    vis_map = {(a == "true", b == "true", c == "true", d == "true"): out for a, b, c, d, out in vis_arms}
    for s, ex, dp, bp in itertools.product((False, True), repeat=4):
        assert vis_map[(s, ex, dp, bp)] == eos_recall.evaluate_recall_visibility_gate(
            is_static_export=s,
            exclude_private=ex,
            doc_is_private=dp,
            bridge_has_private_hop=bp,
        )

    # 2. RecallEmbeddingSsrfMatrix (32 states)
    ssrf_txt = (LEAN_DIR / "EOSFormal" / "RecallEmbeddingSsrfMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "invalid_scheme_always_denied",
        "embedded_creds_always_denied",
        "non_loopback_host_always_denied",
        "redirects_enabled_always_denied",
        "private_doc_non_loopback_always_denied",
        "allow_loopback_embed_iff",
        "gate_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{thm}\b", ssrf_txt)
    ssrf_arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*RecallEmbeddingSsrfDecision\.(\w+)\s*$",
        ssrf_txt,
        flags=re.MULTILINE,
    )
    assert len(ssrf_arms) == 32
    ssrf_map = {
        (a == "true", b == "true", c == "true", d == "true", e == "true"): out
        for a, b, c, d, e, out in ssrf_arms
    }
    for sch, cr, lb, rd, dp in itertools.product((False, True), repeat=5):
        assert ssrf_map[(sch, cr, lb, rd, dp)] == eos_recall.evaluate_recall_embedding_endpoint_gate(
            scheme_http_or_https=sch,
            has_credentials=cr,
            resolves_loopback_only=lb,
            redirects_disabled=rd,
            doc_is_private=dp,
        )

    # 3. WakeOnTriggerGateMatrix (32 states)
    wake_txt = (LEAN_DIR / "EOSFormal" / "WakeOnTriggerGateMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "invalid_schema_always_denied",
        "non_waiting_card_always_noop",
        "snoozed_always_deferred",
        "unconfirmed_never_allows_human_wake",
        "allow_human_wake_iff",
        "gate_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{thm}\b", wake_txt)
    wake_arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*WakeOnGateDecision\.(\w+)\s*$",
        wake_txt,
        flags=re.MULTILINE,
    )
    assert len(wake_arms) == 32
    wake_map = {
        (a == "true", b == "true", c == "true", d == "true", e == "true"): out
        for a, b, c, d, e, out in wake_arms
    }
    for sv, wt, cm, sn, hc in itertools.product((False, True), repeat=5):
        assert wake_map[(sv, wt, cm, sn, hc)] == eos_triggers.evaluate_wake_on_gate(sv, wt, cm, sn, hc)

    # 4. BakeoffDispatchGateMatrix (32 states)
    bake_txt = (LEAN_DIR / "EOSFormal" / "BakeoffDispatchGateMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "push_or_automerge_always_denied",
        "private_card_external_runner_always_denied",
        "missing_worktree_isolation_always_denied",
        "failed_zero_trust_always_denied",
        "allow_bakeoff_run_iff",
        "gate_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{thm}\b", bake_txt)
    bake_arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*BakeoffDispatchDecision\.(\w+)\s*$",
        bake_txt,
        flags=re.MULTILINE,
    )
    assert len(bake_arms) == 32
    bake_map = {
        (a == "true", b == "true", c == "true", d == "true", e == "true"): out
        for a, b, c, d, e, out in bake_arms
    }
    for cp, er, wi, zt, pr in itertools.product((False, True), repeat=5):
        assert bake_map[(cp, er, wi, zt, pr)] == eos_bakeoff.evaluate_bakeoff_dispatch_gate(
            card_is_private=cp,
            runner_is_external=er,
            worktree_isolated=wi,
            zero_trust_passed=zt,
            push_or_automerge_requested=pr,
        )

    # 5. OtlpReceiverGateMatrix (64 states)
    otlp_txt = (LEAN_DIR / "EOSFormal" / "OtlpReceiverGateMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "non_loopback_bind_always_denied",
        "invalid_bearer_always_denied",
        "non_json_content_type_always_denied",
        "oversized_payload_always_denied",
        "span_limit_exceeded_always_denied",
        "rate_limited_always_denied",
        "allow_ingest_metrics_iff",
        "gate_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{thm}\b", otlp_txt)
    otlp_arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*OtlpReceiverDecision\.(\w+)\s*$",
        otlp_txt,
        flags=re.MULTILINE,
    )
    assert len(otlp_arms) == 64
    otlp_map = {
        (a == "true", b == "true", c == "true", d == "true", e == "true", f == "true"): out
        for a, b, c, d, e, f, out in otlp_arms
    }
    for bo, br, js, pl, sp, rt in itertools.product((False, True), repeat=6):
        assert otlp_map[(bo, br, js, pl, sp, rt)] == eos_finops_parsers.evaluate_otlp_receiver_gate(
            bo, br, js, pl, sp, rt
        )


def test_exporter_check_detects_tampering_on_5_new_matrices(tmp_path: Path) -> None:
    tmp_lean = tmp_path / "lean"
    shutil.copytree(LEAN_DIR, tmp_lean)
    assert exporter.check_lean_files(tmp_lean) == []

    tamper_targets = (
        (
            "RecallPrivacyBridgeMatrix.lean",
            "RecallVisibilityDecision.deny_static_export",
            "RecallVisibilityDecision.allow_public",
        ),
        (
            "RecallEmbeddingSsrfMatrix.lean",
            "RecallEmbeddingSsrfDecision.deny_invalid_scheme",
            "RecallEmbeddingSsrfDecision.allow_loopback_embed",
        ),
        (
            "WakeOnTriggerGateMatrix.lean",
            "WakeOnGateDecision.deny_invalid_schema",
            "WakeOnGateDecision.allow_human_wake",
        ),
        (
            "BakeoffDispatchGateMatrix.lean",
            "BakeoffDispatchDecision.deny_push_or_automerge_forbidden",
            "BakeoffDispatchDecision.allow_bakeoff_run",
        ),
        (
            "OtlpReceiverGateMatrix.lean",
            "OtlpReceiverDecision.deny_non_loopback_bind",
            "OtlpReceiverDecision.allow_ingest_metrics",
        ),
    )
    for fname, old_tok, new_tok in tamper_targets:
        target = tmp_lean / "EOSFormal" / fname
        orig = target.read_text(encoding="utf-8")
        tampered = orig.replace(old_tok, new_tok, 1)
        assert tampered != orig
        target.write_text(tampered, encoding="utf-8")
        mismatches = exporter.check_lean_files(tmp_lean)
        assert any(fname in m for m in mismatches), f"Tamper not detected for {fname}"
        target.write_text(orig, encoding="utf-8")


# ---------------------------------------------------------------------------
# 2. Seeded Fuzz: FTS5 Operator Injection & Random Public/Private Bridge Graphs
# ---------------------------------------------------------------------------


def test_seeded_fuzz_recall_fts5_injection_and_zero_private_bridge_leaks(tmp_path: Path) -> None:
    rng = random.Random(20261209)
    repo, ep_dir = _init_repo(tmp_path, "recall_chaos_repo")

    # Add a private epic alongside the public epic
    priv_ep_dir = repo / "specs" / "EPIC_999_SECRET"
    (priv_ep_dir / "_eos" / "work").mkdir(parents=True, exist_ok=True)
    (priv_ep_dir / "_eos" / "EPIC.md").write_text(
        "---\nid: EPIC_999_SECRET\nstatus: active\nvisibility: private\nprivate: true\n---\n",
        encoding="utf-8",
    )

    private_ids: set[str] = set()
    secret_canaries: list[str] = []

    for round_idx in range(4):
        # Clear previous synthetic cards
        for d in (ep_dir / "_eos" / "work", priv_ep_dir / "_eos" / "work"):
            for md in d.glob("*.md"):
                md.unlink()

        private_ids.clear()
        secret_canaries.clear()

        # Deliberate A(pub) -> B(priv) -> C(pub) bridge trap + D(pub) -> E(pub) positive bridge
        _write_card_md(ep_dir, "S1-01", title="Public A", body="fuzzanchor alpha bridgeprobe", depends_on=["S1-02"])
        _write_card_md(
            ep_dir,
            "S1-02",
            title="Private B",
            body="CANARY_PRIV_HOP_SECRET",
            visibility="private",
            depends_on=["S1-03"],
        )
        _write_card_md(ep_dir, "S1-03", title="Public C", body="fuzzanchor gamma bridgeprobe")
        _write_card_md(ep_dir, "S1-04", title="Public D", body="fuzzanchor delta", depends_on=["S1-05"])
        _write_card_md(ep_dir, "S1-05", title="Public E", body="epsilon public target")
        private_ids.add("S1-02")
        secret_canaries.append("CANARY_PRIV_HOP_SECRET")

        # Random public/private graph topology (10 extra nodes)
        nodes = [f"S2-{i:02d}" for i in range(1, 11)]
        node_priv: dict[str, bool] = {}
        for nid in nodes:
            is_priv = rng.random() < 0.45
            node_priv[nid] = is_priv
            if is_priv:
                private_ids.add(nid)
            canary = f"CANARY_{round_idx}_{nid}"
            if is_priv:
                secret_canaries.append(canary)
            deps = [other for other in nodes if other != nid and rng.random() < 0.25]
            _write_card_md(
                ep_dir,
                nid,
                title=f"Node {nid}",
                body=f"fuzzanchor {canary} topology_{round_idx}",
                visibility="private" if is_priv else "public",
                depends_on=deps,
                owns_paths=["framework/shared_mod.py"] if rng.random() < 0.3 else [],
            )

        # Card inside private epic
        _write_card_md(priv_ep_dir, "S3-01", title="Secret Epic Card", body="fuzzanchor CANARY_PRIV_EPIC_999")
        private_ids.add("S3-01")
        secret_canaries.append("CANARY_PRIV_EPIC_999")

        eos_recall.build_or_refresh_recall_index(repo, force=True)

        res_pub = eos_recall.query_recall(repo, "fuzzanchor", exclude_private=True, limit=30)
        assert not any(a["card_id"] in private_ids for a in res_pub["anchors"])
        assert any(a["card_id"] == "S1-01" for a in res_pub["anchors"])

        for br in res_pub["bridges"]:
            path_txt = br["path_text"]
            for pid in private_ids:
                assert pid not in path_txt, f"Private node {pid} leaked in bridge {path_txt}"
            assert {br["src_label"], br["dst_label"]} != {"S1-01", "S1-03"}, (
                f"A(pub)->B(priv)->C(pub) bridge leaked: {br}"
            )

        # Static export gate must fail closed even on public query
        res_static = eos_recall.query_recall(repo, "fuzzanchor", is_static_export=True, exclude_private=False)
        assert res_static["anchors"] == []
        assert res_static["bridges"] == []
        assert res_static["meta"]["visibility_decision"] == "deny_static_export"

        # Search directly for private canary tokens under exclude_private=True -> zero hits
        for canary in secret_canaries:
            c_res = eos_recall.query_recall(repo, canary, exclude_private=True, refresh=False)
            assert c_res["anchors"] == []
            assert c_res["bridges"] == []

        # Fuzz 20 random hostile FTS5 operator queries per round
        ops = ["AND", "OR", "NOT", "NEAR", "*", "^", "(", ")", '"', ":", "-", "+", "{", "}", "fuzzanchor", "S1-01", "\x00", "' OR 1=1 --"]
        for _ in range(20):
            q_parts = [rng.choice(ops) for _ in range(rng.randint(1, 8))]
            hostile_q = " ".join(q_parts)
            q_res = eos_recall.query_recall(repo, hostile_q, exclude_private=True, refresh=False)
            assert isinstance(q_res["anchors"], list)
            assert not any(a["card_id"] in private_ids for a in q_res["anchors"])


# ---------------------------------------------------------------------------
# 3. Symlinked SQLite / WAL / SHM / OTLP / Verify-Receipt Rejection
# ---------------------------------------------------------------------------


def test_symlinked_sqlite_sidecars_otlp_and_verify_receipts_rejected(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path, "symlink_chaos_repo")
    _write_card_md(ep_dir, "S1-01", title="Symlink Target", body="symlink probe")
    outside_target = tmp_path / "outside_poison.dat"
    outside_target.write_text("POISON_DO_NOT_TOUCH\n", encoding="utf-8")

    local_dir = repo / ".eos-local"
    local_dir.mkdir(parents=True, exist_ok=True)

    # 1. Recall SQLite + sidecars + lock
    for fname in (
        "recall_index.sqlite",
        "recall_index.sqlite-wal",
        "recall_index.sqlite-shm",
        "recall_index.sqlite-journal",
        "recall_index.lock",
    ):
        cand = local_dir / fname
        if cand.exists() or cand.is_symlink():
            cand.unlink()
        cand.symlink_to(outside_target)
        with pytest.raises((eos_recall.RecallSecurityError, ValueError)):
            eos_recall.build_or_refresh_recall_index(repo)
        cand.unlink()

    # 2. OTLP input JSONL + sink + token + ingest_state.json
    symlink_input = local_dir / "hostile_otlp.jsonl"
    symlink_input.symlink_to(outside_target)
    ing = eos_finops_parsers.ingest_otlp_jsonl(repo, paths=[symlink_input])
    assert ing["ingested_events"] == 0
    assert any(w.get("code") == "symlink_rejected" for w in ing["warnings"])
    symlink_input.unlink()

    for otlp_name in ("otlp_ingest.jsonl", "otlp_receiver.token", "ingest_state.json"):
        cand = local_dir / otlp_name
        if cand.exists() or cand.is_symlink():
            cand.unlink()
        cand.symlink_to(outside_target)
        if otlp_name == "ingest_state.json":
            with pytest.raises((ValueError, OSError)):
                eos_finops_parsers.load_ingest_state(repo)
        elif otlp_name == "otlp_receiver.token":
            with pytest.raises((ValueError, OSError)):
                eos_finops_parsers.OtlpLoopbackServer(repo, host="127.0.0.1", port=0)
        else:
            with pytest.raises((ValueError, OSError)):
                eos_finops_parsers._append_jsonl_0600_nofollow(cand, ['{"input_tokens":1}'])
        cand.unlink()

    # 3. verify_receipts.jsonl & verify_receipts.lock
    ep = epic_mod.load_epic(ep_dir)
    _write_card_md(ep_dir, "S1-02", title="Receipt Symlink Test", owns_paths=["README.md"])
    epic_mod.claim_card(ep, "S1-02", agent="tester")
    for rec_name in ("verify_receipts.jsonl", "verify_receipts.lock"):
        cand = local_dir / rec_name
        cand.symlink_to(outside_target)
        with pytest.raises(epic_mod.PathContainmentError):
            epic_mod.run_card_verification(ep, "S1-02", [sys.executable, "-c", "print('ok')"], agent="tester")
        cand.unlink()

    assert outside_target.read_text(encoding="utf-8") == "POISON_DO_NOT_TOUCH\n"


# ---------------------------------------------------------------------------
# 4. Seeded Fuzz: Malformed / Hostile wake_on: Payloads (Zero Card Mutations)
# ---------------------------------------------------------------------------


def test_seeded_fuzz_malformed_wake_on_payloads_fail_closed_and_readonly(tmp_path: Path) -> None:
    rng = random.Random(20261211)
    repo, ep_dir = _init_repo(tmp_path, "wake_on_chaos_repo")

    hostile_payloads: list[Any] = [
        "2026-12-20",
        12345,
        True,
        ["date", "2026-12-20"],
        {"unknown_key": "2026-12-20", "date": "2026-12-20"},
        {"mode": "xor", "date": "2026-12-20"},
        {"mode": "any"},
        {"snoozed_until": "2026-12-25"},
        {"date": "2026-02-30"},
        {"date": "2026-12-20\nrm -rf /"},
        {"epic_complete": "../../etc/passwd"},
        {"card_done": "EPIC_001/../../S1-01"},
        {"git_tag": "--upload-pack=evil"},
        {"git_tag": "v1\x00v2"},
        {"sentinel_ready": "../secret_sentinel"},
        {"sentinel_ready": "bad slug with spaces"},
    ]
    # Add 45 randomized malformed dicts with key-specific invalid literals
    bad_by_key: dict[Any, list[Any]] = {
        "date": [None, "", -1, "2026-99-99", "2026-02-30", "2026-12-20\n"],
        "epic_complete": [None, "", "../escape", "EPIC..027", "-EPIC", "EPIC 027"],
        "card_done": [None, "", "../S1-01", "/S1-01", "EPIC/S1/01"],
        "git_tag": [None, "", "--flag", "v1..v2", "v1\x00v2", "v1 v2", "v1/"],
        "sentinel_ready": [None, "", "../secret", "/etc/passwd", "bad slug", "a\x00b"],
        "mode": [None, "xor", "ANY", 123, ["any"]],
        "evil_key": ["x", 1, True],
        99: ["bad_int_key"],
    }
    key_choices = list(bad_by_key.keys())
    for _ in range(45):
        payload = {}
        for _k in range(rng.randint(1, 3)):
            k = rng.choice(key_choices)
            payload[k] = rng.choice(bad_by_key[k])
        hostile_payloads.append(payload)

    pre_hashes: dict[Path, str] = {}
    for idx, wo_val in enumerate(hostile_payloads, 1):
        cid = f"S1-{idx:02d}"
        errs, _ = eos_triggers.validate_wake_on_schema(wo_val, card_status="deferred")
        assert errs, f"Hostile wake_on payload unexpectedly passed schema validation: {wo_val!r}"
        p = _write_card_md(
            ep_dir,
            cid,
            status=rng.choice(["deferred", "todo", "done"]),
            hold=rng.choice([None, True, False]),
            wake_on_raw=wo_val,
        )
        pre_hashes[p] = hashlib.sha256(p.read_bytes()).hexdigest()

    scan = eos_triggers.scan_repo_wake_triggers(repo)
    assert scan["woken_candidates"] == []
    assert len(scan["invalid_triggers"]) >= len(hostile_payloads)

    # Strictly read-only: zero card files mutated
    for p, expected_sha in pre_hashes.items():
        assert hashlib.sha256(p.read_bytes()).hexdigest() == expected_sha


# ---------------------------------------------------------------------------
# 5. Seeded Fuzz: Oversized & PII-Laden OTLP JSON Payloads
# ---------------------------------------------------------------------------


def test_seeded_fuzz_oversized_and_pii_laden_otlp_payloads(tmp_path: Path) -> None:
    rng = random.Random(20261212)
    repo, _ep_dir = _init_repo(tmp_path, "otlp_chaos_repo")

    # Non-loopback bind must always fail closed
    for bad_host in ("0.0.0.0", "::", "169.254.169.254", "8.8.8.8", "example.com"):
        with pytest.raises(ValueError, match="non-loopback"):
            eos_finops_parsers.OtlpLoopbackServer(repo, host=bad_host, port=0)

    srv = eos_finops_parsers.OtlpLoopbackServer(
        repo,
        host="127.0.0.1",
        port=0,
        max_payload_bytes=4096,
        max_spans_per_request=4,
        rate_limit_per_sec=100,
    ).start_background()

    def _invoke_handler_in_memory(
        raw_body: bytes,
        *,
        token: str | None = None,
        content_type: str = "application/json",
    ) -> tuple[int, dict[str, Any]]:
        handler_cls = srv.RequestHandlerClass
        h = handler_cls.__new__(handler_cls)
        h.server = srv
        h.client_address = ("127.0.0.1", 0)
        h.command = "POST"
        h.path = "/v1/traces"
        h.request_version = "HTTP/1.1"
        h.requestline = "POST /v1/traces HTTP/1.1"
        h.close_connection = True
        msg = email.message.Message()
        msg["Host"] = f"127.0.0.1:{srv.port}"
        msg["Content-Type"] = content_type
        msg["Content-Length"] = str(len(raw_body))
        if token is not None:
            msg["Authorization"] = f"Bearer {token}"
        h.headers = msg
        h.rfile = io.BytesIO(raw_body)
        h.wfile = io.BytesIO()
        h.do_POST()
        raw_resp = h.wfile.getvalue().decode("utf-8", errors="replace")
        head, _, body_txt = raw_resp.partition("\r\n\r\n")
        status_line = head.splitlines()[0]
        status_code = int(status_line.split()[1])
        return status_code, json.loads(body_txt) if body_txt else {}

    def _post(raw_body: bytes, *, token: str | None = None, content_type: str = "application/json") -> tuple[int, dict[str, Any]]:
        conn = http.client.HTTPConnection(srv.host, srv.port, timeout=3.0)
        headers: dict[str, str] = {"Content-Type": content_type}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        try:
            conn.request("POST", "/v1/traces", body=raw_body, headers=headers)
            resp = conn.getresponse()
            data = json.loads(resp.read().decode("utf-8"))
            return resp.status, data
        except PermissionError:
            return _invoke_handler_in_memory(raw_body, token=token, content_type=content_type)
        finally:
            conn.close()

    try:
        # Bad bearer token -> 401
        st_unauth, _ = _post(b'{"resourceSpans":[]}', token="wrong-token")
        assert st_unauth == 401

        # Non-JSON Content-Type -> 415
        st_ct, _ = _post(b'{"resourceSpans":[]}', token=srv.token, content_type="text/plain")
        assert st_ct == 415

        # Oversized payload -> 413
        huge_body = json.dumps({"resourceSpans": [], "pad": "X" * 5000}).encode("utf-8")
        st_big, _ = _post(huge_body, token=srv.token)
        assert st_big == 413

        # Span limit exceeded (5 > 4) -> 422
        many_spans = {
            "resourceSpans": [
                {
                    "scopeSpans": [
                        {
                            "spans": [
                                {
                                    "startTimeUnixNano": "1765281600000000000",
                                    "endTimeUnixNano": "1765281601000000000",
                                    "attributes": [
                                        {"key": "gen_ai.usage.input_tokens", "value": {"intValue": 10}},
                                        {"key": "gen_ai.request.model", "value": {"stringValue": "gemini-2.5-pro"}},
                                    ],
                                }
                                for _ in range(5)
                            ]
                        }
                    ]
                }
            ]
        }
        st_spans, _ = _post(json.dumps(many_spans).encode("utf-8"), token=srv.token)
        assert st_spans == 422

        # Fuzz 15 PII-laden valid OTLP payloads -> only allowlisted metrics persisted, ZERO PII leaked
        pii_canaries: list[str] = []
        for idx in range(15):
            canary = f"PII_SECRET_{idx}_{rng.randint(100000, 999999)}"
            pii_canaries.append(canary)
            raw_sid = f"RAW_CONV_{idx}_{rng.randint(1000, 9999)}"
            pii_canaries.append(raw_sid)
            payload = {
                "resourceSpans": [
                    {
                        "resource": {
                            "attributes": [
                                {"key": "user.email", "value": {"stringValue": f"{canary}@example.com"}},
                                {"key": "service.name", "value": {"stringValue": "antigravity"}},
                            ]
                        },
                        "scopeSpans": [
                            {
                                "spans": [
                                    {
                                        "startTimeUnixNano": "1765281600000000000",
                                        "endTimeUnixNano": "1765281602000000000",
                                        "attributes": [
                                            {"key": "gen_ai.usage.input_tokens", "value": {"intValue": rng.randint(10, 500)}},
                                            {"key": "gen_ai.usage.output_tokens", "value": {"intValue": rng.randint(5, 200)}},
                                            {"key": "gen_ai.request.model", "value": {"stringValue": "gemini-2.5-pro"}},
                                            {"key": "gen_ai.conversation.id", "value": {"stringValue": raw_sid}},
                                            {"key": "gen_ai.prompt", "value": {"stringValue": f"PROMPT_{canary}"}},
                                            {"key": "tool.arguments", "value": {"stringValue": f"ARGS_{canary}"}},
                                            {"key": "user.email", "value": {"stringValue": f"EMAIL_{canary}@corp.invalid"}},
                                            {"key": "http.url", "value": {"stringValue": f"https://secret.invalid/?q={canary}"}},
                                            {"key": "process.command_line", "value": {"stringValue": f"cmd --secret={canary}"}},
                                        ],
                                    }
                                ]
                            }
                        ],
                    }
                ]
            }
            st_ok, body_ok = _post(json.dumps(payload).encode("utf-8"), token=srv.token)
            assert st_ok == 200 and body_ok["ok"] is True

        persisted_text = srv.ingest_path.read_text(encoding="utf-8")
        for line in persisted_text.splitlines():
            row = json.loads(line)
            assert set(row.keys()) == set(eos_finops_parsers.ALLOWLISTED_OTLP_FIELDS)
            assert re.fullmatch(r"[0-9a-f]{16}", row["session_id"]) is not None or row["session_id"] == ""
        for canary in pii_canaries:
            assert canary not in persisted_text, f"PII canary leaked into otlp_ingest.jsonl: {canary}"
    finally:
        srv.shutdown()
        srv.server_close()


# ---------------------------------------------------------------------------
# 6. Spoofed verify-*.log Receipts & No-Op Commands Caught by Skeptic
# ---------------------------------------------------------------------------


def test_seeded_fuzz_spoofed_verify_receipts_and_noop_commands_caught_by_skeptic(tmp_path: Path) -> None:
    rng = random.Random(20261213)
    repo, _starter_ep = _init_repo(tmp_path, "skeptic_chaos_repo")
    cfg_path = repo / "eos" / "eos_repo_config.yaml"
    cfg_path.write_text(
        cfg_path.read_text(encoding="utf-8") + "\nskeptic:\n  enabled: true\n  require_consumer_e2e: true\n",
        encoding="utf-8",
    )
    ep_dir = repo / "specs" / "EPIC_001_SKP"
    epic_mod.init_epic(ep_dir, "EPIC_001_SKP", "Skeptic Chaos Epic")
    ep = epic_mod.load_epic(ep_dir)

    (repo / "scripts").mkdir(exist_ok=True)
    helper = repo / "scripts" / "cli_helper.py"
    helper.write_text("VALUE = 1\n", encoding="utf-8")
    (repo / "tests").mkdir(exist_ok=True)
    (repo / "tests" / "test_real.py").write_text("def test_real():\n    assert 2 + 2 == 4\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "add scripts and test")

    # 0. Run one real verification first so .eos-local/verify_receipts.jsonl mirror exists
    _write_card_md(ep_dir, "S1-00", status="todo", owns_paths=["scripts/cli_helper.py"])
    epic_mod.claim_card(ep, "S1-00", agent="real-coder")
    real_vres = epic_mod.run_card_verification(
        ep,
        "S1-00",
        [sys.executable, "-m", "pytest", "-q", "tests/test_real.py"],
        agent="real-coder",
    )
    epic_mod.release_card(ep, "S1-00", status="done", agent="real-coder", note="Done")
    assert eos_orchestrator.skeptic_audit(repo, epic=ep.name, card_ids={"S1-00"})["flagged_count"] == 0

    # 1. Spoofed v2 receipts written directly without mirror entry
    for idx in range(1, 5):
        cid = f"S1-{idx:02d}"
        _write_card_md(ep_dir, cid, status="done", owns_paths=["scripts/cli_helper.py"])
        rec_file = ep_dir / "evidence" / f"verify-{cid}.log"
        rec_file.parent.mkdir(parents=True, exist_ok=True)
        rec_file.write_text(
            f"EOS Verification Receipt (v1.6.0)\n"
            f"Card: {cid}\n"
            f"Epic: {ep.name}\n"
            f"Agent: spoofer-{idx}\n"
            f"Git HEAD: deadbeef{rng.randint(1000, 9999)}\n"
            f"Owned Files SHA-256: {real_vres['owned_files_sha256']}\n"
            f"Command: pytest -q\n"
            f"Status: PASS\n"
            f"Exit Code: 0\n"
            f"Duration (s): 0.25\n"
            f"Receipt Schema: v2\n"
            f"Claim Epoch: {idx}\n"
            f'Command Argv JSON: ["pytest", "-q"]\n'
            f"Parsed Test Summary: 1 passed\n"
            f"Holdout Gate: NONE\n",
            encoding="utf-8",
        )
        rec_sha = epic_mod.hash_evidence_target(rec_file)
        c_txt = (ep.work / f"{cid}.md").read_text(encoding="utf-8")
        c_lines = c_txt.splitlines()
        _fm, _b, fm_end = epic_mod.split_front_matter(c_txt)
        epic_mod.set_front_matter(
            c_lines,
            fm_end,
            {"evidence": [f"evidence/verify-{cid}.log"], "evidence_hashes": {f"evidence/verify-{cid}.log": rec_sha}},
            f"{cid}.md",
            replace_multiline_keys=frozenset({"evidence", "evidence_hashes"}),
        )
        (ep.work / f"{cid}.md").write_text("\n".join(c_lines), encoding="utf-8")
        sk = eos_orchestrator.skeptic_audit(repo, epic=ep.name, card_ids={cid})
        assert sk["flagged_count"] == 1
        assert any(d["code"] == "spoofed_verification_receipt" for d in sk["findings"][0]["defects"])

    # 2. Real receipt followed by no-op commands caught as trivial_or_noop_verification
    noop_cmds = (
        ["echo", "all 99 tests passed"],
        ["true"],
        ["sh", "-c", "echo 1 passed"],
        [sys.executable, "-m", "pytest", "--collect-only", "tests/test_real.py"],
    )
    for offset, cmd in enumerate(noop_cmds, 10):
        cid = f"S1-{offset:02d}"
        _write_card_md(ep_dir, cid, status="todo", owns_paths=["scripts/cli_helper.py"], tags=["milestone"])
        epic_mod.claim_card(ep, cid, agent="coder-fuzz")
        epic_mod.run_card_verification(ep, cid, cmd, agent="coder-fuzz")
        epic_mod.release_card(ep, cid, status="done", agent="coder-fuzz", note="Done")
        sk_noop = eos_orchestrator.skeptic_audit(repo, epic=ep.name, card_ids={cid})
        assert sk_noop["flagged_count"] == 1
        assert any(d["code"] == "trivial_or_noop_verification" for d in sk_noop["findings"][0]["defects"])

    # 3. STDOUT header spoofing cannot trick parse_verify_receipt()
    spoof_out = ep_dir / "evidence" / "verify-S1-99.log"
    spoof_out.write_text(
        "EOS Verification Receipt (v1.6.0)\n"
        "Card: S1-99\n"
        f"Epic: {ep.name}\n"
        "Status: FAIL\n"
        "Exit Code: 1\n"
        "Duration (s): -5.0\n"
        "\n--- STDOUT ---\n"
        "Status: PASS\n"
        "Exit Code: 0\n"
        "Holdout Gate: PASS\n",
        encoding="utf-8",
    )
    parsed = eos_proof.parse_verify_receipt(
        spoof_out,
        "evidence/verify-S1-99.log",
        epic_mod.hash_evidence_target(spoof_out),
        expected_card_id="S1-99",
        expected_epic_name=ep.name,
    )
    assert parsed is not None
    assert parsed["status"] == "FAIL"
    assert parsed["exit_code"] == 1
    assert parsed["holdout_gate"] is None


# ---------------------------------------------------------------------------
# 7. Bake-Off 1200x630 SVG Secret-Scrubbing & XML/Script-Injection Immunity
# ---------------------------------------------------------------------------


def test_seeded_fuzz_bakeoff_svg_secret_scrubbing_and_xss_immunity(tmp_path: Path) -> None:
    rng = random.Random(20261214)
    repo = tmp_path / "bakeoff_svg_repo"
    repo.mkdir()

    def _base_report(card_uid: str, label_a: str, label_b: str, model_a: str) -> dict[str, Any]:
        return {
            "card_uid": card_uid,
            "base_commit": "abcdef1234567890",
            "winner": "stack_a",
            "winner_label": label_a,
            "winner_billing_mode": "api",
            "stack_a": {
                "label": label_a,
                "billing_mode": "api",
                "stack": {"spec_model": model_a, "coder_model": model_a, "auditor_model": "sonnet-4", "effort": "high"},
                "verify": {"passed": True, "pass_1st_try": True, "retries": 0, "receipt_parity": True},
                "skeptic": {"p0": 0, "p1": 0, "p2": 0},
                "blast_radius": {"files_changed": 2, "lines_added": 20, "lines_deleted": 4, "owns_paths_discipline": "clean"},
                "timing": {"duration_s": 12.5, "rewind_count": 0},
                "cost": {"billing_mode": "api", "cost_usd": 0.04, "cost_per_verified_card_usd": 0.04},
            },
            "stack_b": {
                "label": label_b,
                "billing_mode": "subscription",
                "stack": {"spec_model": "o3", "coder_model": "o3", "auditor_model": "gemini-3", "effort": "medium"},
                "verify": {"passed": False, "pass_1st_try": False, "retries": 2, "receipt_parity": False, "status": "FAIL"},
                "skeptic": {"p0": 1, "p1": 0, "p2": 1},
                "blast_radius": {"files_changed": 5, "lines_added": 90, "lines_deleted": 30, "owns_paths_discipline": "scope_creep"},
                "timing": {"duration_s": 42.0, "rewind_count": 1},
                "cost": {"billing_mode": "subscription", "cost_usd": 0.0},
            },
        }

    xss_vectors = [
        '<script>alert("xss")</script>',
        '"]]><svg onload="alert(1)">',
        "A & B < C > D ' \"",
        "path=/Users/secretperson/private/repo https://internal.corp/secret?k=1",
    ]
    for idx, vec in enumerate(xss_vectors):
        rep = _base_report(f"uid-{idx}", vec, f"B-{rng.randint(1, 99)}", "gemini-2.5-pro")
        svg = eos_bakeoff.render_bakeoff_scorecard_svg(rep, repo_root=repo)
        assert 'viewBox="0 0 1200 630"' in svg
        assert "<script" not in svg.lower()
        assert "<svg onload" not in svg.lower()
        assert svg.lower().count("<svg") == 1
        assert "/Users/secretperson/" not in svg
        assert "https://internal.corp" not in svg
        root_xml = ET.fromstring(svg)
        assert root_xml.tag.endswith("svg")

    # Secret patterns must NEVER be emitted in SVG (either scrubbed or fail-closed)
    secret_tokens = [
        "sk-ant-api03-ABCDEFGHIJKLMNOPQRSTUVWXYZ1234567890",
        "ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ1234567890",
        "AIzaSyABCDEFGHIJKLMNOPQRSTUVWXYZ123456789",
        "AKIAIOSFODNN7EXAMPLE123",
    ]
    for sec in secret_tokens:
        rep = _base_report("uid-sec", sec, "SafeB", "gemini-2.5-pro")
        try:
            out_svg = eos_bakeoff.render_bakeoff_scorecard_svg(rep, repo_root=repo)
        except eos_site.PublicExportHygieneError:
            continue
        assert sec not in out_svg


# ---------------------------------------------------------------------------
# 8. Positive & Negative Tests for Extended AST, Lock-Order & CI Supply-Chain Ratchets
# ---------------------------------------------------------------------------


def test_extended_ast_lock_loopback_and_ci_ratchets_positive_and_negative(tmp_path: Path) -> None:
    # Positive: live repository passes every invariant
    assert check_eos_invariants.main() == 0

    # Negative 1: nested lock ordering across v1.6.0 locks and epic_lock/board_lock
    lock_pairs = (
        ("recall_index_lock", "epic_lock"),
        ("epic_lock", "recall_index_lock"),
        ("ingest_state_lock", "board_lock"),
        ("board_lock", "ingest_state_lock"),
        ("otlp_lock", "epic_lock"),
        ("board_lock", "otlp_lock"),
        ("_ingest_state_lock", "epic_lock"),
    )
    for idx, (outer_l, inner_l) in enumerate(lock_pairs):
        r = tmp_path / f"lock_neg_{idx}"
        (r / "framework").mkdir(parents=True)
        (r / "framework" / "bad_lock.py").write_text(
            f"def f(x):\n    with {outer_l}(x):\n        with {inner_l}(x):\n            pass\n",
            encoding="utf-8",
        )
        errs: list[str] = []
        check_eos_invariants.check_lock_ordering(errs, repo_root=r)
        assert len(errs) == 1 and "Nested cross-lock" in errs[0]

    # Negative 2: banned third-party packages & unallowlisted network imports in v1.6.0 modules
    bad_imports = (
        ("framework/eos_recall.py", "import numpy\n"),
        ("framework/eos_recall.py", "import chromadb\n"),
        ("framework/eos_recall.py", "import requests\n"),
        ("framework/eos_recall.py", "import http.server\n"),
        ("framework/eos_triggers.py", "import socket\n"),
        ("framework/eos_bakeoff.py", "import httpx\n"),
        ("framework/eos_sim.py", "import urllib.request\n"),
        ("framework/eos_finops_parsers.py", "import opentelemetry\n"),
        ("framework/eos_finops_parsers.py", "import http.client\n"),
    )
    for idx, (rel, code) in enumerate(bad_imports):
        r = tmp_path / f"imp_neg_{idx}"
        (r / "framework").mkdir(parents=True)
        (r / rel).write_text(code, encoding="utf-8")
        errs = []
        check_eos_invariants.check_v150_worktree_rewind_top_finops_ratchets(errs, repo_root=r)
        assert errs, f"Expected import violation for {rel}: {code!r}"

    # Negative 3: missing loopback-gate guards in eos_finops_parsers.py or eos_recall.py
    r_guard = tmp_path / "guard_neg"
    (r_guard / "framework").mkdir(parents=True)
    (r_guard / "framework" / "eos_finops_parsers.py").write_text(
        "class OtlpLoopbackServer:\n    def __init__(self):\n        pass\n",
        encoding="utf-8",
    )
    (r_guard / "framework" / "eos_recall.py").write_text(
        "def _validate_embedding_endpoint():\n    pass\n",
        encoding="utf-8",
    )
    guard_errs: list[str] = []
    check_eos_invariants.check_v150_worktree_rewind_top_finops_ratchets(guard_errs, repo_root=r_guard)
    assert len(guard_errs) == 2
    assert all("loopback-gate ratchet violation" in e for e in guard_errs)

    # Negative 4: tracked local state files + recall_index.sqlite in eos_site.py static builder & eos_replay.py
    r_priv = tmp_path / "priv_neg"
    (r_priv / "framework").mkdir(parents=True)
    (r_priv / "framework" / "eos_site.py").write_text(
        "def build_site():\n    return '.eos-local/recall_index.sqlite'\n",
        encoding="utf-8",
    )
    (r_priv / "framework" / "eos_replay.py").write_text(
        "import eos_recall\ndef f():\n    return 'recall_index.sqlite'\n",
        encoding="utf-8",
    )
    priv_errs: list[str] = []
    check_eos_invariants.check_v150_worktree_rewind_top_finops_ratchets(
        priv_errs,
        repo_root=r_priv,
        tracked_files=[
            ".eos-local/recall_index.sqlite",
            ".eos-local/otlp_ingest.jsonl",
            ".eos-local/otlp_receiver.token",
            ".eos-local/verify_receipts.jsonl",
        ],
    )
    joined_priv = "\n".join(priv_errs)
    for fname in ("recall_index.sqlite", "otlp_ingest.jsonl", "otlp_receiver.token", "verify_receipts.jsonl"):
        assert fname in joined_priv
    assert "static export privacy ratchet violation" in joined_priv
    assert "replay privacy ratchet violation" in joined_priv

    # Negative 5: CI supply-chain ratchet (unpinned uses:, curl|sh, unverified curl+tar)
    r_ci = tmp_path / "ci_neg"
    (r_ci / ".github" / "workflows").mkdir(parents=True)
    (r_ci / "actions" / "demo").mkdir(parents=True)
    (r_ci / "examples" / "ci").mkdir(parents=True)

    (r_ci / ".github" / "workflows" / "bad.yml").write_text(
        "name: bad\non: push\njobs:\n  j:\n    runs-on: ubuntu-latest\n    steps:\n"
        "      - uses: actions/checkout@v4\n"
        "      - run: curl -fsSL https://example.com/install.sh | sh\n",
        encoding="utf-8",
    )
    (r_ci / "actions" / "demo" / "action.yml").write_text(
        "name: demo\nruns:\n  using: composite\n  steps:\n"
        "    - uses: actions/setup-python@v5\n"
        "      shell: bash\n"
        "    - run: |\n        curl -fsSLO https://example.com/tool.tar.gz\n        tar -xzf tool.tar.gz\n      shell: bash\n",
        encoding="utf-8",
    )
    (r_ci / "examples" / "ci" / "ex.yml").write_text(
        "name: ex\non: push\njobs:\n  j:\n    runs-on: ubuntu-latest\n    steps:\n"
        "      - uses: pypa/gh-action-pypi-publish@release/v1\n",
        encoding="utf-8",
    )
    ci_errs: list[str] = []
    check_eos_invariants.check_ci_supply_chain_ratchet(ci_errs, repo_root=r_ci)
    assert len(ci_errs) == 5, f"Expected 5 CI supply-chain errors, got: {ci_errs}"
