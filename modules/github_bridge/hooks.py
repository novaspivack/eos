"""Hooks the EOS core calls only when the repo config enables this module (``modules: [github_bridge]``).

With the module off, the core never imports this file and its behaviour is unchanged.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

try:
    from . import bridge  # noqa: E402
except ImportError:
    import bridge  # noqa: E402

MODULE_NAME = bridge.MODULE_NAME
CARD_SCHEMA = bridge.CARD_SCHEMA

GitHubBridgeGateError = bridge.GitHubBridgeGateError
parse_github_community_events = bridge.parse_github_community_events
sync_github_community_inbox = bridge.sync_github_community_inbox
canonical_github_reply_hash = bridge.canonical_github_reply_hash
build_github_reply_payload = bridge.build_github_reply_payload
send_github_community_reply = bridge.send_github_community_reply
build_autopilot_pr_payload = bridge.build_autopilot_pr_payload
create_autopilot_draft_pr = bridge.create_autopilot_draft_pr
FORK_CONTRIBUTOR_CLAIM_GATE_DECISIONS = bridge.FORK_CONTRIBUTOR_CLAIM_GATE_DECISIONS
evaluate_fork_contributor_claim_gate = bridge.evaluate_fork_contributor_claim_gate
parse_issue_workunit = bridge.parse_issue_workunit
count_active_contributor_claims = bridge.count_active_contributor_claims
work_issue = bridge.work_issue


def _handle_gh_check_pr(args: argparse.Namespace, _epic_mod: Any) -> int:
    card_ids = [part.strip() for part in str(args.cards or "").split(",") if part.strip()] if args.cards else None
    diff_text = sys.stdin.read() if getattr(args, "stdin", False) else None
    eff_repo: Path | None = None
    if getattr(args, "repo", None) is not None:
        eff_repo = Path(args.repo).expanduser().resolve()
    elif getattr(args, "epic", None):
        ep_tmp = _epic_mod.load_epic(args.epic)
        eff_repo = Path(ep_tmp.repo_root or ep_tmp.root).resolve()
    else:
        eff_repo = Path.cwd().resolve()

    res = bridge.eos_proof.run_pr_proof_check(
        eff_repo,
        epic_path=getattr(args, "epic", None),
        card_ids=card_ids,
        pr_meta_file=getattr(args, "pr_meta_file", None),
        auto_discover=bool(getattr(args, "auto_discover", False)),
        diff_file=getattr(args, "diff_file", None),
        diff_text=diff_text,
        base=getattr(args, "base", None),
        head=getattr(args, "head", None),
        strict=bool(getattr(args, "strict", False)),
        strict_scope=True if getattr(args, "strict_scope", False) else None,
        require_cross_model=True if getattr(args, "require_cross_model", False) else None,
        require_signed_commits=True if getattr(args, "require_signed_commits", False) else None,
        include_usage=bool(getattr(args, "include_usage", False)),
    )

    if getattr(args, "json_out", None) is not None:
        out_p = Path(args.json_out).expanduser().resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        _epic_mod.atomic_write_text(out_p, json.dumps(res, indent=2) + "\n", encoding="utf-8")

    fmt = str(getattr(args, "output_format", "md") or "md").strip().lower()
    if fmt == "json":
        print(json.dumps(res, indent=2))
    elif fmt == "check-run":
        print(json.dumps(res["check_run"], indent=2))
    else:
        print(res["markdown"], end="")
    return int(res["exit_code"])


def _find_gh_check_pr_parser(subparsers: Any) -> Any | None:
    choices = getattr(subparsers, "choices", None)
    gh_parser = choices.get("gh") if isinstance(choices, dict) else None
    if gh_parser is None:
        return None
    sub_actions = getattr(gh_parser, "_subparsers", None)
    group_actions = getattr(sub_actions, "_group_actions", ()) if sub_actions is not None else ()
    for act in group_actions:
        act_choices = getattr(act, "choices", None)
        if isinstance(act_choices, dict) and "check-pr" in act_choices:
            return act_choices["check-pr"]
    return None


def validate(epic: Any, cards: dict, rep: Any) -> None:
    """Validate GitHub-linked cards for duplicate ``external_refs`` and external origin metadata."""
    bridge.validate(epic, cards, rep)


def register_cli(subparsers: Any, common_parent: Any) -> None:
    """Register ``epic.py gh ...`` subcommands (including ``check-pr``)."""
    bridge.register_cli(subparsers, common_parent)
    chk_parser = _find_gh_check_pr_parser(subparsers)
    if chk_parser is not None:
        opt_actions = getattr(chk_parser, "_option_string_actions", {})
        if "--require-signed-commits" not in opt_actions:
            chk_parser.add_argument(
                "--require-signed-commits",
                dest="require_signed_commits",
                action="store_true",
                help="require valid GPG/SSH/X.509 commit signatures across PR commits",
            )
        chk_parser.set_defaults(_module_handler=_handle_gh_check_pr)


def site_snapshot(repo_root: Any, exclude_private: bool = False) -> dict[str, Any]:
    """Return JSON-primitive Dashboard projection under ``snapshot['modules']['github_bridge']``."""
    return bridge.site_snapshot(repo_root, exclude_private=exclude_private)
