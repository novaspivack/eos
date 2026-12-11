"""v1.10.1 BUG-03: passive auto-sentinels must not raise the Dashboard Overview banner.

Covers ``eos_sentinel.sync_epic_auto_sentinel`` (standing-stream skip, ``origin`` stamping)
and the Overview alert filter in ``framework/site_assets/app.js``.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FRAMEWORK = ROOT / "framework"
APP_JS = FRAMEWORK / "site_assets" / "app.js"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import eos_sentinel  # noqa: E402


def _card(cid: str, *, status: str = "todo") -> str:
    stage = cid.split("-", 1)[0]
    return (
        f"---\nid: {cid}\ntitle: Card {cid}\nstage: {stage}\nlane: core\ngate: G1\nstatus: {status}\n"
        "owner: coordinator\ndepends_on: []\ndecisions: []\nspec: []\nevidence: []\n"
        "created: 2026-12-10\nupdated: 2026-12-10\n---\n\n## Scope\n\nWork.\n"
    )


def _make_epic(repo: Path, rel: str, epic_id: str, *, statuses: tuple[str, ...] = ("todo", "done")) -> Path:
    ep = repo / rel
    work = ep / "_eos" / "work"
    work.mkdir(parents=True, exist_ok=True)
    (ep / "_eos" / "EPIC.md").write_text(f"---\nid: {epic_id}\ntitle: T\nstatus: active\n---\n\n# T\n", encoding="utf-8")
    for i, st in enumerate(statuses, start=1):
        (work / f"S1-0{i}.md").write_text(_card(f"S1-0{i}", status=st), encoding="utf-8")
    return ep


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    r = tmp_path / "repo"
    (r / "eos").mkdir(parents=True)
    (r / "eos" / "eos_repo_config.yaml").write_text(
        "schema_version: 1\nrepo_id: t\nstreams:\n"
        "  - id: partners\n    kind: markdown_dir\n    path: specs/partners\n",
        encoding="utf-8",
    )
    return r


@pytest.mark.parametrize(
    "rel,epic_id",
    [
        ("specs/CRM", "CRM"),
        ("specs/Ideas", "Ideas"),
        ("specs/Inbox", "INBOX"),
        ("specs/Roadmap", "Roadmap"),
        ("specs/Watchlist", "WATCHLIST"),
        ("specs/Advisory", "Advisory"),
        ("specs/partners/acct_one", "ACCT_ONE"),  # configured standing stream path
    ],
)
def test_sync_skips_standing_streams(repo: Path, rel: str, epic_id: str) -> None:
    ep = _make_epic(repo, rel, epic_id)
    res = eos_sentinel.sync_epic_auto_sentinel(repo, ep, trigger="checkpoint")
    assert res["ok"] is True and res["skipped"] is True and res["reason"] == "standing_stream"
    assert eos_sentinel.list_sentinels(repo) == []


def test_sync_skips_epic_declaring_standing_stream_kind(repo: Path) -> None:
    ep = _make_epic(repo, "specs/EPIC_900_LED", "EPIC_900_LED")
    md = ep / "_eos" / "EPIC.md"
    md.write_text(md.read_text(encoding="utf-8").replace("status: active", "status: active\nstream_kind: standing_stream"), encoding="utf-8")
    assert eos_sentinel.sync_epic_auto_sentinel(repo, ep)["skipped"] is True


def test_sync_skips_ledger_only_epic_without_existing_sentinel(repo: Path) -> None:
    ep = repo / "specs" / "EPIC_901_LEDGER"
    work = ep / "_eos" / "work"
    work.mkdir(parents=True)
    (ep / "_eos" / "EPIC.md").write_text("---\nid: EPIC_901_LEDGER\n---\n", encoding="utf-8")
    (work / "IDE-01.md").write_text(_card("IDE-01"), encoding="utf-8")
    res = eos_sentinel.sync_epic_auto_sentinel(repo, ep)
    assert res["skipped"] is True and res["reason"] == "no_delivery_cards"
    assert eos_sentinel.list_sentinels(repo) == []


def test_sync_stamps_origin_auto_on_delivery_epic(repo: Path) -> None:
    ep = _make_epic(repo, "specs/EPIC_034_P10", "EPIC_034_P10")
    res = eos_sentinel.sync_epic_auto_sentinel(repo, ep, trigger="checkpoint")
    assert res["ok"] is True and "skipped" not in res
    rec = eos_sentinel.check_sentinel(repo, "epic_034_p10")["sentinel"]
    assert rec["origin"] == "auto"
    assert rec["status"] == "PENDING"
    assert rec["notes"].startswith("auto-sentinel (checkpoint)")
    # Re-sync keeps the passive stamp.
    eos_sentinel.sync_epic_auto_sentinel(repo, ep, trigger="release")
    assert eos_sentinel.check_sentinel(repo, "epic_034_p10")["sentinel"]["origin"] == "auto"


def test_explicit_set_sentinel_defaults_to_explicit_origin(repo: Path) -> None:
    eos_sentinel.set_sentinel(repo, "series-a", status="PENDING", notes="waiting on CI")
    assert eos_sentinel.check_sentinel(repo, "series-a")["sentinel"]["origin"] == "explicit"
    with pytest.raises(eos_sentinel.SentinelError):
        eos_sentinel.set_sentinel(repo, "bad", status="PENDING", origin="weird")


def test_auto_sync_never_demotes_explicit_or_chained_sentinels(repo: Path) -> None:
    ep = _make_epic(repo, "specs/EPIC_034_P10", "EPIC_034_P10")
    # Explicit sentinel for the same slug with a chained next_series.
    eos_sentinel.set_sentinel(repo, "epic_034_p10", status="PENDING", next_series="series-b", notes="chain")
    eos_sentinel.sync_epic_auto_sentinel(repo, ep, trigger="claim")
    rec = eos_sentinel.check_sentinel(repo, "epic_034_p10")["sentinel"]
    assert rec["origin"] == "explicit" and rec["next_series"] == "series-b" and rec["notes"] == "chain"

    # Legacy file without origin but with next_series stays explicit.
    path = eos_sentinel.sentinel_path(repo, "epic_034_p10")
    legacy = json.loads(path.read_text(encoding="utf-8"))
    legacy.pop("origin")
    path.write_text(json.dumps(legacy), encoding="utf-8")
    eos_sentinel.sync_epic_auto_sentinel(repo, ep, trigger="release")
    assert eos_sentinel.check_sentinel(repo, "epic_034_p10")["sentinel"]["origin"] == "explicit"


def test_legacy_blocked_or_custom_notes_without_origin_become_explicit(repo: Path) -> None:
    ep = _make_epic(repo, "specs/EPIC_034_P10", "EPIC_034_P10")
    eos_sentinel.set_sentinel(repo, "epic_034_p10", status="BLOCKED", error_summary="CI red")
    path = eos_sentinel.sentinel_path(repo, "epic_034_p10")
    legacy = json.loads(path.read_text(encoding="utf-8"))
    legacy.pop("origin")
    path.write_text(json.dumps(legacy), encoding="utf-8")
    eos_sentinel.sync_epic_auto_sentinel(repo, ep)
    rec = eos_sentinel.check_sentinel(repo, "epic_034_p10")["sentinel"]
    assert rec["status"] == "BLOCKED" and rec["origin"] == "explicit"


# ---------------------------------------------------------------------------
# Dashboard Overview filter (app.js)
# ---------------------------------------------------------------------------

_JS_TEST = r"""
const fs = require("fs");
const assert = require("assert");
const src = fs.readFileSync(process.argv[2], "utf8");
const m = src.match(/\/\/ <sentinel-alert-filter>([\s\S]*?)\/\/ <\/sentinel-alert-filter>/);
assert(m, "sentinel-alert-filter block missing");
const api = new Function(m[1] + "; return { isPassiveAutoSentinel, selectAlertSentinels };")();
const slugs = (r) => r.map((s) => s.slug).sort();
const auto = (slug, extra = {}) => ({ slug, status: "PENDING", origin: "auto", notes: "auto-sentinel (checkpoint): 1/2 cards done", ...extra });
const legacy = (slug, extra = {}) => ({ slug, status: "PENDING", notes: "auto-sentinel (release): 3/9 cards done", ...extra });

// passive: new origin:auto and legacy notes-only files
assert.deepStrictEqual(api.selectAlertSentinels([auto("a"), legacy("b")], []), []);
// BLOCKED always alerts, even when auto-stamped / legacy-noted
assert.deepStrictEqual(slugs(api.selectAlertSentinels([auto("a", { status: "BLOCKED" }), legacy("b", { status: "BLOCKED" })], [])), ["a", "b"]);
// explicit / chained / legacy-with-custom-notes / legacy-empty-notes PENDING alert
const explicit = { slug: "e", status: "PENDING", origin: "explicit", notes: "auto-sentinel (x)" };
const chained = auto("c", { next_series: "series-b" });
const custom = { slug: "d", status: "PENDING", notes: "waiting for deploy" };
const bare = { slug: "f", status: "PENDING" };
assert.deepStrictEqual(slugs(api.selectAlertSentinels([explicit, chained, custom, bare], [])), ["c", "d", "e", "f"]);
// live swarm on the epic revives a passive PENDING; inactive presence does not
assert.deepStrictEqual(slugs(api.selectAlertSentinels([auto("epic_1"), auto("epic_2")], [{ epic: "EPIC_1", is_active: true, status: "active" }, { epic: "EPIC_2", is_active: false }])), ["epic_1"]);
// READY never alerts
assert.deepStrictEqual(api.selectAlertSentinels([{ slug: "r", status: "READY", origin: "explicit" }], []), []);
// non-array inputs are tolerated
assert.deepStrictEqual(api.selectAlertSentinels(undefined, null), []);
console.log("ok");
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_overview_alert_filter_ignores_passive_auto_sentinels(tmp_path: Path) -> None:
    script = tmp_path / "check.js"
    script.write_text(_JS_TEST, encoding="utf-8")
    proc = subprocess.run(["node", str(script), str(APP_JS)], capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert proc.stdout.strip() == "ok"


def test_overview_banner_uses_count_summary_and_no_first_note_gluing() -> None:
    js = APP_JS.read_text(encoding="utf-8")
    assert "selectAlertSentinels(SNAP.sentinels" in js
    assert 'overview.sentinel_count_summary' in js
    assert "alertSentinels[0].notes" not in js and "alertSentinels[0].error_summary" not in js
    # single-alert note only attaches when exactly one sentinel alerts
    assert "alertSentinels.length === 1 ? alertSentinels[0] : null" in js
    # passive sentinels stay visible/clearable in Board & Swarms with a subtle badge
    assert 'data-sentinel-passive="1"' in js and "board.sentinel_auto_badge" in js
    board_start = js.index("const sentinelsList = Array.isArray(SNAP.sentinels)")
    assert "sentinelsList.filter" not in js[board_start : board_start + 4000]
    assert "data-sentinel-clear" in js[board_start : board_start + 6000]


def test_new_sentinel_keys_present_in_all_14_locales() -> None:
    i18n = FRAMEWORK / "site_assets" / "i18n"
    codes = [m["code"] for m in json.loads((i18n / "locales.json").read_text(encoding="utf-8"))]
    assert len(codes) == 14
    for code in codes:
        cat = json.loads((i18n / f"{code}.json").read_text(encoding="utf-8"))
        for key in ("overview.sentinel_count_summary", "board.sentinel_auto_badge", "board.sentinel_auto_title"):
            assert cat.get(key, "").strip(), f"{code}.json missing {key}"
        assert "{count}" in cat["overview.sentinel_count_summary"], code
