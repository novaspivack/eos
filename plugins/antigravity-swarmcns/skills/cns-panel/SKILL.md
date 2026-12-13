---
name: cns-panel
description: Run a multi-round Dialectical Panel (Genius Team, Tiger Team, User, Management, Board, or Expert Panel) with a Moderator and 3-10 rounds.
license: Apache-2.0
---

# /cns-panel — Multi-Round Dialectical Panel

Convene a structured multi-round Dialectical Panel directly in chat, during design, or inside active epic development.

## 1. Panel Composition & Archetypes (`>= 3` Members, Default `5`)

Assemble **at least 3** distinct panelists (default **5**, or as many as desired) plus a **Moderator** chair:
- **Genius Team:** Multidisciplinary domain leaders (optionally using historical/iconic thinker reasoning frameworks — always clearly labeled as simulated analytical lenses, never claimed endorsements).
- **Tiger Team:** High-stakes engineering, safety, security, and crisis specialists.
- **Simulated User / Consumer / Opinion Panel:** First-time user, power user, skeptical buyer/admin, and accessibility/mobile user lenses.
- **Management Team:** Department heads (Engineering, Product, Security, Finance/FinOps, Legal/Compliance, Marketing, Operations).
- **Board of Directors:** Strategic and fiduciary oversight board reviewing long-term strategy, governance, and major risks.
- **Expert Panel:** Domain, regulatory, economic, or architectural advisors.
- **3 Seat Sources (Catalog + Ad-Hoc + Live Human):** Each seat can use (1) an opt-in SwarmCNS catalog persona (e.g., `security_auditor`, `solutions_architect`, `scientist`, `domain_expert`, `program_manager`, `breakthrough_strategist`), (2) an ad-hoc/bespoke persona (simulated users, executives, board seats, historical thinker lenses), or (3) a **Live Human Participant (`human` / `human:<handle>`)** as Panelist, Co-Chair, or Moderator—or mix all three in one panel without pre-registering ad-hoc panelists in repository config (AI seats stay read-only during deliberation).

## 2. Select `panel_format`, Human Seat Mode & Moderator Rules

Supported `panel_format` options:
- `open_dialectic` (default) · `roundtable` · `formal_debate` · `standardized_questionnaire` (with `standardized_questions` walked systematically for every panelist) · `advisory_review` · `management_team` · `board_of_directors` · `custom`

**Live Human Participant Seat Protocol:**
- `human_role: observer | member | moderator` (default `observer`) · `turn_mode: interactive | autonomous` (default `interactive`).
- When `human_role` is `observer`, AI seats run all rounds visibly in chat while the user watches or interjects freely.
- When `human_role != observer` (`member` or `moderator`), **pause on the human's turn in each round** in chat (or park via `awaiting: human` in headless/Autopilot runs) so the user can present ideas, ask/answer questions, or issue Moderator rulings before Round `N+1` — never simulate or fabricate answers for `human` / `human:<handle>`.

The **Moderator** chair enforces:
1. **Equal turn-taking:** Every panelist gets a turn to present ideas and ask questions in every round.
2. **100% answered questions:** Every question raised MUST be answered and responded to (zero dropped threads).
3. **Healthy dialectic (`3–10` consecutively numbered rounds):** Run `Round 1` through `Round N` (`3 <= N <= 10`) — never stop after Round 1.
4. **Live transcript visibility:** Display each numbered round, speaker turn, Q&A exchange, and Moderator synthesis visibly in chat so the user can follow the live dialectic.
5. **Binding conclusion & documentation:** Drive the panel to consensus (or a binding Moderator ruling preserving minority dissents), summarize outcomes, and document ruled-out options.

## 3. Persist Durable Panel Output

When inside an SwarmCNS epic (substitute `framework/epic.py` inside the SwarmCNS source repo):
```sh
python3 cns/epic.py blueprint apply dialectical-panel --epic <EPIC_DIR> --var topic="<topic>"
```
Or for a single spike card:
```sh
python3 cns/epic.py new --epic <EPIC_DIR> --auto-id --template dialectical-panel --var topic="<topic>"
```
Record Panel Notes, consensus/ruling, minority dissents, and recommended follow-on cards or `DEC-*` entries, then run `python3 cns/epic.py render --epic <EPIC_DIR>`.
