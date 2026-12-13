"""Tests for EOS v1.4.0 Doctor checks (DOC-10 Wave 1, DOC-13, DOC-14) and cns_backlog bare-ID overlap fix."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (str(FRAMEWORK), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cns_backlog  # noqa: E402
import cns_clients  # noqa: E402
import cns_config  # noqa: E402
import cns_doctor  # noqa: E402
from cns_version import CNS_VERSION  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402
import install_plugin as install_plugin_mod  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("CNS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("CNS_AGENT_ID", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    epic_mod.clear_path_caches()
    return fake_home


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_clean_repo(tmp_path: Path, name: str = "proj") -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    install_mod.install(repo, with_starter=True)
    (repo / ".gitignore").write_text(
        "\n".join(cns_doctor.REQUIRED_GITIGNORE_ENTRIES) + "\n",
        encoding="utf-8",
    )
    (repo / "AGENTS.md").write_text(
        f"# Project Rules\nRead eos/CNS_AGENT_RULES.md (EOS v{CNS_VERSION}).\n",
        encoding="utf-8",
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "Clean EOS baseline")
    return repo


# ---------------------------------------------------------------------------
# DOC-10: Wave 1 plugin staleness (opencode, cline, roo)
# ---------------------------------------------------------------------------


def test_doc10_wave1_plugins_detects_stale_and_clears_after_upgrade(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = _init_clean_repo(tmp_path, "doc10_wave1")
    fake_home = tmp_path / "wave1_home"
    fake_home.mkdir()

    # Absent Wave 1 directories -> zero DOC-10 findings and zero directories created
    rep_empty = cns_doctor.run_doctor(repo, include_global=True, check_epics=False, home_dir=fake_home)
    assert not any(f["code"] == "DOC-10" for f in rep_empty["findings"])
    assert not (fake_home / ".config" / "opencode").exists()
    assert not (fake_home / ".cline").exists()
    assert not (fake_home / ".roo").exists()

    # Seed stale stamped opencode, un-stamped legacy cline, and stale stamped roo
    oc_dir = fake_home / ".config" / "opencode"
    oc_dir.mkdir(parents=True)
    (oc_dir / ".eos-plugin.json").write_text(
        '{"name": "eos", "target": "opencode", "version": "1.2.0"}\n',
        encoding="utf-8",
    )

    cl_dir = fake_home / ".cline"
    (cl_dir / "skills" / "cns-workflow").mkdir(parents=True)
    (cl_dir / "skills" / "cns-workflow" / "SKILL.md").write_text("# legacy\n", encoding="utf-8")
    (cl_dir / "cns-mcp.snippet.json").write_text('{"mcpServers": {}}\n', encoding="utf-8")

    roo_dir = fake_home / ".roo"
    roo_dir.mkdir(parents=True)
    (roo_dir / ".eos-plugin.json").write_text(
        '{"name": "eos", "target": "roo", "version": "1.3.0"}\n',
        encoding="utf-8",
    )

    rep_stale = cns_doctor.run_doctor(repo, include_global=True, check_epics=False, home_dir=fake_home)
    doc10 = [f for f in rep_stale["findings"] if f["code"] == "DOC-10"]
    assert len(doc10) == 1
    assert doc10[0]["severity"] == "warning"
    for target in ("opencode", "cline", "roo"):
        assert target in doc10[0]["summary"]

    # PermissionError on .config/opencode does not crash run_doctor
    orig_is_file = Path.is_file

    def _mock_perm_err(self: Path) -> bool:
        if "opencode" in self.parts:
            raise PermissionError("sandbox denied opencode")
        return orig_is_file(self)

    monkeypatch.setattr(Path, "is_file", _mock_perm_err)
    rep_perm = cns_doctor.run_doctor(repo, include_global=True, check_epics=False, home_dir=fake_home)
    assert rep_perm["ok"] is True
    assert any("opencode" in s for s in rep_perm["skipped_global_paths"])
    monkeypatch.undo()

    # Upgrading installed plugins clears DOC-10 without creating unused IDE dirs
    up_res = install_plugin_mod.upgrade_installed_plugins(home_dir=fake_home)
    assert up_res["ok"] is True
    assert set(up_res["targets"]) == {"opencode", "cline", "roo"}
    assert not (fake_home / ".cursor").exists()
    assert not (fake_home / ".codex").exists()

    rep_clean = cns_doctor.run_doctor(repo, include_global=True, check_epics=False, home_dir=fake_home)
    assert not any(f["code"] == "DOC-10" for f in rep_clean["findings"])

    # Newer installed version does not trigger DOC-10
    (roo_dir / ".eos-plugin.json").write_text(
        '{"name": "eos", "target": "roo", "version": "9.9.9"}\n',
        encoding="utf-8",
    )
    rep_newer = cns_doctor.run_doctor(repo, include_global=True, check_epics=False, home_dir=fake_home)
    assert not any(f["code"] == "DOC-10" for f in rep_newer["findings"])


# ---------------------------------------------------------------------------
# DOC-13: GitHub workflow security & shallow-checkout hygiene
# ---------------------------------------------------------------------------


def test_doc13_skips_unrelated_workflows_when_bridge_disabled(tmp_path: Path) -> None:
    repo = _init_clean_repo(tmp_path, "doc13_skip")
    wf_dir = repo / ".github" / "workflows"
    wf_dir.mkdir(parents=True)
    (wf_dir / "lint.yml").write_text(
        "name: Lint\n"
        "on: [pull_request]\n"
        "jobs:\n"
        "  lint:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - uses: actions/checkout@v4\n"
        "      - run: echo ok\n",
        encoding="utf-8",
    )
    rep = cns_doctor.run_doctor(repo, include_global=False, check_epics=False)
    assert not any(f["code"] == "DOC-13" for f in rep["findings"])


def test_doc13_catches_pwn_request_shell_injection_and_shallow_checkout(tmp_path: Path) -> None:
    repo = _init_clean_repo(tmp_path, "doc13_bad")
    wf_dir = repo / ".github" / "workflows"
    wf_dir.mkdir(parents=True)

    # 1. pull_request_target + checkout of github.event.pull_request.head.* (even in non-eos workflow when github_bridge enabled)
    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg_path.write_text(cfg_path.read_text(encoding="utf-8") + "\nmodules: [github_bridge]\n", encoding="utf-8")
    (wf_dir / "unsafe-prt.yml").write_text(
        "name: Unsafe PRT\n"
        "on:\n"
        "  pull_request_target:\n"
        "    types: [opened, synchronize]\n"
        "jobs:\n"
        "  build:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - uses: actions/checkout@v4\n"
        "        with:\n"
        "          ref: ${{ github.event.pull_request.head.sha }}\n"
        "      - run: make test\n",
        encoding="utf-8",
    )

    # 2. Inline ${{ github.event.* }} inside run: of an EOS workflow
    (wf_dir / "eos-unsafe-run.yaml").write_text(
        "name: EOS Unsafe Run\n"
        "on: [issues]\n"
        "jobs:\n"
        "  bridge:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - uses: actions/checkout@v4\n"
        "        with:\n"
        "          fetch-depth: 0\n"
        "      - name: Unsafe interpolation\n"
        "        run: python3 eos/epic.py gh import-issue --title \"${{ github.event.issue.title }}\"\n",
        encoding="utf-8",
    )

    # 3. Missing fetch-depth: 0 on EOS diff/proof/validation workflow
    (wf_dir / "eos-shallow-proof.yml").write_text(
        "name: EOS Shallow Proof\n"
        "on: [pull_request]\n"
        "jobs:\n"
        "  proof:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - uses: actions/checkout@v4\n"
        "      - run: python3 eos/epic.py gh check-pr --strict\n",
        encoding="utf-8",
    )

    rep = cns_doctor.run_doctor(repo, include_global=False, check_epics=False)
    assert rep["ok"] is False
    doc13 = [f for f in rep["findings"] if f["code"] == "DOC-13"]
    cats = {f["category"]: f for f in doc13}
    assert "workflow_pwn_request" in cats
    assert cats["workflow_pwn_request"]["severity"] == "error"
    assert "unsafe-prt.yml" in cats["workflow_pwn_request"]["path"]

    assert "workflow_shell_injection" in cats
    assert cats["workflow_shell_injection"]["severity"] == "error"
    assert "eos-unsafe-run.yaml" in cats["workflow_shell_injection"]["path"]

    assert "workflow_shallow_checkout" in cats
    assert cats["workflow_shallow_checkout"]["severity"] == "warning"
    assert "eos-shallow-proof.yml" in cats["workflow_shallow_checkout"]["path"]

    # 4. pull_request_target + checkout of ${{ github.head_ref }} -> MUST also be caught by DOC-13!
    repo2 = _init_clean_repo(tmp_path, "doc13_head_ref")
    wf_dir2 = repo2 / ".github" / "workflows"
    wf_dir2.mkdir(parents=True)
    (wf_dir2 / "eos-prt-head-ref.yml").write_text(
        "name: EOS Unsafe Head Ref\n"
        "on: pull_request_target\n"
        "jobs:\n"
        "  build:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - uses: actions/checkout@v4\n"
        "        with:\n"
        "          ref: ${{ github.head_ref }}\n"
        "      - run: echo ok\n",
        encoding="utf-8",
    )
    rep2 = cns_doctor.run_doctor(repo2, include_global=False, check_epics=False)
    assert rep2["ok"] is False
    doc13_2 = [f for f in rep2["findings"] if f["code"] == "DOC-13" and f["category"] == "workflow_pwn_request"]
    assert len(doc13_2) == 1
    assert "eos-prt-head-ref.yml" in doc13_2[0]["path"]


def test_doc13_passes_clean_workflows_and_reusable_caller(tmp_path: Path) -> None:
    repo = _init_clean_repo(tmp_path, "doc13_clean")
    wf_dir = repo / ".github" / "workflows"
    wf_dir.mkdir(parents=True)

    # Safe workflow with env: passing, fetch-depth: 0, and comments mentioning anti-patterns
    (wf_dir / "cns-validate.yml").write_text(
        "# Never use pull_request_target or inline ${{ github.event.issue.title }} in run:\n"
        "name: EOS Validation\n"
        "on: [pull_request]\n"
        "jobs:\n"
        "  validate:\n"
        "    runs-on: ubuntu-latest\n"
        "    env:\n"
        "      GH_PR_JSON: ${{ toJson(github.event.pull_request) }}\n"
        "    steps:\n"
        "      - uses: actions/checkout@v4\n"
        "        with:\n"
        "          fetch-depth: 0\n"
        "      - run: python3 eos/epic.py stale --strict\n",
        encoding="utf-8",
    )
    # 5-line reusable workflow caller (no steps / no actions/checkout) -> zero false warnings
    (wf_dir / "cns-pr-proof.yml").write_text(
        "name: Verified by EOS\n"
        "on:\n"
        "  pull_request:\n"
        "    types: [opened, synchronize]\n"
        "jobs:\n"
        "  eos-proof:\n"
        "    uses: swarmcns/swarmcns/.github/workflows/cns-pr-proof-reusable.yml@v1\n",
        encoding="utf-8",
    )

    rep = cns_doctor.run_doctor(repo, include_global=False, check_epics=False)
    assert rep["ok"] is True
    assert not any(f["code"] == "DOC-13" for f in rep["findings"])


# ---------------------------------------------------------------------------
# DOC-14: Reversible marker integrity & ephemeral uvx/pipx tool_path hygiene
# ---------------------------------------------------------------------------


def test_doc14_catches_malformed_markers_and_ephemeral_tool_path(tmp_path: Path) -> None:
    repo = _init_clean_repo(tmp_path, "doc14_bad")

    # Malformed marker variations across supported rule files
    (repo / "CLAUDE.md").write_text(
        f"# Claude Rules\n{cns_clients.CNS_MARKER_START}\nMissing end marker\n",
        encoding="utf-8",
    )
    (repo / ".roo" / "rules").mkdir(parents=True)
    (repo / ".roo" / "rules" / "eos.md").write_text(
        f"{cns_clients.CNS_MARKER_END}\nReversed order\n{cns_clients.CNS_MARKER_START}\n",
        encoding="utf-8",
    )
    (repo / "opencode.md").write_text(
        f"{cns_clients.CNS_MARKER_START}\n{cns_clients.CNS_MARKER_START}\nNested\n{cns_clients.CNS_MARKER_END}\n",
        encoding="utf-8",
    )

    # Ephemeral uvx/pipx/temp tool_path in cns/cns_repo_config.yaml
    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg_path.write_text(
        cfg_path.read_text(encoding="utf-8").replace(
            "tool_path: cns/epic.py",
            "tool_path: ~/.cache/uv/archive-v0/abc123/bin/cns",
        ),
        encoding="utf-8",
    )

    rep = cns_doctor.run_doctor(repo, include_global=False, check_epics=False)
    assert rep["ok"] is False
    doc14 = [f for f in rep["findings"] if f["code"] == "DOC-14"]
    marker_hits = {f["path"] for f in doc14 if f["category"] == "malformed_eos_markers"}
    assert marker_hits == {"CLAUDE.md", ".roo/rules/eos.md", "opencode.md"}
    assert all(f["severity"] == "error" for f in doc14)

    tp_hits = [f for f in doc14 if f["category"] == "ephemeral_tool_path"]
    assert len(tp_hits) == 1
    assert tp_hits[0]["path"] == "cns/cns_repo_config.yaml"
    assert "cns/epic.py" in tp_hits[0]["recommendation"]
    assert "~/.cns/bin/cns" in tp_hits[0]["recommendation"]

    # Also test other ephemeral markers (/tmp/, /pipx/venvs/, /var/folders/) in root cns_repo_config.yaml
    for bad_tp in (
        "/tmp/uvx-run/eos",
        "~/.local/pipx/venvs/cns/bin/eos",
        "/var/folders/xx/abc/T/uvx/eos",
    ):
        (repo / "cns_repo_config.yaml").write_text(f"tool_path: {bad_tp}\n", encoding="utf-8")
        rep_tp = cns_doctor.run_doctor(repo, include_global=False, check_epics=False)
        assert any(
            f["code"] == "DOC-14"
            and f["category"] == "ephemeral_tool_path"
            and f["path"] == "cns_repo_config.yaml"
            for f in rep_tp["findings"]
        ), f"Expected DOC-14 ephemeral_tool_path for {bad_tp!r}"


def test_doc14_passes_valid_markers_and_durable_tool_paths(tmp_path: Path) -> None:
    repo = _init_clean_repo(tmp_path, "doc14_clean")
    (repo / ".clinerules").write_text(
        cns_clients.apply_marker_rule("User rules first.\n", "EOS block body."),
        encoding="utf-8",
    )
    (repo / ".cursor" / "rules").mkdir(parents=True)
    (repo / ".cursor" / "rules" / "eos.mdc").write_text(
        cns_clients.apply_marker_rule("", "Cursor EOS rule."),
        encoding="utf-8",
    )

    for durable_tp in ("cns/epic.py", "eos/epic.py", "~/.cns/bin/cns", "~/.eos/bin/eos"):
        cfg_path = repo / "cns" / "cns_repo_config.yaml"
        lines = [ln for ln in cfg_path.read_text(encoding="utf-8").splitlines() if not ln.startswith("tool_path:")]
        lines.append(f"tool_path: {durable_tp}")
        cfg_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        rep = cns_doctor.run_doctor(repo, include_global=False, check_epics=False)
        assert rep["ok"] is True
        assert not any(f["code"] == "DOC-14" for f in rep["findings"])


def test_real_eos_repo_has_zero_doc13_and_doc14_findings() -> None:
    rep = cns_doctor.run_doctor(ROOT, include_global=False, check_epics=False)
    assert rep["ok"] is True, rep["findings"]
    assert not any(f["code"] in ("DOC-13", "DOC-14") for f in rep["findings"]), rep["findings"]


# ---------------------------------------------------------------------------
# cns_backlog.py: bare S2-01 vs qualified EPIC/S2-01 vs global IDE-NN
# ---------------------------------------------------------------------------


def test_cns_backlog_ignores_bare_stage_ids_across_epics_but_matches_qualified_and_ide_ids(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "backlog_overlap_repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")

    shipped_dir = repo / "specs" / "EPIC_001_EOS"
    eco_dir = repo / "specs" / "EPIC_025_ECO"
    ide_dir = repo / "specs" / "DEFERRED" / "EPIC_002_IDE"

    epic_mod.init_epic(shipped_dir, "EPIC_001_EOS", "Core EOS", scope="Core epic")
    epic_mod.init_epic(eco_dir, "EPIC_025_ECO", "Ecosystem Connectors", scope="Ecosystem epic")
    epic_mod.init_epic(ide_dir, "EPIC_002_IDE", "Deferred Ideas", scope="Idea backlog")

    shipped_ep = epic_mod.load_epic(shipped_dir)
    eco_ep = epic_mod.load_epic(eco_dir)
    ide_ep = epic_mod.load_epic(ide_dir)

    # Shipped epic has its OWN S2-01 done card, and mentions bare S2-01 & EPIC_001_EOS/S2-01
    epic_mod.new_card(
        shipped_ep,
        "S2-01",
        "Core Dashboard Shell",
        "S2",
        scope="Completed S2-01 and EPIC_001_EOS/S2-01 dashboard work.",
        status="done",
        tags=["dashboard"],
    )
    # Deferred card in EPIC_025_ECO also named S2-01 (unrelated topic)
    epic_mod.new_card(
        eco_ep,
        "S2-01",
        "Wave 2 Goose Preset",
        "S2",
        scope="Future goose preset work.",
        status="deferred",
        tags=["goose"],
    )
    # Deferred global backlog cards IDE-15 and IDE-16
    epic_mod.new_card(
        ide_ep,
        "IDE-15",
        "PR Proof Packet",
        "IDE",
        scope="PR proof packet.",
        status="deferred",
        tags=["pr-proof"],
    )
    epic_mod.new_card(
        ide_ep,
        "IDE-16",
        "Repo X-Ray Init",
        "IDE",
        scope="X-Ray onboarding.",
        status="deferred",
        tags=["onboarding"],
    )

    # Mark EPIC_001_EOS complete
    epic_md = shipped_ep.eos / "EPIC.md"
    epic_md.write_text(epic_md.read_text(encoding="utf-8").replace("status: active", "status: complete", 1), encoding="utf-8")
    epic_mod.render_epic(shipped_ep)
    epic_mod.render_epic(eco_ep)
    epic_mod.render_epic(ide_ep)

    # 1. Bare S2-01 in EPIC_001_EOS must NOT falsely flag EPIC_025_ECO/S2-01!
    rep1 = cns_backlog.audit_backlog_reconciliation(repo, strict=True, epic_mod=epic_mod)
    assert rep1["ok"] is True
    assert rep1["shipped_overlap"] == [], rep1["shipped_overlap"]

    # 2. Bare IDE-15 in EPIC_001_EOS DOES flag EPIC_002_IDE/IDE-15, and qualified EPIC_002_IDE/IDE-16 DOES flag IDE-16
    epic_mod.new_card(
        shipped_ep,
        "S2-02",
        "Shipped Integrations",
        "S2",
        scope="Implemented IDE-15 and EPIC_002_IDE/IDE-16.",
        status="done",
    )
    rep2 = cns_backlog.audit_backlog_reconciliation(repo, strict=True, epic_mod=epic_mod)
    uids2 = {ov["uid"] for ov in rep2["shipped_overlap"]}
    assert uids2 == {"EPIC_002_IDE/IDE-15", "EPIC_002_IDE/IDE-16"}

    # 3. Qualified EPIC_025_ECO/S2-01 in EPIC_001_EOS DOES flag EPIC_025_ECO/S2-01
    epic_mod.new_card(
        shipped_ep,
        "S2-03",
        "Shipped Goose Preset",
        "S2",
        scope="Absorbed EPIC_025_ECO/S2-01.",
        status="done",
    )
    rep3 = cns_backlog.audit_backlog_reconciliation(repo, strict=True, epic_mod=epic_mod)
    uids3 = {ov["uid"] for ov in rep3["shipped_overlap"]}
    assert uids3 == {"EPIC_002_IDE/IDE-15", "EPIC_002_IDE/IDE-16", "EPIC_025_ECO/S2-01"}


def test_real_eos_repo_backlog_reconciliation_has_zero_false_positives() -> None:
    rep = cns_backlog.audit_backlog_reconciliation(ROOT, strict=True, epic_mod=epic_mod)
    assert rep["ok"] is True, rep["errors"]
    assert rep["errors"] == []
    assert rep["shipped_overlap"] == [], rep["shipped_overlap"]



def test_doc13_catches_shallow_checkout_on_core_check_pr(tmp_path: Path) -> None:
    repo = tmp_path / "doc13_core_check_pr"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    wf = repo / ".github" / "workflows" / "ci.yml"
    wf.parent.mkdir(parents=True, exist_ok=True)
    wf.write_text(
        "name: EOS Core Check PR\n"
        "on: [pull_request]\n"
        "jobs:\n"
        "  proof:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - uses: actions/checkout@v4\n"
        "      - run: python3 eos/epic.py check-pr --strict\n",
        encoding="utf-8",
    )
    issues = cns_doctor._scan_github_workflow_hygiene(repo)
    codes = [i.get("code") for i in issues]
    assert "DOC-13" in codes
    assert any("fetch-depth: 0" in str(i) for i in issues)


def test_doc13_universal_self_referenced_action_tag_check(tmp_path: Path) -> None:
    # 1. Consuming repo with origin=https://github.com/acme/my-action.git referencing acme/my-action@v1
    #    with no local v1 tag/branch and no release maintainer -> DOC-13 WARN
    repo = _init_clean_repo(tmp_path, "doc13_self_tag_warn")
    _git(repo, "remote", "add", "origin", "https://github.com/acme/my-action.git")
    wf_dir = repo / ".github" / "workflows"
    wf_dir.mkdir(parents=True)
    (wf_dir / "ci.yml").write_text(
        "name: CI\n"
        "on: [pull_request]\n"
        "jobs:\n"
        "  test:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - uses: actions/checkout@v4\n"
        "      - uses: Acme/My-Action@v1\n"
        "      - uses: acme/my-action@11bd71901bbe5b1630ceea73d27597364c9af683\n",
        encoding="utf-8",
    )
    ex_dir = repo / "examples" / "ci"
    ex_dir.mkdir(parents=True)
    (ex_dir / "caller.yml").write_text(
        "name: Caller\n"
        "on: [pull_request]\n"
        "jobs:\n"
        "  call:\n"
        "    uses: acme/my-action/.github/workflows/reusable.yml@v1\n",
        encoding="utf-8",
    )

    rep_warn = cns_doctor.run_doctor(repo, include_global=False, check_epics=False)
    self_warns = [
        f
        for f in rep_warn["findings"]
        if f["code"] == "DOC-13" and f["category"] == "workflow_unresolved_self_ref"
    ]
    assert len(self_warns) == 2
    assert all(f["severity"] == "warning" for f in self_warns)
    assert {f["path"] for f in self_warns} == {".github/workflows/ci.yml", "examples/ci/caller.yml"}
    assert all("@v1" in f["summary"] or "`v1`" in f["summary"] for f in self_warns)

    # 2. Once local v1 tag exists -> DOC-13 OK (0 unresolved self-ref warnings)
    _git(repo, "tag", "v1")
    rep_tag_ok = cns_doctor.run_doctor(repo, include_global=False, check_epics=False)
    assert not any(f["code"] == "DOC-13" for f in rep_tag_ok["findings"]), rep_tag_ok["findings"]

    # 3. SSH origin git@github.com:acme/my-action.git with release.yml maintaining floating major tag -> DOC-13 OK
    repo_rel = _init_clean_repo(tmp_path, "doc13_self_tag_release_ok")
    _git(repo_rel, "remote", "add", "origin", "git@github.com:acme/my-action.git")
    wf_rel_dir = repo_rel / ".github" / "workflows"
    wf_rel_dir.mkdir(parents=True)
    (wf_rel_dir / "ci.yml").write_text(
        "name: CI\n"
        "on: [pull_request]\n"
        "jobs:\n"
        "  test:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - uses: acme/my-action/actions/check@v1\n",
        encoding="utf-8",
    )
    (wf_rel_dir / "release.yml").write_text(
        "name: Release\n"
        "on:\n"
        "  push:\n"
        "    tags: ['v*.*.*']\n"
        "jobs:\n"
        "  release:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - name: Update floating major tag\n"
        "        run: |\n"
        "          MAJOR=${GITHUB_REF_NAME%%.*}\n"
        "          git tag -f \"$MAJOR\"\n"
        "          git push -f origin \"refs/tags/$MAJOR\"\n",
        encoding="utf-8",
    )
    rep_rel_ok = cns_doctor.run_doctor(repo_rel, include_global=False, check_epics=False)
    assert not any(f["code"] == "DOC-13" for f in rep_rel_ok["findings"]), rep_rel_ok["findings"]
