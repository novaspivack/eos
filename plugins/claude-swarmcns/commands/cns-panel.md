---
description: Run a multi-round Dialectical Panel (Genius Team, Tiger Team, User, Management, Board, or Expert Panel) with a Moderator and 3-10 rounds.
license: Apache-2.0
---

# /cns-panel — Multi-Round Dialectical Panel

Topic, format, or roster (optional): `$ARGUMENTS`

1. **Compose the panel (`>= 3` members, default `5`, or as many as desired) + Moderator chair:**
   - **Archetypes:** **Genius Team** (including clearly labeled simulated historical/iconic thinker reasoning lenses, never claimed endorsements), **Tiger Team**, **Simulated User / Consumer / Opinion Panel**, **Management Team** (department heads), **Board of Directors** (strategic/fiduciary oversight), or **Expert Panel**.
   - **3 Seat Sources (Catalog + Ad-Hoc + Live Human):** Seats may draw from (1) SwarmCNS's opt-in catalog personas (e.g., `security_auditor`, `solutions_architect`, `scientist`, `domain_expert`, `program_manager`, `breakthrough_strategist`), (2) ad-hoc/bespoke seats (simulated users, executives, board seats, historical thinker lenses), or (3) a **Live Human Participant (`human` / `human:<handle>`)** as Panelist, Co-Chair, or Moderator—or mix all three in one panel without pre-registering ad-hoc seats in repository config (AI seats stay read-only during deliberation).
   - **Live Human Seat Protocol:** `human_role: observer | member | moderator` (default `observer`) and `turn_mode: interactive | autonomous` (default `interactive`). When `human_role != observer`, pause on the human's turn in each round in chat (or park via `awaiting: human` in headless/Autopilot runs) so the user can present ideas, ask/answer questions, or issue Moderator rulings before Round `N+1` (never fabricate human replies).
   - **`panel_format` options:** `open_dialectic`, `roundtable`, `formal_debate`, `standardized_questionnaire` (with `standardized_questions` matrix walked systematically for every panelist), `advisory_review`, `management_team`, `board_of_directors`, or `custom`.
2. **Run `3–10` consecutively numbered rounds (`Round 1` .. `Round N`) with live transcript visibility:**
   - Stream each numbered round, panelist contribution, question, and response visibly in chat for the user.
   - The **Moderator** enforces **equal turn-taking**, **100% answered questions** (zero dropped threads), healthy dialectic, and drives the panel to a **binding conclusion, summary, and durable documentation** (consensus or binding ruling preserving minority dissents).
3. **Persist durable output (when inside an SwarmCNS epic):**
   ```sh
   python3 cns/epic.py blueprint apply dialectical-panel --epic <EPIC_DIR> --var topic="<topic>"
   python3 cns/epic.py new --epic <EPIC_DIR> --auto-id --template dialectical-panel --var topic="<topic>"
   python3 cns/epic.py render --epic <EPIC_DIR>
   ```
   *(Substitute `framework/epic.py` inside the SwarmCNS source repo.)*
