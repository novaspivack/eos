# SwarmCNS v2.0.0 Rebrand and Fair Source License Cutover — Decisions

Append-only. One entry per ruling, newest last: `## D-YYYYMMDD-NN — title`, then the seven fields below. Record a decision here before or with the chat reply that announces it. Never edit or remove an entry; to change one, append a new entry with `Supersedes: D-...` (`epic.py validate` checks this against git). The title names the decision (a date alone is not a title), and `decision` states it.

```markdown
## D-YYYYMMDD-NN — Short title that names the decision

- **date/time (ET):** YYYY-MM-DD HH:MM
- **by:** Project Owner | Orchestrator | <agent id>
- **decision:** What was decided, in full.
- **verbatim:** Project Owner's exact words, or `none recorded`.
- **rationale:** Why.
- **supersedes:** [] or D-YYYYMMDD-NN
- **amends:** [] or D-YYYYMMDD-NN (a partial correction; the earlier entry stays)
- **standing:** true when this is a freeze, an approved architecture, or a spending line that belongs under STANDING RULINGS OF PROJECT OWNER in STATE.md
- **reviewed_by_owner:** yes when Project Owner has explicitly accepted a delegated ruling that amends or supersedes a standing one
- **source:** Where it came from (chat time, spec section, evidence file).
```

Optional fields, written the same way: `amends`, `standing: true` (a freeze, an approved architecture, or a spending line) and `reviewed_by_owner: yes` (Project Owner has accepted a delegated change to a standing ruling). Before appending by hand, read the real last lines of the file and add after the final line; searching for the last `## D-` heading and inserting after its last matched field splits the previous entry and reads as an edit of a committed decision.

Open questions for a person are not entries here: put them on the card they block (`awaiting: owner` and a `question` line), where `STATE.md` shows them.

## D-20261212-01 — Single-Pass SwarmCNS v2.0.0 Rebrand & Fair Source License Cutover

- **date/time (ET):** 2026-12-12 17:12
- **by:** Project Owner
- **decision:** Rebrand the project from EOS (Epic Operating System) to **SwarmCNS** (`github.com/swarmcns/swarmcns`, `swarmcns.ai`, PyPI `swarmcns`, Official MCP Registry `ai.swarmcns/swarmcns`, launchd `ai.swarmcns.*`) in a single zero-breakage `v2.0.0` pass, paired with a license cutover of the public core from `AGPL-3.0-only` to **Fair Source (`FSL-1.1-Apache-2.0`, PEP 639 SPDX `FSL-1.1-ALv2`)** and **`Apache-2.0`** for repo-touching edge directories (`actions/cns-proof-check/`, `plugins/`, `examples/ci/`). Keep deprecated `eos` / `eos-mcp` CLI aliases on a 12-month / `v3.0` sunset (never create an `mg` alias), keep ordinary vocabulary `"epic"` (`EPIC_001`, `epic.py`, `--epic`), preserve immutable historical records (`CHANGELOG.md <= v1.10.4`, completed specs `EPIC_001`–`EPIC_037`, prior `DECISIONS.md`, and `verify_receipts.jsonl`), affirm legacy `<= v1.10.x` tags remain irrevocably `AGPL-3.0-only`, dual-read legacy on-disk layouts (`_eos/`, `.eos-board/`, `.eos-local/`, `eos_repo_config.yaml`, `specs/EOS_HOME.md`, `~/.eos/`, `EOS_*`, `+eos-inbox`), ship idempotent `cns migrate` and `cns service migrate-launchd`, and keep thin forwarding shims at `actions/eos-proof-check/` and `.github/workflows/eos-pr-proof-reusable.yml`.
- **verbatim:** Execute the complete, single-pass `SwarmCNS v2.0.0` Rebrand + Fair Source (`FSL-1.1-Apache-2.0`) License Cutover across the repository; work locally through all Gates 0-5B and pause before any push or external cutover.
- **rationale:** Establishes a distinctive, clear primary brand (`SwarmCNS`) and unified public/enterprise licensing posture (`FSL-1.1-Apache-2.0` Core + `Apache-2.0` Edge) in one clean major-version boundary without breaking existing repositories, forks, or CI workflows.
- **supersedes:** []
- **amends:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** 2026-12-12 17:11 ET owner authorization for `SwarmCNS v2.0.0` (`EPIC_043_CNS`).
