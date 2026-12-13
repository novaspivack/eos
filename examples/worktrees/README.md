# Optional worktree examples (Legacy Preview Helper)

> **Migration note (`v1.5.0`):** SwarmCNS now ships first-class native Git worktree lifecycle management (`epic.py claim --worktree`, `epic.py worktree list|spawn|bind|check|gc`) and archive-before-reset time-travel rollback (`epic.py rewind`) in `framework/cns_worktree.py` and `framework/cns_rewind.py`. See the **[Worktree & `eos rewind` Handbook](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md)** for full production usage; the standalone script below remains preserved as a lightweight preview/inspect example.

These examples support isolated agent tasks and explicit handoffs. They are generic preview helpers informed by SwarmCNS's worktree metadata and synthetic tests.

Use Python 3.10+ and Git 2.36+ on a trusted local macOS/Linux filesystem. The example
uses Git's stable, NUL-delimited machine-readable output. Validation in this release
used the exact environment recorded in `docs/VERIFICATION.md`; other Git/platform
combinations have not been certified.

**Keep `worktree.enabled: false` and `validate.worktree_check: false`.** This helper
does not implement the core's missing worktree modules or checkpoint adapter. SwarmCNS
can still record `agent`, `worktree`, `branch` and `started` fields on a card. The
helper prints suggested metadata; it never edits the card or declares work done.

## Inspect before starting

Run from the SwarmCNS checkout, using the full path to a consuming project:

```sh
python examples/worktrees/worktree_example.py list --repo /path/to/project
```

The report distinguishes primary/linked repository locations by their shared Git
directory and includes detached, locked or bare entries. It does not fetch remote
refs. A bare repository can be listed, but this example deliberately creates trees
only from a non-bare checkout. Creation and inspection require a valid commit;
an unborn or unreadable HEAD is an error, never a clean result.

## One bounded task: preview, then create

Choose an existing parent directory outside the project and its other worktrees.
The final destination must not exist. Create the parent yourself if needed.

```sh
python examples/worktrees/worktree_example.py create \
  --repo /path/to/project \
  --path /path/to/work-areas/task-one \
  --branch agent/task-one --base main --agent worker-one
```

This only prints a plan. Review `base_commit`, `path`, `branch` and `common_dir`.
Apply the same command with `--apply --expected-base <base_commit_from_plan>`:

```sh
python examples/worktrees/worktree_example.py create \
  --repo /path/to/project \
  --path /path/to/work-areas/task-one \
  --branch agent/task-one --base main --agent worker-one \
  --apply --expected-base <base_commit_from_plan>
```

Replace the angle-bracket placeholder with the actual commit before running. A
changed base fails rather than silently creating from a new revision. Git creates a
new local branch at that exact commit without switching the original checkout,
copying its uncommitted changes, or configuring branch tracking. The example refuses
branch collisions, occupied destinations, final-path symlinks and nesting inside
existing trees or Git metadata. Parent aliases are resolved to canonical paths and
shown in the plan. Repeating an already-matching linked path/branch/base returns
`exists_matching` without changes; this does not establish the agent's ownership.

Use only a repository whose configuration you trust. Normal checkout may execute
configured hooks or filters, which can have their own effects or network activity.
The helper itself does not fetch or push. If Git partly creates a branch or tree
before failing, the helper leaves it intact for inspection instead of deleting it.
It does not defend against a hostile process concurrently replacing directories.

In the consuming project, associate the actual path with its own SwarmCNS work card:

```sh
python eos/epic.py status S1-01 in_progress --epic specs/EPIC_001_DEM \
  --note "Started the bounded task in an isolated checkout" \
  --agent worker-one --worktree /path/to/work-areas/task-one --branch agent/task-one
```

Use the project's actual card and epic; the identifiers above are examples. An agent
label is descriptive metadata, not a permission grant or authentication mechanism.

## Parallel independent tasks

Give another worker a different branch and destination, such as `agent/task-two`
and `/path/to/work-areas/task-two`. Pin the same reviewed base if tasks are independent.
Keep their file scopes disjoint. A dependent task must wait for accepted prerequisites
or use an explicitly reviewed dependency commit; separate worktrees do not resolve
semantic dependencies or merge conflicts.

One orchestrator owns the authoritative SwarmCNS records. Linked Git worktrees share
refs and repository configuration, but each has its own checked-out files. Do not
let independent agents maintain divergent copies of the same authoritative card.
Use the chosen control checkout for card updates, decisions and checkpoints.

## Inspect and hand off

Stop the task's writer before taking a handoff snapshot:

```sh
python examples/worktrees/worktree_example.py inspect \
  --repo /path/to/project --path /path/to/work-areas/task-one \
  --agent worker-one --integration-ref main
```

The JSON records exact HEAD, branch, agent label, common directory, changes,
in-progress Git operations and the exact integration-ref commit. It distinguishes
tracked/staged modifications, untracked files (`??`), ignored files (`!!`), renames
and submodule state. It reports upstream configuration separately: no upstream does
not mean the work is lost or unmerged. Remote-tracking refs are local cached refs;
this tool makes no claim that they are current.

To use the same observation as a conservative Git-only check:

```sh
python examples/worktrees/worktree_example.py check \
  --repo /path/to/project --path /path/to/work-areas/task-one \
  --agent worker-one --integration-ref main
```

Exit `0` means there were no observed changes, untracked/ignored entries or active
Git operations, and HEAD is an ancestor of the explicit integration target. Exit `1`
means those conditions were not met; exit `2` means an input or Git operation failed.
The check is observational, not locked. It cannot authorize deletion, prove test
results, grant release approval or establish that a semantic task is complete.
Ignored files may contain useful local data and are deliberately reported. Squash or
cherry-pick integration can fail the ancestry check even when equivalent changes were
accepted; record a reviewed disposition rather than bypassing or rewriting history.

Record test commands, results, limitations and the exact reviewed commit separately
in the card's handoff. `--clear-agent` clears the running-agent marker but preserves
worktree/branch metadata. Use `--clear-worktree` only after a separately verified,
authorized disposition; it merely removes metadata and never cleans Git files.
The helper offers no deletion, removal, pruning, reset, cleanup, merge or push command.

## Adoption

The main installer copies only the framework and sample agent guidance. This optional
helper remains in `examples/worktrees/`. Run it from this checkout, or deliberately
copy the standalone Python file into a reviewed location in a consuming project,
without overwriting existing tools. Merge the relevant guidance from
`instructions/AGENTS.example.md`; do not replace existing project instructions.

## References

- [Git worktree: creation and porcelain output](https://git-scm.com/docs/git-worktree)
- [Git status: porcelain v2 and submodule state](https://git-scm.com/docs/git-status)
- [Git rev-parse: repository paths and revision verification](https://git-scm.com/docs/git-rev-parse)
- [Git merge-base: ancestry checks](https://git-scm.com/docs/git-merge-base)

Consulted 24 November 2026. These examples are local Git workflow helpers, not a
distributed worker runtime or a substitute for SwarmCNS's source and approval discipline.
