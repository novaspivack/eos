"""Tests for EPIC_004_UXG Wave 2 Dashboard Frontend: Chronology, Export/Screenshot, Human Rail & Governance UI."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
ASSETS_DIR = FRAMEWORK / "site_assets"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_board
import cns_site
import epic


def _make_uxg_repo(tmp_path: Path) -> tuple[Path, Path]:
    repo = tmp_path / "uxg_frontend_repo"
    repo.mkdir()
    (repo / ".git").mkdir()

    cns_dir = repo / "eos"
    cns_dir.mkdir()
    cfg_path = cns_dir / "cns_repo_config.yaml"
    cfg_path.write_text(
        "repo_id: uxg-test-repo\n"
        "approval_authority: Project Leader\n"
        "push_policy: no_push\n"
        "team:\n"
        "  mode: multi_user\n"
        "  messaging_policy: moderated\n"
        "  leader_handle: alice\n"
        "  members:\n"
        "    - uid: u-alice\n"
        "      handle: alice\n"
        "      display_name: Alice Leader\n"
        "      role: leader\n"
        "    - uid: u-bob\n"
        "      handle: bob\n"
        "      display_name: Bob Builder\n"
        "      role: member\n"
        "streams:\n"
        "  - id: epics\n"
        "    title: Epics\n"
        "    kind: epics_dir\n"
        "    category: epics\n"
        "    path: specs/IN-PROCESS\n",
        encoding="utf-8",
    )

    local_dir = repo / ".eos-local"
    local_dir.mkdir(parents=True, exist_ok=True)
    (local_dir / "identity.json").write_text(
        json.dumps({"uid": "u-alice", "handle": "alice", "display_name": "Alice Leader", "role": "leader"}),
        encoding="utf-8",
    )

    ep_dir = repo / "specs" / "IN-PROCESS" / "EPIC_001_UXG"
    epic.init_epic(ep_dir, "EPIC_001_UXG", "Frontend UXG Test Epic", light=False, scope="Test UXG Wave 2.")
    ep = epic.load_epic(ep_dir)
    epic.new_card(ep, "S1-01", "Unclaimed editable card", "S1", scope="Editable scope text.", status="todo")
    epic.new_card(ep, "S1-02", "Claimed active card", "S1", scope="Claimed scope text.", status="todo")
    epic.claim_card(ep, "S1-02", agent="agent-x")

    # Add a persistent comment via markdown section
    c1 = ep.work / "S1-01.md"
    c1.write_text(
        c1.read_text(encoding="utf-8") + "\n## Comments\n\n- 2026-12-05 18:00 ET (@alice): Needs mobile check.\n",
        encoding="utf-8",
    )

    # Record a decision & board activity
    (ep.eos / "DECISIONS.md").write_text(
        "# Decisions\n\n"
        "## D-20261205-01 — Use Zero-CDN Export\n"
        "- **Date/Time (ET):** 2026-12-05 18:00 ET\n"
        "- **By:** alice\n"
        "- **Status:** active\n"
        "- **Standing:** true\n"
        "- **Summary:** All dashboard exports must work offline without external CDNs.\n",
        encoding="utf-8",
    )
    cns_board.post_message(
        repo,
        from_agent="agent-x",
        to="@alice",
        kind="escalation",
        message="Need review on S1-02 schema edge case.",
        epic="EPIC_001_UXG",
        card="S1-02",
        needs_human=True,
    )
    return repo, cfg_path


def test_site_assets_zero_cdn_no_open_dialog_safe_and_metaswarm_branding() -> None:
    node_bin = shutil.which("node")
    assert node_bin is not None, "node is required to check app.js"
    app_js = ASSETS_DIR / "app.js"
    index_html = ASSETS_DIR / "index.html"
    styles_css = ASSETS_DIR / "styles.css"

    syntax = subprocess.run([node_bin, "--check", str(app_js)], capture_output=True, text=True)
    assert syntax.returncode == 0, syntax.stdout + syntax.stderr

    app_text = app_js.read_text(encoding="utf-8")
    html_text = index_html.read_text(encoding="utf-8")
    css_text = styles_css.read_text(encoding="utf-8")

    # Zero external CDN URLs across all site_assets
    cdn_markers = (
        "cdn.",
        "unpkg.com",
        "jsdelivr.net",
        "cdnjs.cloudflare.com",
        "fonts.googleapis.com",
        "fonts.gstatic.com",
        "esm.sh",
    )
    for asset_name, text in (("index.html", html_text), ("styles.css", css_text), ("app.js", app_text)):
        for marker in cdn_markers:
            assert marker not in text, f"Forbidden external CDN marker {marker!r} found in {asset_name}"
        assert "openDialogSafe" not in text, f"openDialogSafe must not exist in {asset_name}"

    # Verify capital-M Metaswarm branding in UI copy (no user-facing lowercase 'active swarms' / 'Pause All Swarms' / 'Resume Swarms')
    assert "Pause All Swarms" not in app_text
    assert "Resume Swarms" not in app_text
    assert "Swarm Coordinators" not in app_text
    assert "Metaswarm" in app_text


def test_app_js_pure_helpers_chronology_export_idx_fetchseq_and_xss_strip() -> None:
    node_bin = shutil.which("node")
    assert node_bin is not None, "node is required to test app.js exports"
    app_js = ASSETS_DIR / "app.js"

    script = f"""
const assert = require("assert");
const app = require({json.dumps(str(app_js))});

const sampleSnap = {{
  schema_version: 1,
  meta: {{
    repo_id: "uxg-demo",
    repo_name: "UXG Demo",
    snapshot_hash: "abc123",
    counts: {{ chronology: 2, cards: 2 }},
  }},
  epics: [
    {{ id: "EPIC_001_UXG", title: "UXG Epic", health: "active", stream_title: "Epics", status_summary: {{ done: 1, total: 2 }} }},
  ],
  items: [
    {{
      uid: "EPIC_001_UXG/S1-01",
      id: "S1-01",
      item_kind: "card",
      epic_id: "EPIC_001_UXG",
      stream_id: "epics",
      stream_title: "Epics",
      title: "Unclaimed card",
      status: "todo",
      effective_status: "ready",
      claimed: false,
      priority: 1000,
      tags: ["ui"],
      comments: [{{ ts: "2026-12-05 18:00 ET", author: "alice", text: "Check mobile" }}],
      comment_count: 1,
    }},
    {{
      uid: "EPIC_001_UXG/S1-02",
      id: "S1-02",
      item_kind: "card",
      epic_id: "EPIC_001_UXG",
      stream_id: "epics",
      stream_title: "Epics",
      title: "Claimed card",
      status: "in_progress",
      effective_status: "claimed",
      claimed: true,
      claimed_by: "agent-x",
      updated_at: "2020-01-01T00:00:00Z",
      priority: 2000,
      tags: [],
    }},
  ],
  decisions: [
    {{ uid: "EPIC_001_UXG/D-01", id: "D-01", epic_id: "EPIC_001_UXG", title: "Zero CDN", summary: "Offline first", date: "2026-12-05", standing: true }},
  ],
  owner_inbox: [],
  chronology_static: [
    {{
      id: "hist:EPIC_001_UXG/S1-01:0",
      ts_raw: "2026-12-05 18:00 ET",
      ts_utc: "2026-12-05T23:00:00Z",
      kind: "card_history",
      group: "cards",
      epic_id: "EPIC_001_UXG",
      card_id: "S1-01",
      uid: "EPIC_001_UXG/S1-01",
      actor: "alice",
      title: "S1-01: Unclaimed card",
      summary: "created",
    }},
  ],
  board: {{
    local_identity: {{ uid: "u-alice", handle: "alice", display_name: "Alice", role: "leader" }},
    reclaim_config: {{ idle_timeout_minutes: 60, local_stall_minutes: 20, max_blocking_claim_minutes: 120 }},
    presence: [],
    reservations: [],
    messages: [
      {{
        id: "MSG-1",
        ts: "2026-12-05T23:10:00Z",
        from_agent: "agent-x",
        to: "@alice",
        kind: "escalation",
        epic: "EPIC_001_UXG",
        card: "S1-02",
        message: "Need schema decision",
      }},
    ],
    control: {{
      paused: true,
      pause_epoch: 1,
      paused_at: "2026-12-05T23:15:00Z",
      paused_by: "alice",
      reason: "Reviewing UXG",
    }},
    archives: [
      {{ id: "board-001", created_at: "2026-12-05T22:00:00Z", archived_by: "alice", count: 5, reason: "Wave 1 done" }},
    ],
    unread_human_count: 1,
    human_attention_items: [{{ id: "MSG-1", unread: true }}],
    moderation_queue: [],
  }},
  dag: {{ nodes: [{{ uid: "EPIC_001_UXG/S1-01", epic_id: "EPIC_001_UXG" }}], edges: [] }},
  knowledge: {{ nodes: [], edges: [] }},
  audit: {{ stale_evidence: [], awaiting_owner: [], overdue_ledger: [], parse_errors: [] }},
}};

// 1. SNAP_IDX O(1) lookup & local identity resolution
const idx = app.setTestSnapshot(sampleSnap);
assert.strictEqual(app.getLocalHandle(), "alice");
assert.strictEqual(app.itemByUid("EPIC_001_UXG/S1-01").title, "Unclaimed card");
assert.strictEqual(app.decisionByUid("EPIC_001_UXG/D-01").id, "D-01");
assert.strictEqual(app.findItemUidByCardRef("EPIC_001_UXG", "S1-02"), "EPIC_001_UXG/S1-02");
assert.strictEqual(idx.boardMsgsByCard.get("EPIC_001_UXG/S1-02").length, 1);

// 2. Card claim liveness (stalled / long-lock detection)
const liveness = app.evaluateCardClaimLiveness(app.itemByUid("EPIC_001_UXG/S1-02"));
assert.strictEqual(liveness.stalled, true);
assert.strictEqual(liveness.longLock, true);

// 3. Monotonic fetchSeq
const s0 = app.getFetchSeq();
const s1 = app.incrementFetchSeq();
const s2 = app.incrementFetchSeq();
assert.strictEqual(s1, s0 + 1);
assert.strictEqual(s2, s0 + 2);

// 4. mergeChronologyEvents merges static + board messages + pause + archive sorted newest-first UTC
const merged = app.mergeChronologyEvents(sampleSnap);
assert.strictEqual(merged.length, 4);
assert.strictEqual(merged[0].id, "control:pause:2026-12-05T23:15:00Z");
assert.strictEqual(merged[1].id, "board:MSG-1");
assert.strictEqual(merged[2].id, "hist:EPIC_001_UXG/S1-01:0");
assert.strictEqual(merged[3].id, "archive:board-001");
assert.strictEqual(app.normalizeTsToUtc("2026-12-05 18:00 EST"), "2026-12-05T23:00:00Z");

// 5. buildTabExportPayload & buildTabExportMarkdown across tabs
for (const tab of ["overview", "kanban", "epics", "dag", "knowledge", "audit", "chronology", "board"]) {{
  const payload = app.buildTabExportPayload(tab, sampleSnap);
  assert.strictEqual(payload.schema_version, 1);
  assert.strictEqual(payload.repo_id, "uxg-demo");
  assert.strictEqual(payload.tab, tab);
  assert(typeof payload.exported_at === "string" && payload.exported_at.endsWith("Z"));
  assert("active_filters" in payload);
  assert("data" in payload);
  const md = app.buildTabExportMarkdown(payload);
  assert(md.includes("# SwarmCNS Dashboard Export"));
}}
const chronPayload = app.buildTabExportPayload("chronology", sampleSnap);
assert.strictEqual(chronPayload.data.total, 4);

// 6. CSS var & color-mix resolution for vector SVG capture
const mixed = app.resolveCssColorMix("color-mix(in srgb, var(--accent) 50%, #ffffff)", {{ "--accent": "#000000" }});
assert.strictEqual(mixed, "rgb(128, 128, 128)");

// 7. ForeignObject serializer XSS stripping (<script>, on* attrs, javascript: href)
const dirtyHtml = '<div onclick="alert(1)" data-safe="ok"><script>evil()</script><a href="javascript:alert(2)" onload="x()">bad</a><span>good</span></div>';
const svgOut = app.serializeHtmlToForeignObjectSvg(dirtyHtml, {{ width: 800, height: 600 }});
assert(svgOut.includes("<foreignObject"), "must wrap in foreignObject");
assert(!/<script/i.test(svgOut), "must strip script tags");
assert(!/onclick=/i.test(svgOut), "must strip onclick attributes");
assert(!/onload=/i.test(svgOut), "must strip onload attributes");
assert(!/javascript:/i.test(svgOut), "must strip javascript: URLs");
assert(svgOut.includes("<span>good</span>"));
"""

    proc = subprocess.run([node_bin, "-e", script], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_build_static_site_renders_chronology_export_board_rail_governance_and_card_actions(tmp_path: Path) -> None:
    repo, cfg_path = _make_uxg_repo(tmp_path)
    out_dir = tmp_path / "site_out"
    res = cns_site.build_site(repo, out_dir, config_path=cfg_path, epic_mod=epic)
    index_html = res["index_path"].read_text(encoding="utf-8")
    snap = json.loads(res["snapshot_path"].read_text(encoding="utf-8"))

    # Snapshot has Wave 1/2 fields consumed by frontend
    assert snap["board"]["local_identity"]["handle"] == "alice"
    assert snap["board"]["unread_human_count"] >= 1
    assert len(snap["chronology_static"]) >= 2

    # Static HTML contains all Wave 2 UI landmarks & controls
    for marker in (
        'id="tab-chronology"',
        'id="panel-chronology"',
        'id="exportMenuBtn"',
        'id="exportDropdown"',
        'id="serverRestartBanner"',
        "board-human-rail",
        "board-attention-panel",
        "board-moderation-panel",
        "board-compose-paused-note",
        "openGovernanceModal",
        "k-card-actions",
        "@media (hover: none)",
        "card_edit_api",
        "card_comment_api",
        "card_reclaim_api",
        "buildTabExportPayload",
        "mergeChronologyEvents",
        "serializeHtmlToForeignObjectSvg",
        "Metaswarm",
    ):
        assert marker in index_html, f"Expected {marker!r} in rendered static index.html"

    # Zero CDN markers in rendered output as well
    for cdn_marker in ("unpkg.com", "jsdelivr.net", "cdnjs.cloudflare.com", "fonts.googleapis.com"):
        assert cdn_marker not in index_html
    assert "openDialogSafe" not in index_html


def test_invariant_script_passes() -> None:
    script = ROOT / "scripts" / "check_cns_invariants.py"
    assert script.is_file()
    res = subprocess.run([sys.executable, str(script)], cwd=str(ROOT), capture_output=True, text=True)
    assert res.returncode == 0, res.stdout + res.stderr


def test_chronology_decision_uid_resolution_in_app_js() -> None:
    app_js = (ROOT / "framework" / "site_assets" / "app.js").read_text(encoding="utf-8")
    # Ensure decision:<epic>/<id> is not double-prefixed with epic_id/epic_id/...
    assert 'data-open-decision="${esc(`${ev.epic_id}/${ev.id.split(":").pop()}`)}"' not in app_js
    assert 'const rawDecisionRef = String(ev.id || "").replace(/^decision:/, "");' in app_js


def test_live_server_semantic_etag_304_survives_cache_ttl_expiry(tmp_path: Path) -> None:
    """ETag for /api/snapshot.json and /api/board stays stable across cache TTL expiry (volatile timestamps ignored)."""
    repo, cfg_path = _make_uxg_repo(tmp_path)
    server = cns_site.create_live_server(
        repo,
        port=0,
        config_path=cfg_path,
        writable=True,
        cache_ttl_seconds=0.05,
        epic_mod=epic,
    )
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        for path in ("/api/snapshot.json", "/api/board"):
            with opener.open(f"http://127.0.0.1:{port}{path}") as r1:
                assert r1.status == 200
                etag1 = r1.headers.get("ETag")
                assert etag1
            # Wait past cache TTL so snapshot/board are rebuilt with fresh generated_at & age_seconds
            time.sleep(0.12)
            req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", headers={"If-None-Match": etag1})
            try:
                with opener.open(req) as r2:
                    raise AssertionError(f"Expected 304 Not Modified for {path}, got {r2.status} (etag2={r2.headers.get('ETag')})")
            except urllib.error.HTTPError as err:
                assert err.code == 304, f"Expected 304 for {path}, got {err.code}"
    finally:
        server.shutdown()
        server.server_close()
        t.join(timeout=2)
