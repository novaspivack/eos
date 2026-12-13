# Breakthrough Discovery & Roadblock-Breaking Handbook

## 1. Executive Summary

Standard coding and research agents excel at walking through familiar doors from training data. When a team hits a genuinely hard wall — a stalled architecture tradeoff, an unproved Lean 4 lemma, an unexplained performance anomaly, or an open theoretical question — retrying the same prompt burns tokens and keeps converging on the same dead end.

SwarmCNS™ ships a **Multi-Strategy Breakthrough Discovery Toolkit** (`breakthrough-discovery` blueprint + `breakthrough-spike` card template + automatic `$0` stuck-card/rewind recommendations in `cns_methodologies.py`) that switches agents out of "explainer" mode into structured, first-principles, generate-then-test discovery. It works in **any** SwarmCNS repository (no optional modules required) and composes directly with `cns rewind` Negative Memory, `cns recall`, and `/swarm` blind parallel workers.

---

## 2. Real-World Use Cases

- **Stalled engineering or architecture tradeoffs:** After 2+ `cns rewind` attempts fail on a concurrency, latency, or migration problem, pivot cleanly into a structured breakthrough spike instead of retrying variations of the same patch.
- **Open scientific & theoretical research:** Strip inherited literature framing down to verified measurements/proofs, build an explicit Assumption Ledger, and test novel hypotheses against pre-registered kill criteria.
- **Lean 4 proof walls & subtle concurrency bugs:** Shrink a failing case into a minimal counterexample and derive the missing structural invariant rather than guessing tactics.
- **Escaping AI groupthink / convergence:** Spawn 2–3 fresh context-isolated workers from a single hint-free brief so independent minds generate orthogonal candidates before merging and cross-pollinating.

---

## 3. Strategy Selection Matrix (8 Complementary Strategies)

Choose at least **two** strategies per cycle based on the shape of the roadblock:

| Strategy | Core Mechanism | Best For |
|---|---|---|
| **1. First-Principles Discovery Cycle** | 4-bin foundations (facts, math/logic, tested theory vs. convention/habit) → Assumption Ledger → Shape of the Hole → separated `GENERATE` / `JUDGE` → 10 lateral moves → cheap pre-registered kill tests | Open research, missing mechanisms, unfamiliar domains, unexplained patterns |
| **2. Blind Parallel Divergent Generation** | Dispatch 2–3 fresh workers with **zero shared history** from one hint-free brief and distinct lateral constraints; merge & cross-breed pairs before judging | Breaking convergence when solo brainstorming keeps returning familiar answers |
| **3. Inversion & Contradiction Breaking (TRIZ)** | List every "impossible because X" constraint, invert the premise, ask *"what would make this trivial?"*, and resolve the physical or architectural contradiction | Engineering dead-ends, scale/latency walls, locking/consistency bottlenecks |
| **4. Morphological Matrix & Cross-Domain Transfer** | Decompose the problem into independent axes, enumerate combinations, and port proven mechanisms from 3–5 distant fields with explicit structural mappings | Novel system architecture, protocol design, product invention |
| **5. Anomaly-First & Minimal Counterexample** | Treat the exception or failing edge case as primary data, shrink to a minimal counterexample, and derive the theorem or invariant from what breaks | Lean 4 proofs, distributed race conditions, subtle data/model anomalies |
| **6. Scientific Differential Debugging** | Freeze minimal deterministic repro, `git bisect`, write `>= 3` competing root-cause hypotheses + cheapest discriminating probes before touching code | Gnarly Heisenbugs, flaky CI, state/cache corruption after `>= 2` failed fixes |
| **7. Genuine Innovation & Novelty Check** | Audit prior art & existing IP first (via `researcher` capability / `cns recall`), reject ideas that are already known (`known`/`restatement`), and generate structural novelty via **unification at a deeper level**, **abstraction at a higher level**, constraint-flipping, and cold novelty review | Inventing genuinely new algorithms, theories, architectures, protocols, or IP-clean designs |
| **8. Multi-Round Dialectical Panel** *(Genius Team, Tiger Team, Management Team [Department Heads], Board of Directors [Strategic Oversight], Simulated User/Consumer/Opinion Panel, Historical/Iconic Thinker Lenses, Advisory Panel)* | Convene a tailored panel (**`>= 3` members, default `5`, or as many as desired**) chaired by a **Moderator** with an explicit **`panel_format`** (`open_dialectic`, `roundtable`, `formal_debate`, `standardized_questionnaire` with a fixed question matrix every panelist completes, `advisory_review`, `management_team`, `board_of_directors`, or custom agenda) for **3–10 consecutively numbered rounds**: **every panelist gets a turn** to present ideas and ask questions, **every question MUST be answered**, and the Moderator drives every panelist through the format, keeps the dialectic healthy and well-reasoned, brings it to a conclusion (consensus or binding ruling + minority dissents), summarizes results, and ensures durable Panel Notes | Theoretical breakthroughs, high-stakes Tiger Team crises, department-head Management Team reviews, Board of Directors governance/strategy reviews, formal debates, roundtables, structured consumer/opinion brand & feature panels, UI/UX/spec/release feedback, and advisory reviews |

---

## 4. Worked Example (Breaking a Stalled Engineering Roadblock)

1. A worker hits 2 `cns rewind` resets trying to eliminate a distributed lock bottleneck.
2. On the next `epic.py brief`, SwarmCNS's `$0` methodology recommender detects `rewind_count >= 2` / `blocked` status and automatically surfaces `card_template:breakthrough-spike` and `blueprint:breakthrough-discovery`.
3. The coordinator applies the blueprint (or creates a single spike card):

```sh
python3 cns/epic.py blueprint apply breakthrough-discovery --epic specs/EPIC_001_APP --var problem="Zero-contention distributed lease renewal"
```

4. **Card 1 (`foundations_and_hole`)** strips out inherited assumptions ("must hold a global mutex during heartbeat") into the Assumption Ledger and feeds prior `cns rewind` failures into the Dead List.
5. **Card 2 (`blind_generate`)** launches 3 blind `/swarm` workers with zero shared context and distinct moves (inversion, cross-domain transfer from Raft/Lamport clocks, limit-case analysis), yielding 15 candidates without premature filtering.
6. **Card 3 (`preregister_tests`)** selects 3 candidates (highest odds, strangest, cheapest to test) and commits falsifiable kill criteria before running benchmarks or TLA+ checks.
7. **Card 4 (`ruthless_judge`)** runs the tests, records which entire classes of approaches were eliminated, and obtains an independent cold review.
8. **Card 5 (`update_or_promote`)** either promotes the winning architecture into delivery cards or feeds the sharpened Hole into a second cycle.

---

## 5. Step-by-Step Usage & CLI Reference

### Launch a Full 5-Card Breakthrough Discovery Loop

```sh
python3 cns/epic.py blueprint apply breakthrough-discovery --epic specs/EPIC_001_APP --var problem="Your hard problem" --var blind_workers=3
```

### Launch a Single-Card Roadblock-Breaking Spike

```sh
python3 cns/epic.py new --epic specs/EPIC_001_APP --auto-id --template breakthrough-spike --var problem="Your stalled bug or theorem" --json
```

### Launch a Multi-Round Dialectical Panel (Genius Team, Tiger Team, Management, Board, or User Panel)

You can launch a Dialectical Panel either directly via `epic.py panel` (or `/cns-panel`), via `blueprint apply dialectical-panel`, or as a single spike card. It supports catalog personas, ad-hoc lenses, and **live human participant seats** (`--human-role observer|member|moderator` and `--turn-mode interactive|autonomous`, or `human_role` / `turn_mode` blueprint vars — pausing cleanly when the human is `member` or `moderator` rather than simulating human answers):

```sh
python3 cns/epic.py panel formats --json
python3 cns/epic.py panel apply --epic specs/EPIC_001_APP --topic "Architecture or research question" --type genius_team --format open_dialectic --human-role observer --turn-mode interactive --rounds 3-10
python3 cns/epic.py blueprint apply dialectical-panel --epic specs/EPIC_001_APP --var topic="Architecture or research question" --var panel_type=genius_team --var panelists="Physicist, Mathematician, Information Theorist, Philosopher" --var min_rounds=3 --var max_rounds=10
```

```sh
python3 cns/epic.py new --epic specs/EPIC_001_APP --auto-id --template dialectical-panel --var topic="Onboarding & Dashboard UX Review" --var panel_type=user_panel --var panelists="First-Time User, Power User, Enterprise Security Buyer, Mobile User" --json
```

*(When modeling panelists after historical or iconic thinkers' published reasoning styles — e.g., Einstein, Heisenberg, Shannon, or Dieter Rams — label them clearly as simulated analytical lenses and evaluate every resulting claim on its own evidence.)*

### Query Recommendations Directly (`$0` Offline)

```sh
python3 cns/epic.py methodology list --json
python3 cns/epic.py methodology recommend "blocked after 2 rewinds on distributed consensus deadlock" --json
```

### Five Non-Negotiable Discipline Rules

1. **Separate `GENERATE` from `JUDGE`:** Never filter for plausibility while generating; tag familiar ideas `known` and non-predictive rephrasings `restatement`.
2. **Keep blind briefs hint-free:** Any suggestive phrasing in a shared brief echoes back from every worker and creates false confidence.
3. **Pre-register kill criteria before testing:** A post-hoc observation is only a lead until it passes a test committed in advance.
4. **Independent cold review:** Have a fresh reviewer who did not generate the candidate verify the evidence before claiming a result.
5. **Failed cycles that sharpen the Hole are wins:** Record the eliminated class in the Assumption Ledger and `cns recall` so future agents never repeat the same dead end.

---

## Related Documentation

- **[Templates, Blueprints & UI Highlight Decks Handbook](TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md)** — All `28` card templates, `19` loop blueprints (`breakthrough-discovery`, `dialectical-panel`), `4` composable starter workflows (`research-to-spec`, `full-sdlc-delivery`, `iterative-refinement-loop`, `design-to-delivery`), `5` named agent teams, and `13` optional specialist personas.
- **[SwarmCNS Best Practices Handbook](CNS_BEST_PRACTICES_HANDBOOK.md)** — Crucibles, dependency waves, Cold-Eye & Align audits, and backlog hygiene.
- **[Worktree & `cns rewind` Handbook](WORKTREE_AND_REWIND_HANDBOOK.md)** — Negative Memory archives that feed `breakthrough-discovery` Dead Lists.
- **[Hybrid Recall, `wake_on:` Triggers & Bake-Off Handbook](RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md)** — Searching past lessons via `cns recall` and comparing candidate approaches via `cns bakeoff`.
