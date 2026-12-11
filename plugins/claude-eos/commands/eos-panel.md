---
description: Run a multi-round Dialectical Panel (Genius Team, Tiger Team, User, Management, Board, or Expert Panel) with a Moderator and 3-10 rounds.
license: AGPL-3.0
---

# /eos-panel — Multi-Round Dialectical Panel

Topic, format, or roster (optional): `$ARGUMENTS`

1. **Compose the panel (`>= 3` members, default `5`, or as many as desired) + Moderator chair:**
   - **Archetypes:** **Genius Team** (including clearly labeled simulated historical/iconic thinker reasoning lenses, never claimed endorsements), **Tiger Team**, **Simulated User / Consumer / Opinion Panel**, **Management Team** (department heads), **Board of Directors** (strategic/fiduciary oversight), or **Expert Panel**.
   - **Hybrid Seat Sourcing:** Seats may draw from EOS's opt-in catalog personas (e.g., `security_auditor`, `solutions_architect`, `scientist`, `domain_expert`, `program_manager`, `breakthrough_strategist`), invent ad-hoc/bespoke seats (simulated users, executives, board seats, historical thinker lenses), or mix both in the same panel—without pre-registering ad-hoc seats in repository config (all seats stay read-only during deliberation).
   - **`panel_format` options:** `open_dialectic`, `roundtable`, `formal_debate`, `standardized_questionnaire` (with `standardized_questions` matrix walked systematically for every panelist), `advisory_review`, `management_team`, `board_of_directors`, or `custom`.
2. **Run `3–10` consecutively numbered rounds (`Round 1` .. `Round N`) with live transcript visibility:**
   - Stream each numbered round, panelist contribution, question, and response visibly in chat for the user.
   - The **Moderator** enforces **equal turn-taking**, **100% answered questions** (zero dropped threads), healthy dialectic, and drives the panel to a **binding conclusion, summary, and durable documentation** (consensus or binding ruling preserving minority dissents).
3. **Persist durable output (when inside an EOS epic):**
   ```sh
   python3 eos/epic.py blueprint apply dialectical-panel --epic <EPIC_DIR> --var topic="<topic>"
   python3 eos/epic.py new --epic <EPIC_DIR> --auto-id --template dialectical-panel --var topic="<topic>"
   python3 eos/epic.py render --epic <EPIC_DIR>
   ```
   *(Substitute `framework/epic.py` inside the EOS source repo.)*
