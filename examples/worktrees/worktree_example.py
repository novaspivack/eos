#!/usr/bin/env python3
"""Optional Git worktree example: preview/create, inspect and prepare a handoff.

This does not enable EOS's unfinished worktree integration. It never changes a
card, commits, merges, fetches, pushes, removes, prunes, resets or cleans a tree.
Creation uses normal Git checkout semantics; use only a trusted repository whose
hooks and filters you have reviewed. Agent labels are metadata, not access control.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys


class WorktreeError(Exception):
    pass


class JsonParser(argparse.ArgumentParser):
    def error(self, message):
        print(json.dumps({"status": "error", "error": message, "git_check_passed": False}), file=sys.stderr)
        self.exit(2)


def git(repo, *args, allowed=(0,)):
    env = os.environ.copy()
    # Repository-selection overrides must not redirect an explicit --repo request.
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE", "GIT_NAMESPACE",
                "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES"):
        env.pop(key, None)
    env["GIT_TERMINAL_PROMPT"] = "0"
    result = subprocess.run(
        ["git", "--no-optional-locks", "-C", str(repo), *args],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
    )
    if result.returncode not in allowed:
        detail = os.fsdecode(result.stderr).strip()
        raise WorktreeError(f"Git failed ({result.returncode}): {detail}")
    return result


def value(repo, *args):
    # Git appends one record terminator; the path itself may end in a newline.
    return os.fsdecode(git(repo, *args).stdout).removesuffix("\n")


def identity(repo):
    path = Path(repo).expanduser().resolve(strict=True)
    bare = value(path, "rev-parse", "--is-bare-repository") == "true"
    common = Path(value(path, "rev-parse", "--path-format=absolute", "--git-common-dir")).resolve()
    root = None if bare else str(Path(value(path, "rev-parse", "--show-toplevel")).resolve())
    return {"repository": str(path), "common_dir": str(common), "bare": bare, "root": root}


def registered(repo):
    data = git(repo, "worktree", "list", "--porcelain", "-z").stdout
    result = []
    for block in data.split(b"\0\0"):
        if not block.strip(b"\0"):
            continue
        item = {"branch": None, "detached": False, "bare": False}
        for field in block.split(b"\0"):
            if not field:
                continue
            key, _, raw = field.partition(b" ")
            text = os.fsdecode(raw)
            if key == b"worktree":
                item["path"] = str(Path(text).resolve())
            elif key == b"HEAD":
                item["head"] = text if text.strip("0") else None
            elif key == b"branch":
                item["branch"] = text.removeprefix("refs/heads/")
            elif key in (b"detached", b"bare"):
                item[os.fsdecode(key)] = True
            elif key in (b"locked", b"prunable"):
                item[os.fsdecode(key)] = text or True
            else:
                raise WorktreeError("Unrecognized worktree record; inspect with Git before proceeding.")
        if "path" not in item:
            raise WorktreeError("Incomplete Git worktree record.")
        item["is_main"] = not result
        result.append(item)
    return result


def commit(repo, ref):
    if not ref or ref.startswith("-") or any(c in ref for c in "\r\n\0"):
        raise WorktreeError("Use an explicit valid commit or ref.")
    return value(repo, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}")


def ancestor(repo, head, target):
    return git(repo, "merge-base", "--is-ancestor", head, target, allowed=(0, 1)).returncode == 0


def agent_label(label):
    if not label.strip() or len(label) > 120 or any(ord(c) < 32 for c in label):
        raise WorktreeError("Use a nonempty agent label of at most 120 printable characters.")
    return label


def create(args):
    context = identity(args.repo)
    if context["bare"]:
        raise WorktreeError("This creation example requires a non-bare checkout.")
    repo = Path(context["root"])
    if identity(repo)["common_dir"] != context["common_dir"]:
        raise WorktreeError("Resolved checkout does not match the selected repository.")
    agent_label(args.agent)
    branch = args.branch
    if not branch or branch.startswith(("-", "refs/")) or any(c in branch for c in "\r\n\0"):
        raise WorktreeError("Use a short branch name, not an option or full refs/ path.")
    if value(repo, "check-ref-format", "--branch", branch) != branch:
        raise WorktreeError("Use a literal branch name, not a previous-checkout abbreviation.")
    base = commit(repo, args.base)
    if args.apply and not args.expected_base:
        raise WorktreeError("Preview first; --apply requires --expected-base with the displayed commit.")
    if args.expected_base and args.expected_base != base:
        raise WorktreeError("Base changed or expected commit differs. Review a new plan before applying.")

    raw = Path(args.path).expanduser()
    if raw.is_symlink():
        raise WorktreeError("A worktree destination must not be a symlink.")
    # Require an existing parent. Resolve aliases before containment/identity checks.
    parent = raw.absolute().parent.resolve(strict=True)
    target = parent / raw.name
    trees = registered(repo)
    existing = next((w for w in trees if Path(w["path"]) == target), None)
    plan = {**context, "status": "planned", "path": str(target), "branch": branch,
            "base_ref": args.base, "base_commit": base, "agent": args.agent,
            "agent_is_authorization": False, "mutated": False}
    if existing is not None:
        if existing is trees[0]:
            raise WorktreeError("The primary checkout cannot be an agent worktree destination.")
        if (not existing["bare"] and existing["branch"] == branch and target.is_dir()
                and identity(target)["common_dir"] == context["common_dir"]
                and ancestor(repo, base, commit(target, "HEAD"))):
            return {**plan, "status": "exists_matching", "head": commit(target, "HEAD")}
        raise WorktreeError("Destination is already registered with different state; no changes made.")
    forbidden = [Path(w["path"]) for w in trees] + [Path(context["common_dir"])]
    if any(target == p or target.is_relative_to(p) for p in forbidden):
        raise WorktreeError("Choose a destination outside existing worktrees and Git metadata.")
    if os.path.lexists(target):
        raise WorktreeError("Destination already exists; no files will be overwritten.")
    exists = git(repo, "show-ref", "--verify", "--quiet", "refs/heads/" + branch, allowed=(0, 1))
    if exists.returncode == 0:
        raise WorktreeError("Branch already exists; use a new branch name.")
    if not args.apply:
        return plan
    # Pin to the reviewed OID, never a moving name. Git exclusively creates the
    # branch/tree; on partial failure leave both for manual inspection, no rollback.
    try:
        git(repo, "worktree", "add", "--no-track", "-b", branch, "--", str(target), base)
    except WorktreeError as exc:
        raise WorktreeError(f"Creation failed; inspect Git's registered trees and branches. "
                            f"No cleanup was attempted. {exc}") from exc
    current = next((w for w in registered(repo) if w["path"] == str(target)), None)
    if (current is None or current["branch"] != branch or current.get("head") != base
            or identity(target)["common_dir"] != context["common_dir"]):
        raise WorktreeError("Post-create state differs from the plan. Preserve it and inspect manually.")
    return {**plan, "status": "created", "head": base, "mutated": True}


def changes(repo):
    raw = git(repo, "status", "--porcelain=v2", "-z", "--untracked-files=all",
              "--ignored=matching", "--ignore-submodules=none").stdout.split(b"\0")
    result = []
    i = 0
    while i < len(raw):
        row = raw[i]
        i += 1
        if not row:
            continue
        kind = row[:1]
        if kind in (b"?", b"!"):
            result.append({"status": "??" if kind == b"?" else "!!", "path": os.fsdecode(row[2:])})
            continue
        limit = {b"1": 8, b"2": 9, b"u": 10}.get(kind)
        if limit is None:
            raise WorktreeError("Unknown status record; cleanliness cannot be established.")
        fields = row.split(b" ", limit)
        if len(fields) != limit + 1:
            raise WorktreeError("Incomplete status record; cleanliness cannot be established.")
        record = {"status": os.fsdecode(fields[1]), "submodule": os.fsdecode(fields[2]),
                  "path": os.fsdecode(fields[-1])}
        if kind == b"2":
            if i >= len(raw) or not raw[i]:
                raise WorktreeError("Incomplete rename record.")
            record["original_path"] = os.fsdecode(raw[i])
            i += 1
        result.append(record)
    return result


def inspect(args):
    context = identity(args.repo)
    agent_label(args.agent)
    target = Path(args.path).expanduser().resolve(strict=True)
    entries = registered(args.repo)
    record = next((w for w in entries if Path(w["path"]) == target), None)
    if record is None or record["bare"]:
        raise WorktreeError("Path must identify a registered non-bare worktree in the selected repository.")
    if identity(target)["common_dir"] != context["common_dir"]:
        raise WorktreeError("Worktree belongs to a different repository.")
    head = commit(target, "HEAD")  # unborn/unreadable HEAD fails, never reports clean
    state = changes(target)
    operations = []
    for name in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "REBASE_HEAD",
                 "rebase-merge", "rebase-apply", "sequencer", "BISECT_START"):
        path = Path(value(target, "rev-parse", "--path-format=absolute", "--git-path", name))
        if path.exists():
            operations.append(name)
    upstream = None
    if record["branch"]:
        upstream = value(target, "for-each-ref", "--format=%(upstream)",
                         "refs/heads/" + record["branch"]) or None
    relation = None
    if args.integration_ref:
        destination = commit(target, args.integration_ref)
        counts = value(target, "rev-list", "--left-right", "--count", destination + "..." + head).split()
        relation = {"ref": args.integration_ref, "commit": destination,
                    "head_contained": ancestor(target, head, destination),
                    "commits_behind": int(counts[0]), "commits_ahead": int(counts[1])}
    if commit(target, "HEAD") != head:
        raise WorktreeError("HEAD changed during inspection; stop the writer and inspect again.")
    return {**context, "path": str(target), "head": head, "branch": record["branch"],
            "detached": record["detached"], "agent": args.agent, "agent_is_authorization": False,
            "changes": state, "active_operations": operations, "upstream": upstream,
            "integration": relation, "remote_refs_fetched": False,
            "observations_are_not_locked": True,
            "git_check_passed": not state and not operations and bool(relation and relation["head_contained"]),
            "tests_or_acceptance_verified": False,
            "eos_card_metadata": {"agent": args.agent, "worktree": str(target), "branch": record["branch"]}}


def main(argv=None):
    parser = JsonParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list", help="Read registered worktrees, including bare/detached entries")
    listing.add_argument("--repo", required=True)
    creation = commands.add_parser("create", help="Preview by default; apply only the reviewed base commit")
    for name in ("repo", "path", "branch", "base", "agent"):
        creation.add_argument("--" + name, required=True)
    creation.add_argument("--apply", action="store_true")
    creation.add_argument("--expected-base")
    for name in ("inspect", "check"):
        cmd = commands.add_parser(name, help="Read-only Git state and draft EOS handoff metadata")
        for arg in ("repo", "path", "agent"):
            cmd.add_argument("--" + arg, required=True)
        cmd.add_argument("--integration-ref", required=name == "check")
    args = parser.parse_args(argv)
    try:
        if args.command == "create":
            result = create(args)
        elif args.command == "list":
            result = {**identity(args.repo), "worktrees": registered(args.repo)}
        else:
            result = inspect(args)
        print(json.dumps(result, indent=2, ensure_ascii=True))
        return 1 if args.command == "check" and not result["git_check_passed"] else 0
    except (WorktreeError, OSError, ValueError) as exc:
        print(json.dumps({"status": "error", "error": str(exc), "git_check_passed": False}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
