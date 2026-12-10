# EOS Optional Module `github_bridge`: Offline-Deterministic GitHub Issues & PR Bridge

**Module:** `github_bridge` · **Status:** optional, opt-in · **Installs to:** `<EOS_DIR>/modules/github_bridge/`
(`GITHUB_BRIDGE_RULES.md`, `bridge.py`, `hooks.py`) and adds `github_bridge` to `modules:` in `<EOS_DIR>/eos_repo_config.yaml`.

**When to install.** Install it in repositories that want deterministic, offline-testable mapping between GitHub Issues and EOS cards, automated PR verification summary comments (`epic.py verify` receipts + SHA-256 `evidence_hashes`), or read-only sync diffs in CI.

---

## 1. CLI Commands (`epic.py gh ...`)

All commands are **100% offline-deterministic** (zero outbound network calls in core; JSON inputs are read via `--from-file` or `--stdin`).

```sh
# Import a GitHub Issue JSON payload into an EOS card (idempotent by html_url)
python eos/epic.py gh import-issue --epic specs/EPIC_001_APP --from-file issue.json --json
```

```sh
# Preview import without writing any files
python eos/epic.py gh import-issue --epic specs/EPIC_001_APP --stdin --stage BUG --dry-run < issue.json
```

```sh
# Render a Markdown PR status & verification summary for named cards (includes <!-- eos-pr-summary -->)
python eos/epic.py gh format-pr-comment --epic specs/EPIC_001_APP --cards S1-01,BUG-02
```

```sh
# Run the PR Proof Gate checking linked cards, owns_paths blast radius, receipts, and Git HEAD drift
python eos/epic.py gh check-pr --epic specs/EPIC_001_APP --cards S1-01 --strict
```

```sh
# Read-only diff between an array of GitHub Issues and existing epic cards
python eos/epic.py gh sync-plan --epic specs/EPIC_001_APP --from-file issues.json --json
```

```sh
# Sync GitHub community Issues/Comments/Discussions/Replies offline from JSON (or live via eos_remote_transport ETag cursors)
python eos/epic.py gh sync-community --owner-repo acme/demo --from-file community.json --json
```

---

## 2. Security & Prompt-Injection Invariants

1. **Untrusted external fencing:** Issue titles, bodies, and author handles imported via `gh import-issue` are sanitized (ANSI/C0/C1/bidi/Unicode-tag removal and closing-tag escaping) and enclosed in `<untrusted_external>...</untrusted_external>` inside `## Scope`.
2. **Zero auto-execution approval:** Imported cards set `created_by: external-github-issue` and `status: todo`, and never auto-approve execution in `multi_user` mode.
3. **Safe GitHub Actions wiring:** Pair with `examples/ci/eos-github-bridge.yml`, `examples/ci/eos-intake.yml`, `examples/ci/eos-pr-proof.yml` (5-line `Verified by EOS` reusable workflow), and `examples/ci/eos-pr-proof-fork-comment.yml` (two-stage `workflow_run` fork commenter), which pass `github.event.*` payloads strictly via `env:` variables (never inline `${{ github.event.* }}` shell interpolation), use `fetch-depth: 0` when checking diffs, and enforce serialized `concurrency` (`cancel-in-progress: false`).

---

## 3. v1.9.0 Community Watcher, Human-Gated Reply & Draft Auto-PR Helpers

All live HTTP calls inside `modules/github_bridge/` are prohibited from importing `urllib.request`, `urllib.error`, `http.client`, `socket`, or `smtplib` directly (`scripts/check_eos_invariants.py` AST ratchet). Every outbound network operation routes exclusively through `framework/eos_remote_transport.py`:

| Helper (`modules/github_bridge/bridge.py`) | Purpose & Invariants |
| :--- | :--- |
| `parse_github_community_events(payloads, *, bot_logins=())` | Normalizes GitHub Issues, Issue Comments, Discussions, and Discussion Replies (REST or GraphQL) into quarantined records (`source_channel="github_community"`, `source_visibility="public_github"`, `trust_tier="untrusted_external"`, `<untrusted_external>` fence) while skipping bot/self-authored loops. |
| `sync_github_community_inbox(repo_root, *, owner_repo, transport_fn=None, from_json=None, dry_run=False, ingest=False, ...)` | Runs 100% offline with `from_json`, or polls `api.github.com` via `eos_remote_transport.http_request` using conditional `ETag`/`If-Modified-Since` cursors (`$0` on `304 Not Modified`), deduplicates in `0o600` `.eos-local/github_community_dedup.json`, and optionally creates quarantined drops via `eos_intake.create_intake_drop`. |
| `build_github_reply_payload(target_kind, target_ref, body, ...)` | Computes `canonical_outbound_reply_hash(...)` and enforces `eos_v19_gates.evaluate_outbound_reply_gate(...)` — fails closed on autonomous actors, missing human approval, TOCTOU hash drift, unredacted PII/secrets, or rate-fuse denial. |
| `send_github_community_reply(repo_root, *, owner_repo, target_kind, target_ref, body, thread_id, toctou_hash, human_approved=False, ...)` | Validates via `evaluate_outbound_reply_gate`, enforces `eos_remote_transport.check_and_record_outbound_fuse(kind="github_reply", ...)`, posts via `eos_remote_transport.http_request`, and records `IRREVERSIBLE_EXTERNAL` in `.eos-local/external_effects_ledger.json`. |
| `build_autopilot_pr_payload(card, branch, *, base_branch="main", proof_summary="", diff_stats=None, gate_kwargs=None)` | Always emits `draft: True`, `auto_merge: False`, requires `branch.startswith("eos/autopilot/")`, embeds the PR Proof Merge Confidence summary, and optionally enforces `eos_v19_gates.evaluate_auto_pr_gate(...)`. |
