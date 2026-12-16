"""Automated tests for SwarmCNS v2.3.2 Dashboard UI, What's New banner, review badges,
Experiments platform filter, Next Batch summary strip, 14-locale parity, and docs.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
ASSETS_DIR = FRAMEWORK / "site_assets"
I18N_DIR = ASSETS_DIR / "i18n"

if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_site  # noqa: E402
import cns_version  # noqa: E402
import epic  # noqa: E402

EXPECTED_LOCALES = (
    "en",
    "es",
    "fr",
    "de",
    "pt",
    "ja",
    "zh",
    "zh-TW",
    "ar",
    "ko",
    "hi",
    "it",
    "nl",
    "he",
)

NEW_V232_I18N_KEYS = (
    "card.review_draft",
    "card.review_draft_title",
    "card.review_reviewed",
    "card.review_reviewed_by_title",
    "card.review_reviewed_title",
    "inspector.meta_review_status",
    "modules.experiments.col_platform",
    "modules.experiments.platform_all",
    "modules.experiments.platform_filter_aria",
    "next_batch.badge",
    "next_batch.cli_hint_prefix",
    "next_batch.copy_cmd",
    "next_batch.count_closeouts",
    "next_batch.count_followons",
    "next_batch.count_intake",
    "next_batch.count_ready",
    "next_batch.strip_aria",
    "next_batch.total_actionable",
    "whats_new.badge",
    "whats_new.banner_aria",
    "whats_new.default_headline",
    "whats_new.dismiss_aria",
    "whats_new.read_release_notes",
    "whats_new.settings_desc",
    "whats_new.settings_title",
    "whats_new.show_btn",
)

PLACEHOLDER_RE = re.compile(r"\{[a-zA-Z0-9_]+\}")


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def _init_test_repo(repo: Path) -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    cns_dir = repo / "cns"
    cns_dir.mkdir(exist_ok=True)
    (cns_dir / "cns_repo_config.yaml").write_text(
        "repo_id: v232-ui-test\n"
        "approval_authority: Owner\n"
        "worktree:\n  enabled: false\n"
        "validate:\n  worktree_check: false\n",
        encoding="utf-8",
    )
    (repo / "README.md").write_text("# v232-ui-test\n", encoding="utf-8")
    ep_dir = repo / "specs" / "EPIC_001_UXT"
    epic.init_epic(ep_dir, "EPIC_001_UXT", "UX Test Epic", light=True)

    # Draft card
    (ep_dir / "_cns" / "work" / "S1-01.md").write_text(
        "---\n"
        "id: S1-01\n"
        "title: Draft working note\n"
        "stage: S1\n"
        "status: todo\n"
        "review_status: draft\n"
        "created: '2026-12-15'\n"
        "---\n\n# S1-01\n\n## Scope\n\nDraft note.\n",
        encoding="utf-8",
    )
    # Explicitly reviewed card
    (ep_dir / "_cns" / "work" / "S1-02.md").write_text(
        "---\n"
        "id: S1-02\n"
        "title: Reviewed working note\n"
        "stage: S1\n"
        "status: todo\n"
        "review_status: reviewed\n"
        "reviewed_by: verifier\n"
        "reviewed_at: '2026-12-15'\n"
        "created: '2026-12-15'\n"
        "---\n\n# S1-02\n\n## Scope\n\nReviewed note.\n",
        encoding="utf-8",
    )
    # Legacy done card with evidence (normalized to reviewed)
    (ep_dir / "_cns" / "work" / "S1-03.md").write_text(
        "---\n"
        "id: S1-03\n"
        "title: Legacy done card\n"
        "stage: S1\n"
        "status: done\n"
        "evidence:\n  - tests/test_dashboard_v232_ui.py\n"
        "created: '2026-12-15'\n"
        "---\n\n# S1-03\n\n## Scope\n\nDone with evidence.\n",
        encoding="utf-8",
    )
    # Legacy todo card without review_status (normalized to unreviewed)
    (ep_dir / "_cns" / "work" / "S1-04.md").write_text(
        "---\n"
        "id: S1-04\n"
        "title: Legacy todo card\n"
        "stage: S1\n"
        "status: todo\n"
        "created: '2026-12-15'\n"
        "---\n\n# S1-04\n\n## Scope\n\nLegacy unreviewed.\n",
        encoding="utf-8",
    )

    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "init v232 test repo")
    return repo


def test_cns_whats_new_metadata_matches_version() -> None:
    assert cns_version.CNS_VERSION == "2.5.0"
    wn = cns_version.CNS_WHATS_NEW
    assert isinstance(wn, dict)
    assert wn["version"] == cns_version.CNS_VERSION
    assert isinstance(wn["headline"], str) and wn["headline"].strip()
    assert isinstance(wn["highlights"], list) and len(wn["highlights"]) == 3
    assert all(isinstance(h, str) and h.strip() for h in wn["highlights"])
    assert wn["release_url"] == f"https://github.com/swarmcns/swarmcns/releases/tag/v{cns_version.CNS_VERSION}"


def test_site_snapshot_emits_whats_new_review_status_and_next_batch_summary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_test_repo(tmp_path / "snap_repo")

    # Fallback when build_next_batch_audit is absent or returns nothing
    class _StubBacklogNoAudit:
        pass

    monkeypatch.setattr(cns_site, "_load_cns_backlog", lambda: _StubBacklogNoAudit())
    snap = cns_site.site_snapshot(repo, exclude_private=False, epic_mod=epic)

    assert snap["whats_new"]["version"] == cns_version.CNS_VERSION
    assert snap["whats_new"]["release_url"] == cns_version.CNS_WHATS_NEW["release_url"]
    assert len(snap["whats_new"]["highlights"]) == 3
    snap["whats_new"]["highlights"].append("mutated")
    assert len(cns_version.CNS_WHATS_NEW["highlights"]) == 3

    by_id = {it["id"]: it for it in snap["items"] if it.get("item_kind") == "card"}
    assert by_id["S1-01"]["review_status"] == "draft"
    assert by_id["S1-02"]["review_status"] == "reviewed"
    assert by_id["S1-02"]["reviewed_by"] == "verifier"
    assert by_id["S1-02"]["reviewed_at"] == "2026-12-15"
    assert by_id["S1-03"]["review_status"] == "reviewed"
    assert by_id["S1-04"]["review_status"] == "unreviewed"
    assert snap["next_batch_summary"] == {}

    # When build_next_batch_audit IS present, verify exclude_private propagation & summary normalization
    seen_calls: list[dict[str, Any]] = []

    class _StubBacklogWithAudit:
        @staticmethod
        def build_next_batch_audit(repo_root: Any, *, exclude_private: bool = False) -> dict[str, Any]:
            seen_calls.append({"repo_root": str(repo_root), "exclude_private": exclude_private})
            return {
                "summary": {
                    "total_actionable": 6,
                    "intake": 2,
                    "followons": 1,
                    "closeouts": 1,
                    "ready": 2,
                }
            }

    monkeypatch.setattr(cns_site, "_load_cns_backlog", lambda: _StubBacklogWithAudit())
    snap_with_nb = cns_site.site_snapshot(repo, exclude_private=True, epic_mod=epic)
    assert seen_calls and seen_calls[0]["exclude_private"] is True
    assert snap_with_nb["next_batch_summary"] == {
        "total_actionable": 6,
        "intake": 2,
        "followons": 1,
        "closeouts": 1,
        "draft_blocked": 0,
        "ready": 2,
    }


def test_dashboard_assets_hooks_and_node_syntax() -> None:
    html_text = (ASSETS_DIR / "index.html").read_text(encoding="utf-8")
    css_text = (ASSETS_DIR / "styles.css").read_text(encoding="utf-8")
    js_text = (ASSETS_DIR / "app.js").read_text(encoding="utf-8")

    assert 'id="whatsNewBanner"' in html_text
    assert "cns_whats_new_dismissed_version" in js_text
    assert "settingsShowWhatsNewBtn" in js_text
    assert "renderExperimentsModuleBody" in js_text
    assert "platforms_present" in js_text
    assert "renderCardReviewBadgeHtml" in js_text
    assert "renderNextBatchSummaryStripHtml" in js_text

    for css_marker in (
        ".whats-new-banner",
        ".pill-review-draft",
        ".pill-review-ok",
        ".exp-platform-bar",
        ".exp-platform-pill",
        ".next-batch-strip",
    ):
        assert css_marker in css_text

    node_bin = shutil.which("node")
    if node_bin:
        proc = subprocess.run(
            [node_bin, "--check", str(ASSETS_DIR / "app.js")],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, f"node --check failed:\n{proc.stderr}"


def test_dashboard_v232_ui_behavior_in_node() -> None:
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node binary not installed in test environment")

    script = r"""
const assert = require("assert");
const fs = require("fs");
const vm = require("vm");

function makeElement(tag) {
  const listeners = {};
  const attrs = {};
  const clsSet = new Set();
  const el = {
    tagName: String(tag || "div").toUpperCase(),
    id: "",
    className: "",
    hidden: false,
    open: false,
    checked: false,
    value: "",
    href: "",
    target: "",
    rel: "",
    title: "",
    type: "",
    _text: "",
    children: [],
    dataset: {},
    style: {},
    classList: {
      add(...xs) { xs.forEach((x) => clsSet.add(x)); },
      remove(...xs) { xs.forEach((x) => clsSet.delete(x)); },
      toggle(x, f) { if (f === undefined) { clsSet.has(x) ? clsSet.delete(x) : clsSet.add(x); } else if (f) clsSet.add(x); else clsSet.delete(x); },
      contains(x) { return clsSet.has(x); },
    },
    setAttribute(k, v) { attrs[k] = String(v); },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null; },
    appendChild(child) { this.children.push(child); return child; },
    insertBefore(child) { this.children.push(child); return child; },
    remove() {},
    removeChild(child) {
      const idx = this.children.indexOf(child);
      if (idx >= 0) this.children.splice(idx, 1);
      return child;
    },
    addEventListener(evt, fn) { (listeners[evt] = listeners[evt] || []).push(fn); },
    click() { (listeners.click || []).forEach((fn) => fn({ target: el, stopPropagation() {} })); },
    focus() {},
    showModal() { this.open = true; },
    close() { this.open = false; },
    scrollIntoView() {},
    closest() { return null; },
    querySelector() { return null; },
    querySelectorAll() { return []; },
    getBoundingClientRect() { return { left: 0, top: 0, right: 800, bottom: 600 }; },
    get firstChild() { return this.children[0] || null; },
    get textContent() {
      if (this.children.length) return this.children.map((c) => c.textContent || "").join("");
      return this._text;
    },
    set textContent(v) {
      this.children = [];
      this._text = String(v == null ? "" : v);
    },
  };
  return el;
}

const bannerEl = makeElement("div");
bannerEl.id = "whatsNewBanner";
bannerEl.hidden = true;
const byId = new Proxy({ whatsNewBanner: bannerEl }, {
  get(target, prop) {
    if (typeof prop !== "string") return target[prop];
    if (!Object.prototype.hasOwnProperty.call(target, prop)) {
      const el = makeElement(prop.includes("Dialog") || prop === "cmdPalette" ? "dialog" : "div");
      el.id = prop;
      target[prop] = el;
    }
    return target[prop];
  },
});

const store = {};
const localStorageMock = {
  getItem(k) { return Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null; },
  setItem(k, v) { store[k] = String(v); },
  removeItem(k) { delete store[k]; },
};

const enCat = JSON.parse(fs.readFileSync("framework/site_assets/i18n/en.json", "utf8"));
const meta = JSON.parse(fs.readFileSync("framework/site_assets/i18n/locales.json", "utf8"));

const windowObj = {
  __EOS_SNAPSHOT__: {
    meta: { repo_id: "demo", repo_name: "Demo", cns_version: "2.3.2", counts: {} },
    whats_new: {
      version: "2.3.2",
      headline: "Unified <script>alert(1)</script> Triage",
      highlights: ["Point <b>1</b>", "Point 2", "Point 3"],
      release_url: "https://github.com/swarmcns/swarmcns/releases/tag/v2.3.2",
    },
    next_batch_summary: { total_actionable: 5, intake: 1, followons: 2, closeouts: 1, ready: 1 },
    epics: [],
    items: [],
    streams: [],
    decisions: [],
    audit: {},
  },
  __EOS_LIVE_API__: null,
  __EOS_RUNTIME__: { cns_version: "2.3.2", writable: false },
  __EOS_I18N_META__: meta,
  __EOS_I18N_EN__: enCat,
  __EOS_I18N_BUNDLES__: { en: enCat },
  location: { hash: "#overview", search: "", pathname: "/", href: "http://127.0.0.1/" },
  history: { replaceState() {} },
  matchMedia: () => ({ matches: false, addEventListener() {} }),
  addEventListener() {},
  localStorage: localStorageMock,
  sessionStorage: localStorageMock,
};

const bodyEl = makeElement("body");
const documentObj = {
  body: bodyEl,
  activeElement: bodyEl,
  hidden: false,
  documentElement: { lang: "en-US", dir: "ltr", setAttribute() {} },
  title: "",
  getElementById(id) { return byId[id]; },
  querySelector() { return null; },
  querySelectorAll() { return []; },
  createElement(tag) { return makeElement(tag); },
  createTextNode(txt) { return { textContent: String(txt || "") }; },
  addEventListener() {},
};

const ctx = {
  module: { exports: {} },
  window: windowObj,
  document: documentObj,
  navigator: { languages: ["en-US"], language: "en-US" },
  HTMLDialogElement: { prototype: { closedBy: "any" } },
  localStorage: localStorageMock,
  sessionStorage: localStorageMock,
  console,
  setTimeout,
  clearTimeout,
  URL,
  Intl,
  Date,
  Math,
  JSON,
  Object,
  Array,
  String,
  Number,
  Boolean,
  Set,
  Map,
  RegExp,
};
ctx.globalThis = ctx;

const code = fs.readFileSync("framework/site_assets/app.js", "utf8");
vm.runInNewContext(code, ctx);
const api = ctx.module.exports;
assert(api && typeof api.renderWhatsNewBanner === "function", "module.exports must expose v2.3.2 helpers");

// 1. What's New Banner renders safely via textContent and dismisses per version
api.renderWhatsNewBanner();
assert.strictEqual(bannerEl.hidden, false);
assert.ok(bannerEl.textContent.includes("v2.3.2"));
assert.ok(bannerEl.textContent.includes("<script>alert(1)</script>"));
const findInTree = (node, pred) => {
  if (!node) return null;
  if (pred(node)) return node;
  for (const ch of (node.children || [])) {
    const hit = findInTree(ch, pred);
    if (hit) return hit;
  }
  return null;
};
assert.strictEqual(findInTree(bannerEl, (n) => n.tagName === "SCRIPT"), null);
const relLink = findInTree(bannerEl, (n) => n.id === "whatsNewReleaseLink");
assert.ok(relLink);
assert.strictEqual(relLink.href, "https://github.com/swarmcns/swarmcns/releases/tag/v2.3.2");
assert.strictEqual(relLink.target, "_blank");
assert.strictEqual(relLink.rel, "noopener noreferrer");

const dismissBtn = findInTree(bannerEl, (n) => n.id === "whatsNewDismissBtn");
assert.ok(dismissBtn);
dismissBtn.click();
assert.strictEqual(bannerEl.hidden, true);
assert.strictEqual(store.cns_whats_new_dismissed_version, "2.3.2");

// Subsequent render stays hidden while dismissed
api.renderWhatsNewBanner();
assert.strictEqual(bannerEl.hidden, true);

// Settings re-open clears dismissal and shows banner again
api.reopenWhatsNewBanner();
assert.strictEqual(store.cns_whats_new_dismissed_version, undefined);
assert.strictEqual(bannerEl.hidden, false);

// 2. Card review badges
assert.ok(api.renderCardReviewBadgeHtml({ review_status: "draft" }).includes("Draft"));
assert.ok(api.renderCardReviewBadgeHtml({ review_status: "reviewed", reviewed_by: "verifier" }).includes("Reviewed"));
assert.strictEqual(api.renderCardReviewBadgeHtml({ review_status: "unreviewed" }), "");

// 3. Experiments platform column & filter visibility
const noPlatHtml = api.renderExperimentsModuleBody({
  summary: { total_cards: 1, platforms_present: [] },
  leaderboard: [{ id: "EXP-01", epic: "EPIC_001_EXP", title: "Baseline", wave: 1, metric_name: "loss", candidate_value: 0.4, keep_decision: "keep" }],
  waves: [],
  recent_ledger: [],
});
assert.strictEqual(noPlatHtml.includes("exp-platform-bar"), false);
assert.strictEqual(noPlatHtml.includes('data-col="platform"'), false);

const withPlatHtml = api.renderExperimentsModuleBody({
  summary: { total_cards: 2, platforms_present: ["H100", "M4-Max"] },
  leaderboard: [
    { id: "EXP-01", epic: "EPIC_001_EXP", title: "Run A", wave: 1, platform: "H100", metric_name: "loss", candidate_value: 0.4, keep_decision: "keep" },
    { id: "EXP-02", epic: "EPIC_001_EXP", title: "Run B", wave: 1, platform: "M4-Max", metric_name: "loss", candidate_value: 0.5, keep_decision: "discard" },
  ],
  waves: [],
  recent_ledger: [],
});
assert.ok(withPlatHtml.includes("exp-platform-bar"));
assert.ok(withPlatHtml.includes('data-col="platform"'));
assert.ok(withPlatHtml.includes("H100"));
assert.ok(withPlatHtml.includes("M4-Max"));

// 4. Next Batch summary strip
const nbHtml = api.renderNextBatchSummaryStripHtml(windowObj.__EOS_SNAPSHOT__);
assert.ok(nbHtml.includes("overviewNextBatchStrip"));
assert.ok(nbHtml.includes("cns next"));
assert.strictEqual(api.renderNextBatchSummaryStripHtml({ next_batch_summary: { total_actionable: 0 } }), "");
"""
    proc = subprocess.run(
        [node_bin, "-"],
        input=script,
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"Node UI test failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"


def test_all_14_locales_include_v232_keys() -> None:
    en_cat = json.loads((I18N_DIR / "en.json").read_text(encoding="utf-8"))
    for key in NEW_V232_I18N_KEYS:
        assert key in en_cat and isinstance(en_cat[key], str) and en_cat[key].strip()

    for code in EXPECTED_LOCALES:
        cat = json.loads((I18N_DIR / f"{code}.json").read_text(encoding="utf-8"))
        assert list(cat.keys()) == list(en_cat.keys())
        for key in NEW_V232_I18N_KEYS:
            val = cat[key]
            assert isinstance(val, str) and val.strip(), f"Empty {key} in {code}.json"
            assert sorted(PLACEHOLDER_RE.findall(val)) == sorted(PLACEHOLDER_RE.findall(en_cat[key]))
            if code != "en" and key not in ("next_batch.badge",):
                # Ensure native translations are not left as raw English copy
                assert val != en_cat[key] or key in ("modules.experiments.col_platform",), (
                    f"{code}.json[{key!r}] was not translated"
                )


def test_experiments_rules_and_migration_docs_synced() -> None:
    exp_rules = (ROOT / "modules" / "experiments" / "EXPERIMENTS_RULES.md").read_text(encoding="utf-8")
    assert exp_rules.splitlines()[0].startswith("# SwarmCNS Optional Module")
    assert "`platform`" in exp_rules
    assert "--platform" in exp_rules

    install_md = (ROOT / "docs" / "INSTALLATION.md").read_text(encoding="utf-8")
    assert "cns migrate --dry-run" in install_md
    assert "EOS_*" in install_md
    assert "git checkout" in install_md
    assert "git revert" in install_md

    faq_md = (ROOT / "docs" / "FAQ.md").read_text(encoding="utf-8")
    assert "cns migrate" in faq_md
    assert "EOS_*" in faq_md
    assert "git revert" in faq_md
