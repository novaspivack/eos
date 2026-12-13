"""Tests for tag-triggered Release workflow and PyPI/MCP release chaining."""
from __future__ import annotations

import io
import json
import re
import sys
import urllib.error
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (str(FRAMEWORK), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import check_cns_invariants  # noqa: E402
import cns_doctor  # noqa: E402

RELEASE_WF = ROOT / ".github" / "workflows" / "release.yml"
PUBLISH_PYPI_WF = ROOT / ".github" / "workflows" / "publish-pypi.yml"
PUBLISH_MCP_WF = ROOT / ".github" / "workflows" / "publish-mcp.yml"
PINNED_SHA_USES_RE = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")


def _extract_embedded_python(run_script: str) -> str:
    m = re.search(r"python3?\s+- <<'PY'\n(.*?)\n\s*PY\b", run_script, re.DOTALL)
    assert m, "Could not locate embedded python heredoc in run script"
    raw_lines = m.group(1).splitlines()
    non_empty = [ln for ln in raw_lines if ln.strip()]
    indent = min(len(ln) - len(ln.lstrip(" ")) for ln in non_empty)
    return "\n".join(ln[indent:] if len(ln) >= indent else "" for ln in raw_lines) + "\n"


def _load_release_module() -> dict[str, Any]:
    doc = yaml.safe_load(RELEASE_WF.read_text(encoding="utf-8"))
    steps = doc["jobs"]["release"]["steps"]
    publish_step = next(st for st in steps if "Publish GitHub Release" in str(st.get("name") or ""))
    src = _extract_embedded_python(str(publish_step["run"]))
    ns: dict[str, Any] = {"__name__": "release_workflow_step"}
    exec(compile(src, str(RELEASE_WF), "exec"), ns)  # noqa: S102
    return ns


def test_release_and_publish_pypi_workflow_schemas_and_security_invariants() -> None:
    assert RELEASE_WF.is_file(), f"Missing {RELEASE_WF}"
    assert PUBLISH_PYPI_WF.is_file(), f"Missing {PUBLISH_PYPI_WF}"

    rel_raw = RELEASE_WF.read_text(encoding="utf-8")
    pypi_raw = PUBLISH_PYPI_WF.read_text(encoding="utf-8")
    rel_doc = yaml.safe_load(rel_raw)
    pypi_doc = yaml.safe_load(pypi_raw)

    assert isinstance(rel_doc, dict)
    assert isinstance(pypi_doc, dict)

    # 1. Release workflow metadata, triggers, and least-privilege permissions
    assert rel_doc["name"] == "Release"
    rel_on = rel_doc.get("on", rel_doc.get(True))
    assert rel_on["push"]["tags"] == ["v*.*.*"]
    tag_input = rel_on["workflow_dispatch"]["inputs"]["tag"]
    assert tag_input["required"] is True
    assert tag_input["type"] == "string"
    assert "pull_request_target" not in rel_on
    assert rel_doc["permissions"] == {"contents": "read"}

    rel_job = rel_doc["jobs"]["release"]
    assert rel_job["permissions"] == {"contents": "write", "discussions": "write"}

    # 2. Publish-to-PyPI workflow triggers, conclusion guard, head_sha checkout, and skip-existing
    pypi_on = pypi_doc.get("on", pypi_doc.get(True))
    assert pypi_on["release"]["types"] == ["published"]
    assert "workflow_dispatch" in pypi_on
    assert pypi_on["workflow_run"] == {"workflows": ["Release"], "types": ["completed"]}
    assert pypi_doc["permissions"] == {"contents": "read"}

    build_job = pypi_doc["jobs"]["build-and-smoke"]
    assert (
        build_job["if"]
        == "${{ github.event_name != 'workflow_run' || github.event.workflow_run.conclusion == 'success' }}"
    )
    checkout_step = build_job["steps"][0]
    assert checkout_step["uses"].startswith("actions/checkout@")
    assert checkout_step["with"]["ref"] == "${{ github.event.workflow_run.head_sha || github.sha }}"

    publish_job = pypi_doc["jobs"]["publish-pypi"]
    pypi_publish_step = next(
        st for st in publish_job["steps"] if str(st.get("uses") or "").startswith("pypa/gh-action-pypi-publish@")
    )
    assert pypi_publish_step["with"]["skip-existing"] is True

    # 3. Every `uses:` action across both workflows is pinned to a 40-char commit SHA
    #    and ZERO `${{ github.event.* }}` or `${{ inputs.* }}` appear in `run:` scripts.
    for wf_path, doc in ((RELEASE_WF, rel_doc), (PUBLISH_PYPI_WF, pypi_doc)):
        for job_id, job in doc["jobs"].items():
            for idx, step in enumerate(job.get("steps") or []):
                uses = step.get("uses")
                if uses is not None:
                    assert PINNED_SHA_USES_RE.fullmatch(str(uses).strip()), (
                        f"Unpinned action in {wf_path} jobs.{job_id}.steps[{idx}]: {uses!r}"
                    )
                run_body = step.get("run")
                if isinstance(run_body, str):
                    assert "${{ github.event." not in run_body, (
                        f"Unsafe github.event.* interpolation in run: of {wf_path} jobs.{job_id}.steps[{idx}]"
                    )
                    assert "${{ inputs." not in run_body, (
                        f"Unsafe inputs.* interpolation in run: of {wf_path} jobs.{job_id}.steps[{idx}]"
                    )


def test_doc13_passes_on_repository_workflows() -> None:
    findings = cns_doctor._scan_github_workflow_hygiene(ROOT)
    rel_or_pypi = [
        f
        for f in findings
        if f.get("path") in {".github/workflows/release.yml", ".github/workflows/publish-pypi.yml"}
    ]
    assert rel_or_pypi == [], f"Unexpected DOC-13 findings: {rel_or_pypi}"
    assert not any(f.get("code") == "DOC-13" and f.get("severity") == "error" for f in findings), findings


def test_release_tag_validation_and_resolution() -> None:
    ns = _load_release_module()
    validate_release_tag = ns["validate_release_tag"]
    resolve_release_tag = ns["resolve_release_tag"]

    assert validate_release_tag("v1.5.0") == "v1.5.0"
    assert validate_release_tag(" v0.1.0 ") == "v0.1.0"
    assert resolve_release_tag("push", "refs/tags/v1.5.0".split("/")[-1], "") == "v1.5.0"
    assert resolve_release_tag("workflow_dispatch", "main", "v1.5.0") == "v1.5.0"

    for bad in ("", "1.5.0", "v1.5", "v1.5.0-rc1", "v1.5.0+build1", "v1.5.0; id", "v١.٢.٣"):
        with pytest.raises(ValueError, match="Invalid release tag"):
            validate_release_tag(bad)


def test_changelog_extraction_and_release_body_against_real_changelog() -> None:
    ns = _load_release_module()
    extract_changelog_section = ns["extract_changelog_section"]
    build_release_body = ns["build_release_body"]

    changelog_text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")

    heading_140, body_140 = extract_changelog_section(changelog_text, "1.4.0")
    assert heading_140 == "1.4.0 — 2026-12-09"
    assert "EOS Proof Packets" in body_140
    assert "## 1.3.2" not in body_140

    # Also verifies middle and final EOF sections extract cleanly without spillover
    heading_010, body_010 = extract_changelog_section(changelog_text, "0.1.0")
    assert heading_010.startswith("0.1.0")
    assert len(body_010) > 0

    release_body = build_release_body(changelog_text, "1.4.0", "swarmcns/swarmcns")
    assert "[![Verified by SwarmCNS](" in release_body
    assert "Verified by [SwarmCNS](https://github.com/swarmcns/swarmcns)" in release_body
    assert "## 1.4.0 — 2026-12-09" in release_body
    assert "CHANGELOG.md#140--2026-12-09" in release_body
    assert "### Sync Your Fork & Upgrade" in release_body
    assert "git fetch upstream && git merge upstream/main" in release_body
    assert "scripts/install.py --destination /path/to/your-repo --upgrade" in release_body
    assert "scripts/install_global.py --upgrade --upgrade-plugins" in release_body

    with pytest.raises(ValueError, match="99.99.99"):
        extract_changelog_section(changelog_text, "99.99.99")


def test_upsert_github_release_creates_and_updates_as_latest() -> None:
    ns = _load_release_module()
    upsert_github_release = ns["upsert_github_release"]

    calls: list[tuple[str, str, dict[str, Any] | None]] = []

    def fake_create_req(url: str, token: str, *, method: str = "GET", payload: dict[str, Any] | None = None) -> dict[str, Any]:
        calls.append((method, url, payload))
        if method == "GET":
            raise urllib.error.HTTPError(url, 404, "Not Found", hdrs=None, fp=io.BytesIO(b"{}"))
        return {"id": 101, "html_url": "https://github.com/swarmcns/swarmcns/releases/tag/v1.5.0"}

    res_create = upsert_github_release(
        "swarmcns/swarmcns", "v1.5.0", "body", "tok", request_fn=fake_create_req
    )
    assert res_create["id"] == 101
    assert calls[0][0] == "GET"
    assert calls[1][0] == "POST"
    assert calls[1][1].endswith("/repos/swarmcns/swarmcns/releases")
    assert calls[1][2]["make_latest"] == "true"
    assert calls[1][2]["draft"] is False
    assert calls[1][2]["prerelease"] is False

    update_calls: list[tuple[str, str, dict[str, Any] | None]] = []

    def fake_update_req(url: str, token: str, *, method: str = "GET", payload: dict[str, Any] | None = None) -> dict[str, Any]:
        update_calls.append((method, url, payload))
        if method == "GET":
            return {"id": 777}
        return {"id": 777, "html_url": "https://github.com/swarmcns/swarmcns/releases/tag/v1.5.0"}

    res_update = upsert_github_release(
        "swarmcns/swarmcns", "v1.5.0", "updated body", "tok", request_fn=fake_update_req
    )
    assert res_update["id"] == 777
    assert update_calls[1][0] == "PATCH"
    assert update_calls[1][1].endswith("/repos/swarmcns/swarmcns/releases/777")
    assert update_calls[1][2]["make_latest"] == "true"


def test_discussion_announcement_is_idempotent_across_paginated_comments() -> None:
    ns = _load_release_module()
    assert ns["DISCUSSION_NUMBER"] == 8
    post_discussion_announcement = ns["post_discussion_announcement"]
    build_discussion_comment = ns["build_discussion_comment"]

    comment_body = build_discussion_comment(
        tag="v1.5.0",
        repo="swarmcns/swarmcns",
        release_url="https://github.com/swarmcns/swarmcns/releases/tag/v1.5.0",
        heading_text="1.5.0 — 2026-12-09",
        section_body="- Automated release workflow.",
    )
    assert "releases/tag/v1.5.0" in comment_body
    assert "### Sync Your Fork & Upgrade" in comment_body

    # 1. Not yet posted (and v1.5.00 must NOT falsely match v1.5.0) -> posts mutation
    posted_mutations: list[dict[str, Any]] = []

    def fake_req_post(url: str, token: str, *, method: str = "GET", payload: dict[str, Any] | None = None) -> dict[str, Any]:
        assert url == "https://api.github.com/graphql"
        variables = (payload or {}).get("variables") or {}
        if "addDiscussionComment" in str((payload or {}).get("query")):
            posted_mutations.append(variables)
            return {"data": {"addDiscussionComment": {"comment": {"id": "C_NEW", "url": "https://example/c"}}}}
        assert variables.get("number") == 8
        return {
            "data": {
                "repository": {
                    "discussion": {
                        "id": "DISC_8",
                        "url": "https://github.com/swarmcns/swarmcns/discussions/8",
                        "comments": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [
                                {"id": "C_1", "body": "See https://github.com/swarmcns/swarmcns/releases/tag/v1.5.00"}
                            ],
                        },
                    }
                }
            }
        }

    res = post_discussion_announcement("swarmcns/swarmcns", "v1.5.0", comment_body, "tok", request_fn=fake_req_post)
    assert res == {"id": "C_NEW", "url": "https://example/c"}
    assert len(posted_mutations) == 1
    assert posted_mutations[0]["discussionId"] == "DISC_8"

    # 2. Already posted on page 2 -> skips addDiscussionComment
    def fake_req_skip(url: str, token: str, *, method: str = "GET", payload: dict[str, Any] | None = None) -> dict[str, Any]:
        variables = (payload or {}).get("variables") or {}
        assert "addDiscussionComment" not in str((payload or {}).get("query"))
        if variables.get("after") is None:
            return {
                "data": {
                    "repository": {
                        "discussion": {
                            "id": "DISC_8",
                            "url": "https://github.com/swarmcns/swarmcns/discussions/8",
                            "comments": {
                                "pageInfo": {"hasNextPage": True, "endCursor": "CUR_1"},
                                "nodes": [{"id": "C_1", "body": "Older v1.4.0 announcement"}],
                            },
                        }
                    }
                }
            }
        return {
            "data": {
                "repository": {
                    "discussion": {
                        "id": "DISC_8",
                        "url": "https://github.com/swarmcns/swarmcns/discussions/8",
                        "comments": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [
                                {
                                    "id": "C_2",
                                    "body": "Announcing https://github.com/swarmcns/swarmcns/releases/tag/v1.5.0",
                                }
                            ],
                        },
                    }
                }
            }
        }

    skipped = post_discussion_announcement("swarmcns/swarmcns", "v1.5.0", comment_body, "tok", request_fn=fake_req_skip)
    assert skipped is None


def test_sync_floating_major_tag_creates_and_updates_ref() -> None:
    ns = _load_release_module()
    sync_floating_major_tag = ns["sync_floating_major_tag"]
    target_sha = "a" * 40

    # 1. Floating v1 ref does not exist yet (404 -> POST refs/tags/v1)
    create_calls: list[tuple[str, str, dict[str, Any] | None]] = []

    def fake_create_ref(
        url: str,
        token: str,
        *,
        method: str = "GET",
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        create_calls.append((method, url, payload))
        if method == "GET":
            raise urllib.error.HTTPError(url, 404, "Not Found", hdrs=None, fp=io.BytesIO(b"{}"))
        return {"ref": "refs/tags/v1", "object": {"sha": target_sha}}

    res_create = sync_floating_major_tag(
        "swarmcns/swarmcns",
        "v1.5.0",
        target_sha,
        "tok",
        request_fn=fake_create_ref,
    )
    assert res_create["ref"] == "refs/tags/v1"
    assert create_calls == [
        ("GET", "https://api.github.com/repos/swarmcns/swarmcns/git/ref/tags/v1", None),
        (
            "POST",
            "https://api.github.com/repos/swarmcns/swarmcns/git/refs",
            {"ref": "refs/tags/v1", "sha": target_sha},
        ),
    ]

    # 2. Existing v1 ref (200 -> PATCH force: True)
    update_calls: list[tuple[str, str, dict[str, Any] | None]] = []
    new_sha = "b" * 40

    def fake_update_ref(
        url: str,
        token: str,
        *,
        method: str = "GET",
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        update_calls.append((method, url, payload))
        if method == "GET":
            return {"ref": "refs/tags/v1", "object": {"sha": target_sha}}
        return {"ref": "refs/tags/v1", "object": {"sha": new_sha}}

    res_update = sync_floating_major_tag(
        "swarmcns/swarmcns",
        "v1.5.0",
        new_sha,
        "tok",
        request_fn=fake_update_ref,
    )
    assert res_update["object"]["sha"] == new_sha
    assert update_calls == [
        ("GET", "https://api.github.com/repos/swarmcns/swarmcns/git/ref/tags/v1", None),
        (
            "PATCH",
            "https://api.github.com/repos/swarmcns/swarmcns/git/refs/tags/v1",
            {"sha": new_sha, "force": True},
        ),
    ]

    # 3. Release workflow main() calls sync_floating_major_tag right after upsert_github_release
    rel_src = RELEASE_WF.read_text(encoding="utf-8")
    upsert_pos = rel_src.index("upsert_github_release(")
    sync_pos = rel_src.index("sync_floating_major_tag(", upsert_pos + 1)
    disc_pos = rel_src.index("post_discussion_announcement(", upsert_pos + 1)
    assert upsert_pos < sync_pos < disc_pos


def test_publish_mcp_workflow_pins_checkout_head_sha_and_passes_hygiene() -> None:
    assert PUBLISH_MCP_WF.is_file(), f"Missing {PUBLISH_MCP_WF}"
    mcp_doc = yaml.safe_load(PUBLISH_MCP_WF.read_text(encoding="utf-8"))
    assert isinstance(mcp_doc, dict)
    checkout_step = mcp_doc["jobs"]["publish-mcp"]["steps"][0]
    assert PINNED_SHA_USES_RE.fullmatch(str(checkout_step["uses"]).strip())
    assert checkout_step["uses"].startswith("actions/checkout@")
    assert checkout_step["with"]["ref"] == "${{ github.event.workflow_run.head_sha || github.sha }}"

    findings = cns_doctor._scan_github_workflow_hygiene(ROOT)
    mcp_findings = [f for f in findings if f.get("path") == ".github/workflows/publish-mcp.yml"]
    assert mcp_findings == [], f"Unexpected DOC-13 findings on publish-mcp.yml: {mcp_findings}"


def test_self_referenced_action_tag_ratchet_positive_and_negative(tmp_path: Path) -> None:
    # Positive: live repository passes with zero errors
    live_errs: list[str] = []
    check_cns_invariants.check_self_referenced_action_tags(live_errs, repo_root=ROOT)
    assert live_errs == [], f"Live repo failed self-referenced action tag ratchet: {live_errs}"

    # Positive: synthetic repo with @v1 + maintained release.yml passes
    good_repo = tmp_path / "good_repo"
    (good_repo / ".github" / "workflows").mkdir(parents=True)
    (good_repo / "examples" / "ci").mkdir(parents=True)
    (good_repo / "framework").mkdir(parents=True)
    (good_repo / "framework" / "cns_version.py").write_text('CNS_VERSION = "1.5.0"\n', encoding="utf-8")
    (good_repo / ".github" / "workflows" / "release.yml").write_text(
        "name: Release\njobs:\n  release:\n    steps:\n      - run: |\n          # sync_floating_major_tag git/refs/tags/\n",
        encoding="utf-8",
    )
    (good_repo / "examples" / "ci" / "cns-pr-proof.yml").write_text(
        "jobs:\n  eos-proof:\n    uses: swarmcns/swarmcns/.github/workflows/cns-pr-proof-reusable.yml@v1\n",
        encoding="utf-8",
    )
    good_errs: list[str] = []
    check_cns_invariants.check_self_referenced_action_tags(good_errs, repo_root=good_repo)
    assert good_errs == []

    # Negative 1: @v1 referenced when release.yml lacks floating major tag maintenance
    unmaintained_repo = tmp_path / "unmaintained_repo"
    (unmaintained_repo / ".github" / "workflows").mkdir(parents=True)
    (unmaintained_repo / "examples" / "ci").mkdir(parents=True)
    (unmaintained_repo / ".github" / "workflows" / "release.yml").write_text(
        "name: Release\njobs:\n  release:\n    steps:\n      - run: echo release\n",
        encoding="utf-8",
    )
    (unmaintained_repo / "examples" / "ci" / "cns-pr-proof.yml").write_text(
        "jobs:\n  eos-proof:\n    uses: swarmcns/swarmcns/.github/workflows/cns-pr-proof-reusable.yml@v1\n",
        encoding="utf-8",
    )
    unmaintained_errs: list[str] = []
    check_cns_invariants.check_self_referenced_action_tags(unmaintained_errs, repo_root=unmaintained_repo)
    assert any("@v1" in e and "release.yml" in e for e in unmaintained_errs), unmaintained_errs

    # Negative 2: unmaintained floating ref like @main or @v9 in action/workflow
    bad_ref_repo = tmp_path / "bad_ref_repo"
    (bad_ref_repo / ".github" / "workflows").mkdir(parents=True)
    (bad_ref_repo / "actions" / "eos-proof-check").mkdir(parents=True)
    (bad_ref_repo / "framework").mkdir(parents=True)
    (bad_ref_repo / "framework" / "cns_version.py").write_text('CNS_VERSION = "1.5.0"\n', encoding="utf-8")
    (bad_ref_repo / ".github" / "workflows" / "release.yml").write_text(
        "name: Release\njobs:\n  release:\n    steps:\n      - run: |\n          # sync_floating_major_tag git/refs/tags/\n",
        encoding="utf-8",
    )
    (bad_ref_repo / ".github" / "workflows" / "cns-pr-proof-reusable.yml").write_text(
        "jobs:\n  pr-proof:\n    steps:\n      - uses: swarmcns/swarmcns/actions/cns-proof-check@main\n",
        encoding="utf-8",
    )
    (bad_ref_repo / "actions" / "eos-proof-check" / "action.yml").write_text(
        "runs:\n  using: composite\n  steps:\n    - uses: swarmcns/swarmcns/actions/helper@v9\n",
        encoding="utf-8",
    )
    bad_ref_errs: list[str] = []
    check_cns_invariants.check_self_referenced_action_tags(bad_ref_errs, repo_root=bad_ref_repo)
    assert any("@main" in e for e in bad_ref_errs), bad_ref_errs
    assert any("@v9" in e for e in bad_ref_errs), bad_ref_errs


def test_bump_discussion_title_range_single_and_monotonic() -> None:
    ns = _load_release_module()
    bump_discussion_title = ns["bump_discussion_title"]

    # Range bump preserving exact en-dash separator and suffix
    assert (
        bump_discussion_title(
            "EOS v1.0.0 – v1.7.0 is live! (Opt-In Autopilot, Safety Kernel)",
            "v1.8.0",
        )
        == "EOS v1.0.0 – v1.8.0 is live! (Opt-In Autopilot, Safety Kernel)"
    )
    # Hyphen and em-dash ranges
    assert bump_discussion_title("EOS v1.0.0 - v1.7.0", "v1.8.0") == "EOS v1.0.0 - v1.8.0"
    assert bump_discussion_title("EOS v1.0.0—v1.7.0", "v1.8.0") == "EOS v1.0.0—v1.8.0"

    # Single version expands into a range
    assert bump_discussion_title("EOS v1.0.0 is live!", "v1.8.0") == "EOS v1.0.0 – v1.8.0 is live!"

    # Monotonic: never downgrades or mutates when already >= tag
    assert (
        bump_discussion_title("EOS v1.0.0 – v1.8.0 is live!", "v1.8.0")
        == "EOS v1.0.0 – v1.8.0 is live!"
    )
    assert (
        bump_discussion_title("EOS v1.0.0 – v1.8.0 is live!", "v1.5.2")
        == "EOS v1.0.0 – v1.8.0 is live!"
    )
    assert bump_discussion_title("EOS v1.10.0 is live!", "v1.8.0") == "EOS v1.10.0 is live!"

    # Titles without semver or empty remain untouched
    assert bump_discussion_title("EOS Announcements", "v1.8.0") == "EOS Announcements"
    assert bump_discussion_title("", "v1.8.0") == ""


def test_post_discussion_announcement_updates_title_on_post_and_on_existing_comment() -> None:
    ns = _load_release_module()
    post_discussion_announcement = ns["post_discussion_announcement"]
    build_discussion_comment = ns["build_discussion_comment"]

    comment_body = build_discussion_comment(
        tag="v1.8.0",
        repo="swarmcns/swarmcns",
        release_url="https://github.com/swarmcns/swarmcns/releases/tag/v1.8.0",
        heading_text="1.8.0 — 2026-12-09",
        section_body="- See [Handbook](docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md).",
    )

    # 1. Posts new comment AND bumps Discussion #8 title via updateDiscussion
    seen_queries: list[str] = []
    title_updates: list[dict[str, Any]] = []

    def fake_req_post_and_bump(
        url: str, token: str, *, method: str = "GET", payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        query = str((payload or {}).get("query") or "")
        variables = (payload or {}).get("variables") or {}
        seen_queries.append(query)
        if "addDiscussionComment" in query:
            return {"data": {"addDiscussionComment": {"comment": {"id": "C_180", "url": "https://example/c180"}}}}
        if "updateDiscussion" in query:
            title_updates.append(variables)
            return {
                "data": {
                    "updateDiscussion": {
                        "discussion": {
                            "id": variables["discussionId"],
                            "title": variables["title"],
                            "url": "https://github.com/swarmcns/swarmcns/discussions/8",
                        }
                    }
                }
            }
        assert "title" in query
        return {
            "data": {
                "repository": {
                    "discussion": {
                        "id": "DISC_8",
                        "title": "EOS v1.0.0 – v1.7.0 is live! (Control Plane)",
                        "url": "https://github.com/swarmcns/swarmcns/discussions/8",
                        "comments": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": []},
                    }
                }
            }
        }

    res = post_discussion_announcement(
        "swarmcns/swarmcns", "v1.8.0", comment_body, "tok", request_fn=fake_req_post_and_bump
    )
    assert res == {"id": "C_180", "url": "https://example/c180"}
    assert title_updates == [
        {
            "discussionId": "DISC_8",
            "title": "EOS v1.0.0 – v1.8.0 is live! (Control Plane)",
        }
    ]

    # 2. Comment already exists, title still behind -> skips addDiscussionComment, still bumps title
    confirm_title_updates: list[dict[str, Any]] = []

    def fake_req_existing_comment_stale_title(
        url: str, token: str, *, method: str = "GET", payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        query = str((payload or {}).get("query") or "")
        variables = (payload or {}).get("variables") or {}
        assert "addDiscussionComment" not in query
        if "updateDiscussion" in query:
            confirm_title_updates.append(variables)
            return {"data": {"updateDiscussion": {"discussion": {"id": "DISC_8", "title": variables["title"]}}}}
        return {
            "data": {
                "repository": {
                    "discussion": {
                        "id": "DISC_8",
                        "title": "EOS v1.0.0 – v1.7.0 is live! (Control Plane)",
                        "url": "https://github.com/swarmcns/swarmcns/discussions/8",
                        "comments": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [
                                {"id": "C_180", "body": "See https://github.com/swarmcns/swarmcns/releases/tag/v1.8.0"}
                            ],
                        },
                    }
                }
            }
        }

    skipped = post_discussion_announcement(
        "swarmcns/swarmcns", "v1.8.0", comment_body, "tok", request_fn=fake_req_existing_comment_stale_title
    )
    assert skipped is None
    assert confirm_title_updates == [
        {
            "discussionId": "DISC_8",
            "title": "EOS v1.0.0 – v1.8.0 is live! (Control Plane)",
        }
    ]

    # 3. Title already at v1.8.0 -> neither addDiscussionComment nor updateDiscussion fires
    def fake_req_already_current(
        url: str, token: str, *, method: str = "GET", payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        query = str((payload or {}).get("query") or "")
        assert "addDiscussionComment" not in query
        assert "updateDiscussion" not in query
        return {
            "data": {
                "repository": {
                    "discussion": {
                        "id": "DISC_8",
                        "title": "EOS v1.0.0 – v1.8.0 is live! (Control Plane)",
                        "url": "https://github.com/swarmcns/swarmcns/discussions/8",
                        "comments": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [
                                {"id": "C_180", "body": "See https://github.com/swarmcns/swarmcns/releases/tag/v1.8.0"}
                            ],
                        },
                    }
                }
            }
        }

    assert (
        post_discussion_announcement(
            "swarmcns/swarmcns", "v1.8.0", comment_body, "tok", request_fn=fake_req_already_current
        )
        is None
    )


def test_rewrite_relative_repo_links_in_discussion_comment_and_release_body() -> None:
    ns = _load_release_module()
    rewrite_relative_repo_links = ns["rewrite_relative_repo_links"]
    build_discussion_comment = ns["build_discussion_comment"]
    build_release_body = ns["build_release_body"]

    sample_section = (
        "- Read [Handbooks](docs/handbooks/README.md), [`INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md`](docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md), and [FAQ](./docs/FAQ.md#install).\n"
        "- Full history in [`CHANGELOG.md#180--2026-12-09`](CHANGELOG.md#180--2026-12-09) and [Root](/README.md \"Top\").\n"
        "- Image: ![Arch](docs/images/dashboard-overview.png)\n"
        "- Preserved: [External](https://example.com/a), [Anchor](#top), "
        "[Mail](mailto:hi@example.com), [Escape](../outside.md), `[Code](docs/skip.md)`.\n"
        "```markdown\n"
        "[Fenced](docs/do-not-rewrite.md)\n"
        "```\n"
    )

    rewritten = rewrite_relative_repo_links(sample_section, "swarmcns/swarmcns")
    assert "[Handbooks](https://github.com/swarmcns/swarmcns/blob/main/docs/handbooks/README.md)" in rewritten
    assert (
        "[`INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md`]"
        "(https://github.com/swarmcns/swarmcns/blob/main/docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md)"
    ) in rewritten
    assert "[FAQ](https://github.com/swarmcns/swarmcns/blob/main/docs/FAQ.md#install)" in rewritten
    assert (
        "[`CHANGELOG.md#180--2026-12-09`]"
        "(https://github.com/swarmcns/swarmcns/blob/main/CHANGELOG.md#180--2026-12-09)"
    ) in rewritten
    assert '[Root](https://github.com/swarmcns/swarmcns/blob/main/README.md "Top")' in rewritten
    assert "![Arch](https://raw.githubusercontent.com/swarmcns/swarmcns/main/docs/images/dashboard-overview.png)" in rewritten
    assert "[External](https://example.com/a)" in rewritten
    assert "[Anchor](#top)" in rewritten
    assert "[Mail](mailto:hi@example.com)" in rewritten
    assert "[Escape](../outside.md)" in rewritten
    assert "`[Code](docs/skip.md)`" in rewritten
    assert "[Fenced](docs/do-not-rewrite.md)" in rewritten

    comment = build_discussion_comment(
        tag="v1.8.0",
        repo="swarmcns/swarmcns",
        release_url="https://github.com/swarmcns/swarmcns/releases/tag/v1.8.0",
        heading_text="1.8.0 — 2026-12-09",
        section_body=sample_section,
    )
    non_code_comment = comment.split("```markdown")[0].replace("`[Code](docs/skip.md)`", "")
    assert "](docs/" not in non_code_comment
    assert "](CHANGELOG.md" not in non_code_comment
    assert "https://github.com/swarmcns/swarmcns/blob/main/docs/handbooks/README.md" in comment
    assert "https://github.com/swarmcns/swarmcns/blob/main/docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md" in comment
    assert "https://github.com/swarmcns/swarmcns/blob/main/CHANGELOG.md#180--2026-12-09" in comment

    synthetic_changelog = f"# Changelog\n\n## 1.8.0 — 2026-12-09\n\n{sample_section}"
    release_body = build_release_body(synthetic_changelog, "1.8.0", "swarmcns/swarmcns")
    assert "https://github.com/swarmcns/swarmcns/blob/main/docs/handbooks/README.md" in release_body
    assert "https://github.com/swarmcns/swarmcns/blob/main/docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md" in release_body
    assert "https://github.com/swarmcns/swarmcns/blob/main/docs/FAQ.md#install" in release_body

    # Also verify against the real CHANGELOG.md 1.8.0 section (no relative docs/ links left behind)
    real_changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    real_heading, real_section = ns["extract_changelog_section"](real_changelog, "1.8.0")
    real_release = build_release_body(real_changelog, "1.8.0", "swarmcns/swarmcns")
    real_disc = build_discussion_comment(
        tag="v1.8.0",
        repo="swarmcns/swarmcns",
        release_url="https://github.com/swarmcns/swarmcns/releases/tag/v1.8.0",
        heading_text=real_heading,
        section_body=real_section,
    )
    assert "](docs/" not in real_release
    assert "](docs/" not in real_disc
    assert "https://github.com/swarmcns/swarmcns/blob/main/docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md" in real_release
    assert "https://github.com/swarmcns/swarmcns/blob/main/docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md" in real_disc


def test_discussion_update_forbidden_is_nonfatal_and_supports_discussion_pat(
    capsys: pytest.CaptureFixture[str],
) -> None:
    rel_doc = yaml.safe_load(RELEASE_WF.read_text(encoding="utf-8"))
    rel_env = rel_doc["jobs"]["release"]["env"]
    assert rel_env["GH_TOKEN"] == "${{ secrets.GITHUB_TOKEN }}"
    assert rel_env["GH_DISCUSSION_TOKEN"] == "${{ secrets.CNS_DISCUSSION_PAT || secrets.EOS_DISCUSSION_PAT || github.token }}"

    rel_src = RELEASE_WF.read_text(encoding="utf-8")
    assert "discussion_token" in rel_src
    assert "post_discussion_announcement(" in rel_src
    assert "fallback_token=token" in rel_src

    ns = _load_release_module()
    post_discussion_announcement = ns["post_discussion_announcement"]
    build_discussion_comment = ns["build_discussion_comment"]

    comment_body = build_discussion_comment(
        tag="v1.9.0",
        repo="swarmcns/swarmcns",
        release_url="https://github.com/swarmcns/swarmcns/releases/tag/v1.9.0",
        heading_text="1.9.0 — 2026-12-10",
        section_body="- Constitutional governance.",
    )

    seen_tokens: list[str] = []

    def fake_req_forbidden(
        url: str, token: str, *, method: str = "GET", payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        seen_tokens.append(token)
        query = str((payload or {}).get("query") or "")
        if "addDiscussionComment" in query:
            return {"data": {"addDiscussionComment": {"comment": {"id": "C_190", "url": "https://example/c190"}}}}
        if "updateDiscussion" in query:
            return {
                "errors": [
                    {
                        "type": "FORBIDDEN",
                        "path": ["updateDiscussion"],
                        "message": "Resource not accessible by integration",
                    }
                ]
            }
        return {
            "data": {
                "repository": {
                    "discussion": {
                        "id": "DISC_8",
                        "title": "EOS v1.0.0 – v1.8.0 is live! (Control Plane)",
                        "url": "https://github.com/swarmcns/swarmcns/discussions/8",
                        "comments": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": []},
                    }
                }
            }
        }

    res = post_discussion_announcement(
        "swarmcns/swarmcns", "v1.9.0", comment_body, "pat-tok", request_fn=fake_req_forbidden
    )
    assert res == {"id": "C_190", "url": "https://example/c190"}
    assert seen_tokens == ["pat-tok", "pat-tok", "pat-tok"]
    captured = capsys.readouterr()
    assert "Non-fatal:" in captured.err
    assert "CNS_DISCUSSION_PAT" in captured.err
    assert "EOS v1.0.0 – v1.9.0 is live!" in captured.err

    # Negative: non-permission GraphQL errors on updateDiscussion still raise
    def fake_req_internal_error(
        url: str, token: str, *, method: str = "GET", payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        query = str((payload or {}).get("query") or "")
        if "updateDiscussion" in query:
            return {"errors": [{"type": "INTERNAL", "message": "Something went wrong"}]}
        return {
            "data": {
                "repository": {
                    "discussion": {
                        "id": "DISC_8",
                        "title": "EOS v1.0.0 – v1.8.0 is live!",
                        "url": "https://github.com/swarmcns/swarmcns/discussions/8",
                        "comments": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [{"id": "C_190", "body": "See https://github.com/swarmcns/swarmcns/releases/tag/v1.9.0"}],
                        },
                    }
                }
            }
        }

    with pytest.raises(RuntimeError, match="INTERNAL"):
        post_discussion_announcement(
            "swarmcns/swarmcns", "v1.9.0", comment_body, "pat-tok", request_fn=fake_req_internal_error
        )


def test_refresh_discussion_body_inserts_replaces_and_preserves_prose() -> None:
    ns = _load_release_module()
    refresh_discussion_body = ns["refresh_discussion_body"]
    start_marker = ns["DISCUSSION_RELEASE_START"]
    end_marker = ns["DISCUSSION_RELEASE_END"]

    intro_prose = (
        "# Welcome to EOS Announcements\n\n"
        "EOS is the Git-native coordination layer for AI agents and swarms.\n"
    )
    inserted = refresh_discussion_body(
        intro_prose,
        "v1.9.4",
        "swarmcns/swarmcns",
        changelog_url="https://github.com/swarmcns/swarmcns/blob/main/CHANGELOG.md#194--2026-12-11",
    )
    assert inserted.startswith(start_marker)
    assert end_marker in inserted
    assert "SwarmCNS v1.9.4" in inserted
    assert "https://github.com/swarmcns/swarmcns/releases/tag/v1.9.4" in inserted
    assert "https://github.com/swarmcns/swarmcns/blob/main/CHANGELOG.md#194--2026-12-11" in inserted
    assert "### Sync Your Fork & Upgrade" in inserted
    assert intro_prose.strip() in inserted

    # Replacing an existing bounded block updates the release summary while preserving prose before & after
    existing_with_markers = (
        "## Pinned Release Thread\n\n"
        f"{start_marker}\n"
        "**Latest Release:** [`EOS v1.9.0`](https://github.com/swarmcns/swarmcns/releases/tag/v1.9.0)\n"
        f"{end_marker}\n\n"
        "### Community Guidelines\nAsk questions below!"
    )
    refreshed = refresh_discussion_body(
        existing_with_markers,
        "v1.9.4",
        "swarmcns/swarmcns",
        changelog_url="https://github.com/swarmcns/swarmcns/blob/main/CHANGELOG.md#194--2026-12-11",
    )
    assert refreshed.startswith("## Pinned Release Thread\n\n")
    assert refreshed.endswith("\n\n### Community Guidelines\nAsk questions below!")
    assert "v1.9.4" in refreshed
    assert "v1.9.0" not in refreshed
    assert refreshed.count(start_marker) == 1
    assert refreshed.count(end_marker) == 1

    # Idempotent on repeat run with same tag
    assert (
        refresh_discussion_body(
            refreshed,
            "v1.9.4",
            "swarmcns/swarmcns",
            changelog_url="https://github.com/swarmcns/swarmcns/blob/main/CHANGELOG.md#194--2026-12-11",
        )
        == refreshed
    )


def test_post_discussion_announcement_refreshes_body_idempotently_and_falls_back_on_403(
    capsys: pytest.CaptureFixture[str],
) -> None:
    ns = _load_release_module()
    post_discussion_announcement = ns["post_discussion_announcement"]
    build_discussion_comment = ns["build_discussion_comment"]
    refresh_discussion_body = ns["refresh_discussion_body"]

    comment_body = build_discussion_comment(
        tag="v1.9.4",
        repo="swarmcns/swarmcns",
        release_url="https://github.com/swarmcns/swarmcns/releases/tag/v1.9.4",
        heading_text="1.9.4 — 2026-12-11",
        section_body="- Stream settings and governance hardening.",
    )
    initial_body = (
        "Pinned EOS intro prose.\n\n"
        "<!-- cns-latest-release:start -->\nOld v1.9.0 block\n<!-- cns-latest-release:end -->\n\n"
        "Footer prose."
    )
    expected_body = refresh_discussion_body(
        initial_body,
        "v1.9.4",
        "swarmcns/swarmcns",
        changelog_url="https://github.com/swarmcns/swarmcns/blob/main/CHANGELOG.md#194--2026-12-11",
    )

    # 1. Updates both title and marker-bounded body in updateDiscussion
    updates: list[dict[str, Any]] = []

    def fake_req_refresh(
        url: str, token: str, *, method: str = "GET", payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        query = str((payload or {}).get("query") or "")
        variables = (payload or {}).get("variables") or {}
        if "addDiscussionComment" in query:
            return {"data": {"addDiscussionComment": {"comment": {"id": "C_194", "url": "https://example/c194"}}}}
        if "updateDiscussion" in query:
            updates.append(variables)
            return {"data": {"updateDiscussion": {"discussion": {"id": "DISC_8", "url": "https://example/d5"}}}}
        return {
            "data": {
                "repository": {
                    "discussion": {
                        "id": "DISC_8",
                        "title": "EOS v1.0.0 – v1.9.3 is live!",
                        "body": initial_body,
                        "url": "https://github.com/swarmcns/swarmcns/discussions/8",
                        "comments": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": []},
                    }
                }
            }
        }

    res = post_discussion_announcement("swarmcns/swarmcns", "v1.9.4", comment_body, "tok", request_fn=fake_req_refresh)
    assert res == {"id": "C_194", "url": "https://example/c194"}
    assert updates == [
        {
            "discussionId": "DISC_8",
            "title": "EOS v1.0.0 – v1.9.4 is live!",
            "body": expected_body,
        }
    ]

    # 2. Idempotent: when comment, title, and body block are already v1.9.4, zero mutations fire
    def fake_req_idempotent(
        url: str, token: str, *, method: str = "GET", payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        query = str((payload or {}).get("query") or "")
        assert "addDiscussionComment" not in query
        assert "updateDiscussion" not in query
        return {
            "data": {
                "repository": {
                    "discussion": {
                        "id": "DISC_8",
                        "title": "EOS v1.0.0 – v1.9.4 is live!",
                        "body": expected_body,
                        "url": "https://github.com/swarmcns/swarmcns/discussions/8",
                        "comments": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [{"id": "C_194", "body": "See https://github.com/swarmcns/swarmcns/releases/tag/v1.9.4"}],
                        },
                    }
                }
            }
        }

    assert post_discussion_announcement("swarmcns/swarmcns", "v1.9.4", comment_body, "tok", request_fn=fake_req_idempotent) is None

    # 3. HTTP 403 on updateDiscussion body refresh is non-fatal
    def fake_req_403_body(
        url: str, token: str, *, method: str = "GET", payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        query = str((payload or {}).get("query") or "")
        if "updateDiscussion" in query:
            raise urllib.error.HTTPError(url, 403, "Forbidden", hdrs=None, fp=io.BytesIO(b"{}"))
        return {
            "data": {
                "repository": {
                    "discussion": {
                        "id": "DISC_8",
                        "title": "EOS v1.0.0 – v1.9.4 is live!",
                        "body": initial_body,
                        "url": "https://github.com/swarmcns/swarmcns/discussions/8",
                        "comments": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [{"id": "C_194", "body": "See https://github.com/swarmcns/swarmcns/releases/tag/v1.9.4"}],
                        },
                    }
                }
            }
        }

    assert post_discussion_announcement("swarmcns/swarmcns", "v1.9.4", comment_body, "tok", request_fn=fake_req_403_body) is None
    err_out = capsys.readouterr().err
    assert "Non-fatal:" in err_out


def test_discussion_comment_pat_forbidden_falls_back_to_gh_token_and_remains_nonfatal(
    capsys: pytest.CaptureFixture[str],
) -> None:
    ns = _load_release_module()
    post_discussion_announcement = ns["post_discussion_announcement"]
    build_discussion_comment = ns["build_discussion_comment"]

    comment_body = build_discussion_comment(
        tag="v2.0.1",
        repo="swarmcns/swarmcns",
        release_url="https://github.com/swarmcns/swarmcns/releases/tag/v2.0.1",
        heading_text="2.0.1 — 2026-12-13",
        section_body="- FinOps pricing honesty and release fallback.",
    )

    # 1. GH_DISCUSSION_TOKEN (pat-tok) fails FORBIDDEN "Resource not accessible by personal access token"
    #    on addDiscussionComment -> falls back to GH_TOKEN (gh-tok) and succeeds!
    calls: list[tuple[str, str]] = []

    def fake_req_pat_fallback(
        url: str, token: str, *, method: str = "GET", payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        query = str((payload or {}).get("query") or "")
        op = "addDiscussionComment" if "addDiscussionComment" in query else ("updateDiscussion" if "updateDiscussion" in query else "fetch")
        calls.append((op, token))
        if op == "addDiscussionComment":
            if token == "pat-tok":
                return {
                    "errors": [
                        {
                            "type": "FORBIDDEN",
                            "path": ["addDiscussionComment"],
                            "message": "Resource not accessible by personal access token",
                        }
                    ]
                }
            return {"data": {"addDiscussionComment": {"comment": {"id": "C_201", "url": "https://example/c201"}}}}
        if op == "updateDiscussion":
            return {
                "errors": [
                    {
                        "type": "FORBIDDEN",
                        "path": ["updateDiscussion"],
                        "message": "Resource not accessible by personal access token",
                    }
                ]
            }
        return {
            "data": {
                "repository": {
                    "discussion": {
                        "id": "DISC_8",
                        "title": "SwarmCNS v1.0.0 – v2.0.0 is live!",
                        "body": "Intro",
                        "url": "https://github.com/swarmcns/swarmcns/discussions/8",
                        "comments": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": []},
                    }
                }
            }
        }

    res = post_discussion_announcement(
        "swarmcns/swarmcns",
        "v2.0.1",
        comment_body,
        "pat-tok",
        fallback_token="gh-tok",
        request_fn=fake_req_pat_fallback,
    )
    assert res == {"id": "C_201", "url": "https://example/c201"}
    assert calls == [
        ("fetch", "pat-tok"),
        ("addDiscussionComment", "pat-tok"),
        ("addDiscussionComment", "gh-tok"),
        ("updateDiscussion", "gh-tok"),
    ]
    err_1 = capsys.readouterr().err
    assert "::warning::" in err_1
    assert "retrying with GH_TOKEN" in err_1

    # 2. Both tokens hit permission error on addDiscussionComment -> non-fatal ::warning::, returns None (does not fail release.yml!)
    def fake_req_both_forbidden(
        url: str, token: str, *, method: str = "GET", payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        query = str((payload or {}).get("query") or "")
        if "addDiscussionComment" in query or "updateDiscussion" in query:
            return {
                "errors": [
                    {
                        "type": "FORBIDDEN",
                        "message": "Resource not accessible by personal access token",
                    }
                ]
            }
        return {
            "data": {
                "repository": {
                    "discussion": {
                        "id": "DISC_8",
                        "title": "SwarmCNS v1.0.0 – v2.0.0 is live!",
                        "body": "Intro",
                        "url": "https://github.com/swarmcns/swarmcns/discussions/8",
                        "comments": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": []},
                    }
                }
            }
        }

    res_none = post_discussion_announcement(
        "swarmcns/swarmcns",
        "v2.0.1",
        comment_body,
        "pat-tok",
        fallback_token="gh-tok",
        request_fn=fake_req_both_forbidden,
    )
    assert res_none is None
    err_2 = capsys.readouterr().err
    assert "::warning::Non-fatal:" in err_2

    # 3. Non-permission error (e.g., INTERNAL) on addDiscussionComment still raises
    def fake_req_internal_comment_err(
        url: str, token: str, *, method: str = "GET", payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        query = str((payload or {}).get("query") or "")
        if "addDiscussionComment" in query:
            return {"errors": [{"type": "INTERNAL", "message": "Unexpected server error"}]}
        return {
            "data": {
                "repository": {
                    "discussion": {
                        "id": "DISC_8",
                        "title": "SwarmCNS v1.0.0 – v2.0.1 is live!",
                        "body": None,
                        "url": "https://github.com/swarmcns/swarmcns/discussions/8",
                        "comments": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": []},
                    }
                }
            }
        }

    with pytest.raises(RuntimeError, match="INTERNAL"):
        post_discussion_announcement(
            "swarmcns/swarmcns",
            "v2.0.1",
            comment_body,
            "pat-tok",
            fallback_token="gh-tok",
            request_fn=fake_req_internal_comment_err,
        )



