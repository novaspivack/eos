"""Stateful chaos fuzzer, Node UI reducer/XSS chaos tests, and Metaswarm simulator smoke test."""

from __future__ import annotations

import json
import os
import random
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import eos_board  # noqa: E402
import eos_config  # noqa: E402
import eos_control  # noqa: E402
import epic  # noqa: E402
import yaml  # noqa: E402


def _git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=check,
        env=env,
        timeout=20,
    )


@pytest.fixture(autouse=True)
def _isolated_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake_home = tmp_path / "_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.delenv("EOS_GLOBAL_SETTINGS_PATH", raising=False)
    monkeypatch.delenv(eos_config.CONFIG_ENV_VAR, raising=False)
    monkeypatch.setattr(eos_config, "_CONFIG", None)
    eos_board.clear_caches()


def _init_chaos_topology(tmp_path: Path, seed: int) -> tuple[Path, Path, Path, epic.Epic]:
    bare = tmp_path / f"bare_{seed}.git"
    bare.mkdir(parents=True, exist_ok=True)
    _git(bare, "init", "--bare", "-b", "main")

    clone_a = tmp_path / f"clone_a_{seed}"
    _git(tmp_path, "clone", str(bare), str(clone_a))
    _git(clone_a, "config", "user.name", "Alice Leader")
    _git(clone_a, "config", "user.email", "alice@example.com")

    (clone_a / "eos").mkdir(parents=True, exist_ok=True)
    (clone_a / ".gitignore").write_text(
        ".eos-board/\n.eos-local/\n.eos-site/\n.eos-chat/\n**/.eos.lock\n",
        encoding="utf-8",
    )
    cfg = "\n".join([
        f"repo_id: chaos-{seed}",
        "approval_authority: Alice Leader",
        "epic_id:",
        "  pattern: ^EPIC_(?P<num>\\d+)_(?P<suffix>[A-Z0-9]{3})$",
        "  allow_lowercase_folder: false",
        "  logical_id_map: {}",
        "push_policy: no_push",
        "strict_path_locks: false",
        "worktree:",
        "  enabled: false",
        "validate:",
        "  worktree_check: false",
        "  plugins: []",
        "render:",
        "  plugins: []",
        "brief:",
        "  footer_template: portable",
        "team:",
        "  mode: multi_user",
        "  leader: alice",
        "  messaging_policy: all_authorized",
        "  require_signed_board: false",
        "  members:",
        "    - uid: u-alice",
        "      handle: alice",
        "      role: leader",
        "      git_emails: [alice@example.com]",
        "    - uid: u-bob",
        "      handle: bob",
        "      role: member",
        "      git_emails: [bob@example.com]",
        "streams:",
        "  - id: epics",
        "    title: Chaos Epics",
        "    kind: epics_dir",
        "    path: specs",
        "    category: epics",
        "",
    ])
    (clone_a / "eos" / "eos_repo_config.yaml").write_text(cfg, encoding="utf-8")

    ep_dir = clone_a / "specs" / "EPIC_001_CHS"
    epic.init_epic(ep_dir, "EPIC_001_CHS", "Chaos Fuzz Epic", light=True)
    ep = epic.load_epic(ep_dir)
    for idx in range(1, 9):
        owns = ["app/shared.py"] if idx <= 2 else [f"app/unit_{idx}.py"]
        epic.new_card(
            ep,
            f"S1-{idx:02d}",
            f"Chaos card {idx}",
            "S1",
            scope=f"Chaos step {idx}",
            status="todo",
            owns_paths=owns,
        )
        epic.set_card_priority(ep, f"S1-{idx:02d}", idx * 1000)

    _git(clone_a, "add", ".")
    _git(clone_a, "commit", "-m", "init chaos repo")
    _git(clone_a, "push", "-u", "origin", "main")

    clone_b = tmp_path / f"clone_b_{seed}"
    _git(tmp_path, "clone", str(bare), str(clone_b))
    _git(clone_b, "config", "user.name", "Bob Member")
    _git(clone_b, "config", "user.email", "bob@example.com")

    eos_board.clear_caches()
    return bare, clone_a, clone_b, epic.load_epic(ep_dir)


def _assert_step_invariants(
    repo: Path,
    ep: epic.Epic,
    shadow_claims: dict[str, tuple[str, int, list[str]]],
    shadow_paused: bool,
    archived_ids: set[str],
) -> None:
    """Assert core EOS safety invariants after every fuzzer operation."""
    cards, errs = epic.load_cards(ep)
    assert not errs, f"Card parse errors: {errs}"

    # 1. No double-claim & shadow claim consistency
    active_by_card: dict[str, tuple[str, list[str]]] = {}
    for cid, c in cards.items():
        if epic.is_card_claimed(c):
            holder = epic.claimed_by(c)
            assert holder, f"Claimed card {cid} has empty holder"
            owns = eos_board.normalize_owned_paths(c.lst("owns_paths"))
            active_by_card[cid] = (holder, owns)
            assert cid in shadow_claims, f"Disk card {cid} unexpectedly claimed by {holder}"
            assert shadow_claims[cid][0] == holder, f"Holder mismatch on {cid}: {holder} vs {shadow_claims[cid][0]}"
            assert epic.card_claim_epoch(c) == shadow_claims[cid][1], f"Epoch mismatch on {cid}"
        else:
            assert cid not in shadow_claims, f"Shadow claim {cid} missing on disk"

    # 2. No overlapping active owns_paths across differently-held cards or reservations
    active_list = list(active_by_card.items())
    for i in range(len(active_list)):
        cid_a, (holder_a, owns_a) = active_list[i]
        for j in range(i + 1, len(active_list)):
            cid_b, (holder_b, owns_b) = active_list[j]
            if holder_a == holder_b:
                continue
            hits = eos_board.find_path_overlaps(owns_a, owns_b)
            assert not hits, f"Overlapping active owns_paths between {cid_a} ({holder_a}) and {cid_b} ({holder_b}): {hits}"

    active_res = eos_board.list_reservations(repo)
    for rec in active_res:
        if rec.get("kind") != "path":
            continue
        r_agent = str(rec.get("agent") or "")
        r_path = str(rec.get("resource") or "")
        for cid, (c_holder, c_owns) in active_by_card.items():
            if r_agent != c_holder and eos_board.find_path_overlaps([r_path], c_owns):
                raise AssertionError(
                    f"Path reservation {r_path} ({r_agent}) overlaps active card {cid} ({c_holder})"
                )

    # 3. Control state pause parity
    ctrl = eos_board.get_control_state(repo)
    assert bool(ctrl.get("paused")) is shadow_paused

    # 4. Archived messages never resurrect into active stream
    if archived_ids:
        active_msgs = eos_board.read_messages(repo, limit=5000)
        active_ids = {str(m.get("id") or "") for m in active_msgs}
        resurrected = archived_ids & active_ids
        assert not resurrected, f"Archived messages resurrected: {sorted(resurrected)}"


@pytest.mark.parametrize("seed", [17, 42])
def test_stateful_chaos_fuzzer(tmp_path: Path, seed: int) -> None:
    """Deterministic seeded stateful chaos fuzzer firing 128 ops per seed (256 total)."""
    _bare, clone_a, clone_b, ep = _init_chaos_topology(tmp_path, seed)
    rng = random.Random(seed)
    agents = ("alice-agent", "bob-agent", "carol-agent")

    shadow_claims: dict[str, tuple[str, int, list[str]]] = {}
    zombie_epochs: list[tuple[str, str, int]] = []
    shadow_reservations: dict[str, str] = {}  # key -> agent
    archived_ids: set[str] = set()
    shadow_paused = False
    quick_counter = 0

    ops = (
        ["claim"] * 10
        + ["release"] * 8
        + ["reclaim"] * 5
        + ["reorder_cards"] * 6
        + ["quick_capture_top"] * 2
        + ["pause"] * 2
        + ["post_while_paused"] * 2
        + ["checkin"] * 2
        + ["resume"] * 2
        + ["reserve"] * 6
        + ["unreserve"] * 5
        + ["archive"]
        + ["sync_git_ref"]
    )

    for step in range(128):
        op = rng.choice(ops)
        cards, _ = epic.load_cards(ep)
        card_ids = sorted(cards.keys())

        if op == "claim":
            cid = rng.choice(card_ids)
            agent = rng.choice(agents)
            c_obj = cards[cid]
            c_owns = eos_board.normalize_owned_paths(c_obj.lst("owns_paths"))
            already_holder = shadow_claims.get(cid, (None,))[0]
            if shadow_paused and already_holder != agent:
                with pytest.raises(epic.EosError):
                    epic.claim_card(
                        ep, cid, agent=agent, note=f"step {step}",
                        accept_remote_card=True, ack_precedence="chaos",
                    )
            elif already_holder is not None and already_holder != agent:
                with pytest.raises(epic.CardClaimedError):
                    epic.claim_card(
                        ep, cid, agent=agent, note=f"step {step}",
                        accept_remote_card=True, ack_precedence="chaos",
                    )
            else:
                # Check if path overlap with another holder's card or reservation should refuse
                overlap_block = any(
                    o_holder != agent and eos_board.find_path_overlaps(c_owns, o_owns)
                    for o_cid, (o_holder, _ep, o_owns) in shadow_claims.items()
                    if o_cid != cid
                ) or any(
                    r_agent != agent and eos_board.find_path_overlaps(c_owns, [r_key.split(":", 1)[1]])
                    for r_key, r_agent in shadow_reservations.items()
                )
                if overlap_block:
                    with pytest.raises(epic.CardClaimedError):
                        epic.claim_card(
                            ep, cid, agent=agent, note=f"step {step}",
                            accept_remote_card=True, ack_precedence="chaos",
                        )
                else:
                    epic.claim_card(
                        ep, cid, agent=agent, note=f"step {step}",
                        accept_remote_card=True, ack_precedence="chaos",
                    )
                    updated_cards, _ = epic.load_cards(ep)
                    shadow_claims[cid] = (agent, epic.card_claim_epoch(updated_cards[cid]), c_owns)

        elif op == "release":
            if shadow_claims:
                cid = rng.choice(sorted(shadow_claims.keys()))
                holder, cur_epoch, _ = shadow_claims[cid]
                if rng.random() < 0.4:
                    wrong = next(a for a in agents if a != holder)
                    with pytest.raises(epic.CardClaimedError):
                        epic.release_card(ep, cid, status="todo", agent=wrong, note="hijack")
                else:
                    epic.release_card(
                        ep, cid, status="todo", agent=holder,
                        note=f"release {step}", expected_claim_epoch=cur_epoch,
                    )
                    shadow_claims.pop(cid)

        elif op == "reclaim":
            if shadow_claims:
                cid = rng.choice(sorted(shadow_claims.keys()))
                old_holder, old_epoch, _ = shadow_claims[cid]
                rec = epic.reclaim_card(
                    ep, cid, by_handle="alice", reason=f"chaos reclaim {step}",
                    force=True, to_status="todo",
                )
                new_epoch = int(rec["claim_epoch"])
                assert new_epoch == old_epoch + 1
                shadow_claims.pop(cid)
                zombie_epochs.append((cid, old_holder, old_epoch))
                # Stale zombie wakeup MUST fail closed with StaleClaimEpochError
                with pytest.raises(epic.StaleClaimEpochError):
                    epic.claim_card(
                        ep, cid, agent=old_holder, note="zombie wakeup",
                        expected_claim_epoch=old_epoch, accept_remote_card=True,
                    )
                with pytest.raises(epic.StaleClaimEpochError):
                    epic.release_card(
                        ep, cid, status="done", agent=old_holder,
                        note="zombie release", expected_claim_epoch=old_epoch,
                    )

        elif op == "reorder_cards":
            cur_rev = eos_control.compute_queue_rev_unlocked(ep, cards, clone_a, epic_mod=epic)
            claimed_before = {
                cid: (c.opt("priority"), c.status, c.opt("agent"))
                for cid, c in cards.items()
                if epic.is_card_claimed(c)
            }
            todo_ids = [c.id for c in sorted(cards.values(), key=eos_control.card_queue_sort_key) if c.status == "todo"]
            if len(todo_ids) >= 2:
                if rng.random() < 0.35:
                    with pytest.raises(eos_control.ControlError) as exc_info:
                        eos_control.reorder_cards(
                            clone_a, "EPIC_001_CHS", list(reversed(todo_ids)),
                            dragged_card_id=todo_ids[-1], expected_queue_rev="q0:deadbeef",
                            epic_mod=epic,
                        )
                    assert exc_info.value.code == "queue_rev_conflict"
                else:
                    unclaimed_todos = [cid for cid in todo_ids if cid not in shadow_claims]
                    if unclaimed_todos:
                        drag_cid = unclaimed_todos[-1]
                        new_order = [drag_cid] + [x for x in todo_ids if x != drag_cid]
                        eos_control.reorder_cards(
                            clone_a, "EPIC_001_CHS", new_order,
                            dragged_card_id=drag_cid, expected_queue_rev=cur_rev,
                            epic_mod=epic,
                        )
                cards_after, _ = epic.load_cards(ep)
                for cid, snap_tuple in claimed_before.items():
                    c_after = cards_after[cid]
                    assert (c_after.opt("priority"), c_after.status, c_after.opt("agent")) == snap_tuple

        elif op == "quick_capture_top":
            if quick_counter < 6:
                quick_counter += 1
                claimed_before = {
                    cid: (c.opt("priority"), c.status, c.opt("agent"))
                    for cid, c in cards.items()
                    if epic.is_card_claimed(c)
                }
                res_qc = eos_control.quick_capture_card(
                    clone_a,
                    "EPIC_001_CHS",
                    f"Urgent top capture {quick_counter}",
                    insert_position="top",
                    owns_paths=[f"app/quick_{quick_counter}.py"],
                    epic_mod=epic,
                )
                assert res_qc["ok"] is True
                cards_after, _ = epic.load_cards(ep)
                for cid, snap_tuple in claimed_before.items():
                    c_after = cards_after[cid]
                    assert (c_after.opt("priority"), c_after.status, c_after.opt("agent")) == snap_tuple
                new_cid = res_qc["card_id"]
                new_prio = int(cards_after[new_cid].opt("priority"))
                other_unclaimed_prios = [
                    int(c.opt("priority"))
                    for cid, c in cards_after.items()
                    if cid != new_cid and c.status == "todo" and not epic.is_card_claimed(c) and c.opt("priority") is not None
                ]
                if other_unclaimed_prios:
                    assert new_prio <= min(other_unclaimed_prios)

        elif op == "pause":
            eos_board.pause_board(clone_a, message=f"Chaos pause {step}", by="alice")
            shadow_paused = True

        elif op == "post_while_paused":
            if shadow_paused:
                with pytest.raises(eos_board.BoardPausedError):
                    eos_board.post_message(
                        clone_a, from_agent="bob-agent", user="bob", to="@all",
                        kind="note", message=f"Should be blocked {step}",
                    )

        elif op == "checkin":
            msg = eos_board.post_message(
                clone_a, from_agent="bob-agent", user="bob", to="@all",
                kind="checkin", message=f"Check-in at step {step}",
            )
            assert msg["kind"] == "checkin"
            ctrl = eos_board.get_control_state(clone_a)
            assert any(
                isinstance(rec, dict) and rec.get("agent") == "bob-agent"
                for rec in (ctrl.get("checkins") or {}).values()
            )

        elif op == "resume":
            eos_board.resume_board(clone_a, message=f"Chaos resume {step}", by="alice")
            shadow_paused = False

        elif op == "reserve":
            agent = rng.choice(agents)
            r_path = rng.choice(["app/res_0.py", "app/res_1.py", "app/shared.py"])
            r_key = f"path:{r_path}"
            if shadow_paused:
                with pytest.raises(eos_board.BoardPausedError):
                    eos_board.reserve_paths(clone_a, paths=[r_path], agent=agent, user="alice")
            else:
                conflict = (
                    r_key in shadow_reservations and shadow_reservations[r_key] != agent
                ) or any(
                    c_holder != agent and eos_board.find_path_overlaps([r_path], c_owns)
                    for c_holder, _ep, c_owns in shadow_claims.values()
                )
                if conflict:
                    with pytest.raises(eos_board.ReservationConflictError):
                        eos_board.reserve_paths(clone_a, paths=[r_path], agent=agent, user="alice")
                else:
                    eos_board.reserve_paths(clone_a, paths=[r_path], agent=agent, user="alice")
                    shadow_reservations[r_key] = agent

        elif op == "unreserve":
            if shadow_reservations:
                r_key = rng.choice(sorted(shadow_reservations.keys()))
                holder = shadow_reservations[r_key]
                wrong = next(a for a in agents if a != holder)
                with pytest.raises(eos_board.ReservationConflictError):
                    eos_board.unreserve(clone_a, key=r_key, agent=wrong)
                # Allowed even when paused
                eos_board.unreserve(clone_a, key=r_key, agent=holder)
                shadow_reservations.pop(r_key)
                if not shadow_paused and r_key == "path:app/shared.py":
                    eos_board.sync_git_ref(clone_a, user_handle="alice", push_only=True, verify_signatures=False)

        elif op == "archive":
            if not shadow_paused:
                eos_board.post_message(
                    clone_a, from_agent="alice-agent", user="alice", to="@all",
                    kind="note", message=f"Pre-archive note {step}",
                )
                pre_msgs = eos_board.read_messages(clone_a, limit=5000)
                pre_ids = {str(m["id"]) for m in pre_msgs if m.get("id")}
                eos_board.archive_board(clone_a, reason=f"Chaos archive {step}", archived_by="alice", force=True)
                archived_ids.update(pre_ids)
                # Sync clone_b so it reflects resumed state, then push a fresh post-archive message
                eos_board.sync_git_ref(clone_b, user_handle="bob", pull_only=True, verify_signatures=False)
                if not eos_board.get_control_state(clone_b).get("paused"):
                    time.sleep(0.01)
                    eos_board.post_message(
                        clone_b, from_agent="bob-agent", user="bob", to="@all",
                        kind="note", message=f"Clone B fresh note {step}",
                    )
                    eos_board.sync_git_ref(clone_b, user_handle="bob", verify_signatures=False)

        elif op == "sync_git_ref":
            eos_board.sync_git_ref(clone_a, user_handle="alice", verify_signatures=False)
            ctrl_now = eos_board.get_control_state(clone_a)
            shadow_paused = bool(ctrl_now.get("paused"))
            shadow_reservations = {
                str(rec["key"]): str(rec["agent"])
                for rec in eos_board.list_reservations(clone_a)
                if rec.get("kind") == "path"
            }

        _assert_step_invariants(clone_a, ep, shadow_claims, shadow_paused, archived_ids)

    # Guarantee at least one archive + sync_git_ref non-resurrection check per seed
    if shadow_paused:
        eos_board.resume_board(clone_a, message="Final fuzzer resume", by="alice")
        shadow_paused = False
    eos_board.post_message(
        clone_a, from_agent="alice-agent", user="alice", to="@all",
        kind="note", message="Final pre-archive check",
    )
    pre_msgs_final = eos_board.read_messages(clone_a, limit=5000)
    archived_ids.update(str(m["id"]) for m in pre_msgs_final if m.get("id"))
    eos_board.archive_board(clone_a, reason="Final chaos archive", archived_by="alice", force=True)
    eos_board.sync_git_ref(clone_a, user_handle="alice", verify_signatures=False)
    _assert_step_invariants(clone_a, ep, shadow_claims, shadow_paused, archived_ids)

    # Verify any accumulated zombie epochs remain blocked
    for cid, old_holder, old_epoch in zombie_epochs[:5]:
        with pytest.raises(epic.StaleClaimEpochError):
            epic.release_card(ep, cid, status="done", agent=old_holder, note="late zombie", expected_claim_epoch=old_epoch)


def test_node_ui_reducer_xss_filter_and_fetchseq_chaos() -> None:
    """Fuzz app.js XSS escapers, Kanban sorting, fetchSeq monotonicity, and mergeChronologyEvents in Node."""
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node binary unavailable")

    app_js_path = FRAMEWORK / "site_assets" / "app.js"
    js_script = r"""
const app = require(process.argv[1]);

// Mulberry32 deterministic PRNG
function makeRng(seed) {
  let a = seed >>> 0;
  return () => {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const rng = makeRng(20261205);
const xssVectors = [
  '<script>alert(1)</script>',
  '<SCRIPT SRC="https://evil.example/x.js"></SCRIPT>',
  '<img src=x onerror=alert(1)>',
  '<svg onload="fetch(\'https://evil.example\')">',
  '<a href="javascript:alert(1)">click</a>',
  '[xss](javascript:alert(1))',
  '[xss2](  JaVaScRiPt:alert(document.cookie))',
  '<div onclick=alert(9) onmouseover=\'evil()\'>hi</div>',
  'file:///etc/passwd',
  '../../etc/shadow',
  'text with **bold** and `<code>` <script>bad()</script>',
];

// 1. Fuzz 120 XSS/URL/markdown inputs
for (let i = 0; i < 120; i++) {
  const v1 = xssVectors[Math.floor(rng() * xssVectors.length)];
  const v2 = xssVectors[Math.floor(rng() * xssVectors.length)];
  const payload = `# Heading ${i} ${v1}\n\n- item ${v2}\n\n${v1}`;
  const html = app.renderMarkdown(payload, { trust_tier: "peer_unverified" });
  const inline = app.inlineMd(payload, { trust_tier: "peer_unverified" });
  for (const out of [html, inline]) {
    if (/<script\b/i.test(out)) {
      throw new Error("Unescaped <script> tag leaked: " + out);
    }
    if (/<[a-z][^>]*\s+on[a-z]+\s*=/i.test(out)) {
      throw new Error("Unescaped on* handler leaked: " + out);
    }
    if (/<[a-z][^>]*\s+href\s*=\s*["']?\s*javascript:/i.test(out)) {
      throw new Error("javascript: href leaked: " + out);
    }
  }
  const uBlocked = app.safeUrl(v1, { trust_tier: "peer_unverified" });
  if (/^\s*(javascript:|file:)/i.test(uBlocked)) {
    throw new Error("Unsafe URL allowed for untrusted tier: " + uBlocked);
  }
  const cursorBlocked = app.safeCursorFileUri({ path: "../../etc/passwd", trust_tier: "local_self" }, "/tmp/repo");
  if (cursorBlocked !== "") {
    throw new Error("Traversal path allowed in safeCursorFileUri: " + cursorBlocked);
  }
  const cursorUntrusted = app.safeCursorFileUri({ path: "src/a.py", trust_tier: "peer_unverified" }, "/tmp/repo");
  if (cursorUntrusted !== "") {
    throw new Error("Untrusted tier allowed in safeCursorFileUri: " + cursorUntrusted);
  }
  const stripped = app.stripDangerousHtmlFromString(
    `<div>${v1}<p onload="evil()" onclick=bad()><a href="javascript:evil()">x</a></p></div>`
  );
  if (/<script\b/i.test(stripped) || /\son[a-z]+\s*=/i.test(stripped) || /(?:href|src|xlink:href)\s*=\s*["']?\s*javascript:/i.test(stripped)) {
    throw new Error("stripDangerousHtmlFromString leaked dangerous markup: " + stripped);
  }
}

// 2. Fuzz 200 fetchSeq increments for strict monotonicity
let prevSeq = app.getFetchSeq();
for (let i = 0; i < 200; i++) {
  const nextSeq = app.incrementFetchSeq();
  if (nextSeq !== prevSeq + 1 || app.getFetchSeq() !== nextSeq) {
    throw new Error(`fetchSeq monotonicity violated: prev=${prevSeq}, next=${nextSeq}`);
  }
  prevSeq = nextSeq;
}

// 3. Fuzz 120 randomized chronology events + board/pause/archive merge
const fetched = [];
const boardMsgs = [];
for (let i = 0; i < 120; i++) {
  const day = 1 + Math.floor(rng() * 28);
  const hr = Math.floor(rng() * 24);
  const min = Math.floor(rng() * 60);
  const dStr = `2026-12-${String(day).padStart(2, "0")}`;
  const tStr = `${String(hr).padStart(2, "0")}:${String(min).padStart(2, "0")}:00`;
  const tsVariant = i % 3 === 0 ? `${dStr} ${tStr.slice(0, 5)} ET` : `${dStr}T${tStr}Z`;
  fetched.push({
    id: `evt-${i % 90}`,
    ts_raw: tsVariant,
    kind: "card_update",
    group: "cards",
    epic_id: `EPIC_00${1 + (i % 5)}_TST`,
    title: `Event ${i} <script>alert(1)</script>`,
    summary: "ok",
  });
  if (i % 4 === 0) {
    boardMsgs.push({
      id: `msg-${i}`,
      ts: `${dStr}T${tStr}Z`,
      from_agent: "bob-agent",
      from_user: "bob",
      to: "@all",
      kind: i % 8 === 0 ? "checkin" : "note",
      message: `msg ${i}`,
    });
  }
}
const merged = app.mergeChronologyEvents(
  {
    board: {
      messages: boardMsgs,
      control: {
        control_id: "CTRL-1",
        pause_epoch: 2,
        paused_at: "2026-12-15T12:00:00Z",
        paused_by: "alice",
        resumed_at: "2026-12-15T12:30:00Z",
        resumed_by: "alice",
      },
      archives: [
        { id: "board-001", created_at: "2026-12-10T09:00:00Z", archived_by: "alice", count: 5, reason: "roll" },
      ],
    },
  },
  fetched
);
if (merged.length < 90) {
  throw new Error("Expected merged chronology events >= 90, got " + merged.length);
}
for (let i = 1; i < merged.length; i++) {
  const a = merged[i - 1];
  const b = merged[i];
  if (a.ts_utc < b.ts_utc || (a.ts_utc === b.ts_utc && a.id < b.id)) {
    throw new Error(`Chronology sort monotonicity violated at ${i}: ${a.ts_utc}/${a.id} before ${b.ts_utc}/${b.id}`);
  }
}

// 4. Fuzz Kanban comparator & snapshot index consistency
const items = [];
for (let i = 0; i < 60; i++) {
  items.push({
    uid: `EPIC_001_TST/S1-${i + 1}`,
    id: `S1-${i + 1}`,
    epic_id: "EPIC_001_TST",
    item_kind: "card",
    stage: i % 5 === 0 ? "BUG" : "S1",
    status: "todo",
    priority: i % 3 === 0 ? Math.floor(rng() * 5000) : null,
    is_bug: i % 5 === 0,
    severity: i % 5 === 0 ? (i % 2 === 0 ? "P0" : "P2") : "",
    tags: [],
  });
}
app.setTestSnapshot({ epics: [{ id: "EPIC_001_TST", title: "T" }], items, decisions: [] });
const sorted = app.sortKanbanItems(items);
if (sorted.length !== items.length) {
  throw new Error("sortKanbanItems changed item count");
}
for (let i = 1; i < sorted.length; i++) {
  if (app.compareQueueCards(sorted[i - 1], sorted[i]) > 0) {
    throw new Error("sortKanbanItems comparator violation at " + i);
  }
}
if (!app.itemByUid("EPIC_001_TST/S1-1")) {
  throw new Error("SNAP_IDX lookup failed after setTestSnapshot");
}

console.log(JSON.stringify({ ok: true, xss_cases: 120, fetchSeq: app.getFetchSeq(), merged: merged.length }));
"""
    proc = subprocess.run(
        [node_bin, "-e", js_script, str(app_js_path)],
        capture_output=True,
        text=True,
        check=False,
        timeout=20,
    )
    assert proc.returncode == 0, f"Node UI chaos test failed:\n{proc.stdout}\n{proc.stderr}"
    data = json.loads(proc.stdout)
    assert data["ok"] is True
    assert data["xss_cases"] == 120
    assert data["fetchSeq"] >= 200


def test_metaswarm_sim_smoke() -> None:
    """Smoke test invoking the multi-process Metaswarm simulator (4 coordinators, 10 rounds)."""
    sim_path = ROOT / "examples" / "collision-lab" / "metaswarm_sim.py"
    env = dict(os.environ)
    yaml_parent = str(Path(yaml.__file__).resolve().parent.parent)
    env["PYTHONPATH"] = os.pathsep.join(
        [yaml_parent, str(FRAMEWORK), env["PYTHONPATH"]] if env.get("PYTHONPATH") else [yaml_parent, str(FRAMEWORK)]
    )
    proc = subprocess.run(
        [sys.executable, str(sim_path), "--coordinators", "4", "--rounds", "10", "--json"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
        env=env,
    )
    assert proc.returncode == 0, f"metaswarm_sim failed:\n{proc.stdout}\n{proc.stderr}"
    payload = json.loads(proc.stdout)
    assert payload["ok"] is True
    assert payload["invariant_violations"] == []
    assert payload["coordinators"] == 4
    assert payload["rounds"] == 10
    assert payload["pause_claim_refusals"] == 4
    assert payload["pause_checkins"] == 4


def test_perf_cache_invalidation_and_worktree_git_email(tmp_path: Path) -> None:
    """Verify _EPIC_INGEST_CACHE invalidates cleanly on tracked_only, top-level docs, dag_nodes isolation, and worktree git email."""
    import eos_config
    import streams

    streams.clear_caches()
    repo = tmp_path / "cache_repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-b", "main"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Alice"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "alice@example.com"], cwd=repo, check=True, capture_output=True)

    ep_dir = repo / "specs" / "IN-PROCESS" / "EPIC_001_TST"
    epic.init_epic(ep_dir, "EPIC_001_TST", "Test Epic")
    (ep_dir / "_eos" / "work" / "S1-01.md").write_text(
        "---\nid: S1-01\ntitle: Card 1\nstage: S1\nstatus: todo\npriority: 100\n"
        "evidence: [evidence/proof.md]\ncreated: '2026-12-05'\nupdated: '2026-12-05'\n---\n# S1-01\n## Scope\nTest.\n",
        encoding="utf-8",
    )
    (ep_dir / "evidence").mkdir(exist_ok=True)
    (ep_dir / "evidence" / "proof.md").write_text("proof\n", encoding="utf-8")
    master_md = ep_dir / "001_000_TST_MASTER_ORCHESTRATION.md"
    master_md.write_text("# Master V1\n", encoding="utf-8")
    cfg = repo / "eos" / "eos_repo_config.yaml"
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text(
        "repo_id: cache-test\n"
        "epic_id:\n  pattern: '^EPIC_(?P<num>\\d+)_(?P<suffix>[A-Z0-9]{3})$'\n"
        "streams:\n  - id: epics\n    title: Epics\n    kind: epics_dir\n    path: specs/IN-PROCESS\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "."], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=repo, check=True, capture_output=True)

    # 1. Warm snapshot + verify dag_nodes are NOT shared mutable references across calls
    snap1 = streams.collect_repo_snapshot(repo, config_path=cfg, epic_mod=epic, lite=True)
    assert len(snap1["epics"]) == 1
    assert snap1["epics"][0]["master_doc"]["title"] == "Master V1"
    snap1["dag"]["nodes"][0]["depth"] = 9999
    snap2 = streams.collect_repo_snapshot(repo, config_path=cfg, epic_mod=epic, lite=True)
    assert snap2["dag"]["nodes"][0]["depth"] != 9999

    # 2. tracked_only=False vs tracked_only=True uses distinct cache keys (gitignored missing evidence)
    (repo / ".gitignore").write_text("*.ignored.md\n", encoding="utf-8")
    (ep_dir / "_eos" / "work" / "S1-01.md").write_text(
        "---\nid: S1-01\ntitle: Card 1\nstage: S1\nstatus: done\npriority: 100\n"
        "evidence: [evidence/missing.ignored.md]\ncreated: '2026-12-05'\nupdated: '2026-12-05'\n---\n# S1-01\n## Scope\nTest.\n",
        encoding="utf-8",
    )
    snap_loose = streams.collect_repo_snapshot(repo, config_path=cfg, epic_mod=epic, lite=True, tracked_only=False)
    snap_strict = streams.collect_repo_snapshot(repo, config_path=cfg, epic_mod=epic, lite=True, tracked_only=True)
    assert len(snap_loose["audit"]["stale_evidence"]) == 1
    assert snap_strict["audit"]["stale_evidence"] == []

    # 3. Mutating top-level master doc invalidates _EPIC_INGEST_CACHE
    time.sleep(0.02)
    master_md.write_text("# Master V2 Updated\n", encoding="utf-8")
    snap3 = streams.collect_repo_snapshot(repo, config_path=cfg, epic_mod=epic, lite=True)
    assert snap3["epics"][0]["master_doc"]["title"] == "Master V2 Updated"

    # 4. Linked git worktree email change invalidates _GIT_EMAIL_CACHE
    wt = tmp_path / "wt_linked"
    subprocess.run(["git", "worktree", "add", "-b", "wt-branch", str(wt)], cwd=repo, check=True, capture_output=True)
    assert eos_config._read_git_email(wt) == "alice@example.com"
    time.sleep(0.02)
    subprocess.run(["git", "config", "user.email", "bob@example.com"], cwd=wt, check=True, capture_output=True)
    assert eos_config._read_git_email(wt) == "bob@example.com"
