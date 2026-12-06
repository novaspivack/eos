# Architecture and operating limits

## Record ownership

`epic.py` reads Markdown/YAML work cards, decisions, charter, plan, live handoff and
history. Derived ledger, dependency diagram and brief are rebuilt from those records.
The `PAP` stage is a standing artifact ledger, excluded from the execution queue.
Work status, evidence disposition and publication readiness are separate dimensions.

`audit_state.py` verifies exact Markdown section hashes, rejects duplicate keys and
ambiguous headings, and exposes stale claims as `NEEDS_REVIEW` without a current
verdict. A dependency edge records a review prerequisite; it does not prove implication.

`claim_store.py` preserves a frozen legacy registry and writes immutable claim
versions plus manifests. Exclusive file creation acquires a local writer marker;
preimage checks guard authority changes. A new authority pointer is atomically
replaced after durable staging. Recovery removes only a dead owner's unchanged
marker; a live or reused PID requires review. Rollback checks the authority digest.
Before/after-switch process termination, overlapping writers, tamper and rollback
are tested with synthetic local files. These are local POSIX guarantees, not
multi-host leases or fencing.

`knowledge.py` builds sharded lexical inventories and federates records without a
database. Context/accepted fingerprints expose drift and receiving review duties.
Lexical declarations may include text a language parser would reject: inventory is
not compilation, scientific review or a proof checker. Source configurations are
trusted local inputs, not an untrusted-server API.

`paper_trail.py` is the stronger optional artifact lifecycle. Namespaced identities
prevent accidental cross-project number reuse. Exact-subject receipts bind technical
review, manuscript instruction, verification and publication separately. History is
hash-linked, uses a local `flock`, checks expected revision and refuses record/receiver
deletion. The committed tip detects missing history and orphan writes. Recovery is
diagnosis only; it does not silently adopt or discard a crashed revision.

The compatibility module in `integrations/legacy_lifecycle/` preserves an older
lifecycle API and its signed-edition display behavior. It is not loaded by default
and uses a different ledger schema. It does not claim the stronger lifecycle's
explicit-tip recovery guarantees. Migration requires reviewed field mapping and
preservation tests; there is no automatic schema conversion.

## Important boundaries

- Individual `epic.py` Markdown/YAML/HTML writes route through `framework/_atomic.py`
  (same-directory `mkstemp` + `flush` + `os.fsync` + `os.replace`) so a crash mid-write
  does not truncate an existing file to zero bytes. Multi-file checkpoints remain
  coordinated single-writer updates, not multi-file ACID transactions; coordinate one
  writer per epic and keep backups.
- `epic.py site build` and `epic.py site serve` are strictly read-only projections of
  Git-native EOS files, Markdown tables/notes, and `knowledge.py` inventories. The live
  server refuses non-loopback bind hosts (`127.0.0.1` / `localhost` / `::1` only) and
  rejects mutating HTTP verbs (`405`). Always output static builds to a gitignored path
  (default `.eos-site/`) and use `--exclude-private` before sharing snapshots externally.
- Generated files may be rebuilt, but concurrent manual edits to authoritative Markdown
  still require coordination. No process survival or pod-replacement runtime is
  implemented here.
- The two journal protocols rely on a suitable local filesystem and cooperative
  writers. They have not been validated for shared network volumes, Windows,
  distributed locks or malicious concurrent modification.
- Receipts, authors and approvals are local metadata, not cryptographic signatures,
  identity verification, role-based authorization or permission to act externally.
- Core worktree integration remains disabled; enabling it without the full adapter
  is an error. `examples/worktrees/` provides a separate optional preview/create and
  inspection helper. It does not satisfy the core checkpoint contract, manage EOS
  cards, authenticate agent ownership or coordinate distributed execution.
- Some legacy schemas and conventions remain intentionally narrow: stage/ID formats,
  an America/New_York timestamp convention, and Markdown headings. Owner labels are
  generalized through configuration; scientific subject matter is not embedded.
- `eos_orchestrator.py` provides an optional pure-stdlib outer-loop Watchdog,
  deterministic conflict adjudicator, and Skeptic QA auditor (`orchestrator.enabled`
  defaults to `false` in `solo` mode and `true` in `multi_user` mode). It enforces
  monotonic `min_authority` ceilings (`Master -> Parent -> Project`), cycle/depth
  termination at the Root Human Owner Inbox, unconditional bypass of non-delegable
  Root Human Escapes, and strict non-nested lock ordering (`board_lock` is never nested
  with `epic_lock`).

## Extending EOS

Plugins provide `run`, `generated_files`, and `brief_section` hooks. The default
optional audit adapter activates only when an `_eos/audit/` directory is installed;
an incomplete installed registry fails validation. The lifecycle adapter activates
when its committed tip exists. Inspect plugin code before enabling it: plugins run
with the user's filesystem permissions. Keep project-specific inventories and
reconciliation logic in the consuming project, never in the reusable framework.
