# Plan — EPIC_019_TRK (EOS v1.3.0)

## Stages & Gates

- **Stage `S1` (Core Features — Wave 1, 2 parallel workers):**
  - `S1-01` — Selective Working-Set Tracker & CRM Bridge Module (`modules/trackers/`: Jira, Linear, Trello, Notion, Salesforce, Generic JSON, hard caps, thin cards, `<untrusted_external>`, fail-closed PII guard + tests; promoted from `IDE-10`).
  - `S1-02` — Conversation Forking Safety (`evaluate_forked_session_gate`, `ForkedSessionError` on `claim`/`release`, Forked-Chat & Forked-Worktree rules in `EOS_AGENT_RULES.md`, `AGENTS.example.md`, and Antigravity plugin skill + tests; promoted from `IDE-11`).
  - `S1-03` — Transcript Retry-Loop Stall Detection (`detect_transcript_retry_loop`, `evaluate_retry_loop_stall_gate`, `reclaim.retry_loop_threshold`, `assess_card_liveness()` wiring + tests; added per `D-20261208-01`).
  - **Gate `G1`:** `S1-01`, `S1-02`, and `S1-03` merged, verified via `epic.py verify`, and passing `check_eos_invariants.py`.
- **Stage `S2` (Formal Proofs, Ratchets & Handbooks — Wave 2, 2 parallel workers):**
  - `S2-01` — Register `"trackers"` in `KNOWN_MODULES`, add network-ban AST ratchet, auto-export 3 new zero-`sorry` Lean 4 proof modules (`TrackerImportGateMatrix.lean`, `ForkedSessionGateMatrix.lean`, `RetryLoopStallGateMatrix.lean`, 14 modules total, `lake build` green), and add seeded chaos fuzz suite.
  - `S2-02` — Author 26th handbook `docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md`, copy-ready `examples/integrations/` recipes (`jira-jql-eos-sync.yml`, `trello-linear-salesforce-sync.md`), and Conversation Forking section in `LOCAL_METASWARM_HANDBOOK.md`.
  - **Gate `G2`:** `S2-01` and `S2-02` merged, `lake --dir formal/lean build` + `check_eos_invariants.py` + chaos tests green.
- **Stage `S3` (Canonical Docs -> 7-Language `docs/i18n/` Sync -> Release — Wave 3):**
  - `S3-01` — Sync canonical `EOS v1.3.0` version/docs/README/QUICKSTART/26-handbook index/7-module index/plugin manifest/Assistant Knowledge.
  - `S3-03` — 6-Ecosystem Marketplace Plugin Wrappers & Manifests (Antigravity + `PreInvocation` auto-directive push hook, Nous Hermes, Claude Code, Cursor/Grok, Codex/`skills.sh`, Official MCP Registry `server.json`) + race-free `board ack --up-to` + unread coordinator/epic directive CLI banners + `AGENTS.md` swarm title convention (`D-20261208-03`).
  - `S3-02` — Refresh all 14 `docs/i18n/{README,QUICKSTART}.<lang>.md` files (with high-visibility flag-icon switcher + 14-language UI note) to exact canonical SHA-256 parity, run cold cross-model `@verifier`, full verification suite, Pre-Push Last-Minute Directives Check, push to `origin/main`, confirm 5/5 green CI, tag `v1.3.0`, publish GitHub Release `v1.3.0` (Latest), update Discussion `#5`, and upgrade `~/.eos/trusted/` + installed IDE plugins.
  - **Gate `G3`:** Full suite green, 5/5 CI green, `v1.3.0` live on GitHub Releases & Discussions, `EPIC_019_TRK` marked `status: complete`.
