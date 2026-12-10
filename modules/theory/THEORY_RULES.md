# EOS Optional Module `theory`: Theory and Reasoning Records

**Module:** `theory` · **Status:** optional, opt-in · **Installs to:** `<EOS_DIR>/modules/theory/`
(these rules, `relations.py`, `hooks.py`) and adds `modules: [theory]` to `<EOS_DIR>/eos_repo_config.yaml`.

**When to install.** Install it in repositories where theoretical reasoning
happens, alone or alongside code: research programmes, mathematical or physical
theory, model building, proof work. Do **not** install it in code-only
repositories. An agent in a repo without this module never creates hypotheses,
reasoning links or supersession records; if a user asks for theory work there,
ask them to install the module first (§9).

This module gives every kind of theory item (hypothesis, open question, note,
derivation, proof, refutation, decision, finding, knowledge card) exactly one
home in EOS; adds six reasoning and governance relations (`supersedes`,
`supports`, `derives_from`, `refutes`, `contradicts`, `governs`) that the
validator checks; and provides query tools that walk supersession to the latest
version, support chains to their end points, TTL / stale governance, and bounded
downstream impact.

**Precedence.** These rules add conventions on top of `EOS_AGENT_RULES.md`. The
repo's own `AGENTS.md` / `CLAUDE.md`, its governing docs and the core rulebook
win wherever they differ. A repo may adopt parts; record which in its
instruction file.

**What it does not do.** Workflow status is never a scientific verdict. A card
marked `done` has not proved anything, and a card marked `dropped` has not
refuted anything. Verdicts live only in the claims registry, bound to the exact
source section that carries the argument.

Placeholders below: `PY` is the repo's Python (`<PYTHON_BIN>`), `EOS` is
`<EOS_DIR>` (normally `eos`), `EPIC` is the epic folder that holds `_eos/`, and
`REL` is `PY EOS/modules/theory/relations.py` (run from inside the repo).

---

## 1. Where each kind of theory item goes

| Item | Home | Stage / tags | Command |
| :--- | :--- | :--- | :--- |
| **Round of work** (a test, derivation, search, calculation) | work card in `EPIC/_eos/work/`; `spec:` points at the round's plan or preregistration | `S<n>`; topic tags | `PY EOS/epic.py new S3-R1 --epic EPIC --title "..." --stage S3 --spec rounds/r1/PLAN.md --depends-on <IDs> --decisions <D-IDs> --tags <topic>` |
| **Hypothesis or idea** not yet tested | card, `status: deferred`, with a concrete revisit trigger under `## Remaining` | `IDE` (or `D`); tags `hypothesis` or `idea` plus topic tags | `PY EOS/epic.py new IDE-H1 --epic EPIC --title "Hypothesis: ..." --stage IDE --status deferred --tags hypothesis <topic>` |
| **Open question** inside a piece of work | the card's `## Open questions` section, numbered Q1, Q2, ... | — | edit the card |
| **Open question for a person** (needs a ruling) | the same section, plus the card set to `blocked`, awaiting that person; `STATE.md` lists it | — | `PY EOS/epic.py status <ID> blocked --epic EPIC --awaiting owner --question "..." --note "..."` |
| **Note** (reading, derivation sketch, literature summary) | standing card; long text in the round folder or a `knowledge/` file the card links | `NOT`; tag `note` plus topic tags | `PY EOS/epic.py new NOT-<slug> --epic EPIC --title "..." --stage NOT --tags note <topic> --related <IDs>` |
| **Derivation or proof** | the argument in a Markdown section of an evidence file; a work card owns it; a claim binds the section | `S<n>`; tag `proof` or `derivation` | write the section, then add the claim (§2) |
| **Refutation or counterexample** | the same as a proof: the refuting claim's verdict is `established` (or `conditional`), never `refuted`, plus a `refutes` link to what it refutes (§4); the refuted item, if it has a claim, gets verdict `refuted`; the hypothesis card is closed (§3) | tag `refutation` | write the section, add the claim, `REL relate <card> refutes <target> ...` |
| **New version of a result, model, card or decision** | a new item with a `supersedes` link to the old one (§4); never edit the old one into the new. A new claim keeps its own verdict (`established`, `conditional` or `open`); the old claim's verdict becomes `superseded` | — | `REL relate <new card> supersedes <old card> --epic EPIC --note "..."` |
| **Decision** (owner ruling, accepted assumption, choice of method) | `EPIC/_eos/DECISIONS.md`, append-only, `D-YYYYMMDD-NN`; cards that rely on it list it in `decisions:` | — | append the entry; add its ID with `--decisions` |
| **Finding** (result, dead end, lead, prediction, method, datum) | a claim in `EPIC/_eos/audit/claims.yaml` bound to its source section; optional prose in `knowledge/` | — | §2 |
| **Line of research too large for one epic** | a new epic, listed in `EOS_HOME.md`; cards link across epics with `--related EPIC_ID/<card>` | — | `PY EOS/epic.py init --epic specs/EPIC_00N_XXX --id EPIC_00N_XXX --title "..."` |

Use stable tag names across the repo so ledgers can filter them. The suggested
type tags are `hypothesis`, `idea`, `question`, `note`, `derivation`, `proof`,
`refutation`, `test`; add topic tags beside them.

### Card sections for theory work

A theory work card keeps the core sections (`Scope`, `Acceptance`, `Key facts`,
`History`, `Remaining`) and may add:

- `## Hypotheses retained` — what the result assumes, so a later reader does not
  reuse it outside those assumptions.
- `## Open questions` — Q1, Q2, ...; each answered question keeps its line and
  gains the answer and where it came from.
- `## Result` — one paragraph, with the claim IDs it produced.

---

## 2. Claims: how proofs, refutations and findings are recorded

Each claim in `EPIC/_eos/audit/claims.yaml` (schema version 1) names its verdict,
its owner card(s), the claims it depends on, and the exact Markdown section(s)
that carry the argument, bound by SHA-256:

```yaml
- id: H1-REF
  title: X does not follow from Y
  aliases: []
  verdict: established      # established | conditional | open | refuted | superseded
  resolution: answered      # answered | partial | open
  summary: A counterexample at n=3 refutes the hypothesis that X follows from Y.
  refutes: [H1]             # the hypothesis's claim, whose verdict becomes refuted
  reuse: Do not assume X from Y. The counterexample holds under assumptions A and B only.
  remaining: Whether a weaker form of X follows from Y is open.
  owners: [S2-T1]           # cards that must exist in this epic
  papers: []
  depends_on: []            # claim IDs this claim's review relies on
  refs:
  - path: evidence/round1.md        # relative to EPIC
    heading: Refutation of H1       # exact heading text, without the #s
    sha256: <hash of that section>
```

Verdicts:

- `established` — the bound section carries a complete argument under the stated
  hypotheses.
- `conditional` — holds only under hypotheses that are still open; name them in
  `summary` and `remaining`.
- `open` — stated, not settled.
- `refuted` — the claim itself has been disproved: an item that counts refutes
  it. Every refuter counts except a claim whose own verdict is `refuted`; a
  refuting claim is `established` or `conditional`, and one still marked `open`
  is flagged. Its
  bound section states the disproved claim, and may also record how it died; the
  disproof is named by a `refutes` link to it, on the claim that states the
  disproof or on the card that did the work.
- `superseded` — replaced by a later claim, which carries a `supersedes` link to
  it; name the later claim in `remaining`.

**A verdict describes the claim that carries it. A relation describes what that
claim does to another item.** The claim that holds a link never takes the
verdict of its target:

| Link | The claim that holds the link | The target |
| :--- | :--- | :--- |
| `refutes` | `established`, or `conditional` if the disproof rests on open hypotheses. A refutation is a result | `refuted` |
| `supersedes` | its own verdict: `established`, `conditional` or `open` | `superseded` (a refuted target stays `refuted`) |
| `supports` | its own verdict | its own verdict. If the supporter is refuted later, the tools flag the target `undermined`; review it |
| `derives_from` | at most as strong as its premises: `conditional` while a premise is `open` or `conditional` | its own verdict |
| `contradicts` | its own verdict | its own verdict. Both stand until one is refuted or superseded |

Never mark the refuting claim `refuted`: the relation tools ignore a refuter
whose own verdict is `refuted` (§4), so its refutation would not count. Never
mark the newer claim `superseded`: the tools would then report the latest
version as replaced and flag everything derived from it as resting on a stale
premise. `validate` warns about each of these mislabels (§4).

**Dead ends and failed tests.** Decide by what the claim's title states,
because lookups and briefs print the title beside the verdict.

- The title states the idea that was killed ("X follows from Y"). The claim is
  that idea: its verdict is `refuted`. Name the disproof with a `refutes` link
  to it, on the card that did the work (`REL relate <card> refutes claim:<ID>
  --epic EPIC --note "..."`; a card's refutation always counts) or on a separate
  claim that states the disproof. Do not relabel such a claim `established`:
  "X follows from Y: established" reads as safe to reuse.
- The title states the negative result ("X does not follow from Y"). The claim
  is the disproof: its verdict is `established` (or `conditional`), with a
  `refutes` link to the idea where that idea has an item of its own.

If you change a claim from one kind to the other, reword its title to match.

Compute a section hash from the repo root:

```sh
PY -c "import sys;sys.path.insert(0,'EOS');import audit_state;print(audit_state.section_hash('EPIC',{'path':'evidence/round1.md','heading':'Refutation of H1'}))"
```

Rules:

1. Bind the section that actually contains the argument, never a summary of it.
2. When a bound section changes, its claim reports `NEEDS_REVIEW`. Re-read the
   new text and decide the verdict again before writing the new hash. Never
   update a hash without reviewing the change.
3. Claim `depends_on` edges are review prerequisites. They do not propagate
   proofs or refutations automatically: when a premise is refuted, review each
   dependent claim by hand.
4. A theorem in a proof assistant, a passing test or a green check supports a
   claim only for exactly what it states. Record the gap between that statement
   and the claim in `remaining`.
5. Validate after editing: `PY EOS/audit_state.py validate --epic EPIC`.

---

## 3. Lifecycle of a hypothesis

1. **Record it** as an `IDE` card, `deferred`, tagged `hypothesis`, with its
   revisit trigger.
2. **Take it up.**
   - *Same epic:* open a work card for the test with `--related IDE-<id>`, and
     leave the hypothesis card open as the record of what was proposed.
     (`moved` is refused inside one epic.)
   - *Another epic* (for example a repo-wide ideas backlog):
     `PY EOS/epic.py status IDE-<id> moved --epic BACKLOG_EPIC --moved-to TARGET_EPIC/<card> --note "..."`.
3. **Settle it** by adding a claim owned by the test card. If the test
   confirms the hypothesis, the claim states it with verdict `established` or
   `conditional`. If the test disproves it, the claim states the disproof with
   verdict `established` (or `conditional`) and a `refutes` link to the
   hypothesis card or its claim; a hypothesis claim, if there is one, gets
   verdict `refuted`.
4. **Close the card**: `done` for a settled hypothesis either way, with the claim
   ID in its `## Remaining` or History note; `dropped` only when it was abandoned
   without a verdict. Never delete a hypothesis card, a refuted one included:
   refutations are results.

---

## 4. Reasoning relations

The module adds five relations. They are written as lists of references on
cards (front matter) and on claims (`claims.yaml`); decisions keep their
existing `supersedes` field. They are plain file fields: no graph database is
needed, and the tools rebuild the graph from the files on every call.

| Relation | Meaning: `A rel B` | Rules |
| :--- | :--- | :--- |
| `supersedes` | A is the newer version of B | same kind on both sides; no cycles; **one live head per chain**: an item may be superseded by at most one item (a fork is an error: make one supersede the other, or record that they contradict). A new version does not inherit the old one's links: restate on A each link that still holds |
| `supports` | A is evidence or an argument for B | no circular support |
| `derives_from` | A was derived from B (B is a premise of A). For the derived states this is the same as `B supports A`; only `derives_from` caps A's verdict (§2) | no circular derivation |
| `refutes` | A is a counterexample or disproof of B | A may not also support B |
| `contradicts` | A and B cannot both hold (symmetric; write it once) | A may not also support B |
| `governs` | A (Knowledge / `SOP-*` / `KFL-*` card) governs B (card, `stream:<name>`, or `path:<glob>`) | enforces TTL freshness and 3-pillar Knowledge Factory privacy |

**References.** `[EPIC_ID/][card:|claim:|decision:]ID`. Without a kind prefix a
reference names an item of the same kind as the one holding it (a
`D-YYYYMMDD-NN` ID is always a decision); without an epic prefix it names an item
in the same epic. Examples on a card: `supersedes: [S2-V1]`,
`derives_from: [claim:LEMMA-2]`, `refutes: [EPIC_002_ALT/claim:H7]`. On a claim:
`supersedes: [B-OLD]`, `derives_from: [card:S2-L1]`.

**Writing them.** On a card: `REL relate <CARD> <relation> <TARGET> --epic EPIC
--note "why"` (adds the reference and a History line), or edit the front matter.
On a claim: add the list field to its entry in `claims.yaml`. Record the reason
in the card's History or the claim's `summary`.

**Derived states** (computed by the tools, never stored, never a verdict):

| State | Meaning |
| :--- | :--- |
| `refuted` | its claim verdict is `refuted`, or something refutes it (a refuter whose own verdict is `refuted` does not count) |
| `superseded` | a newer version exists; `latest` names the head |
| `contested` | it is neither refuted nor superseded, and it contradicts an item that is neither (a contradiction is settled once one side is refuted or superseded) |
| `undermined` | a premise somewhere upstream is refuted |
| `stale_premise` | a premise somewhere upstream has a newer version |
| `live` | none of the above |

Precedence is the order above. A refutation dominates supersession: superseding a refuted item records the lineage but the old item
stays refuted. These states are review signals: nothing propagates a proof or
a refutation automatically. When a premise is refuted, review each conclusion
that `chain` lists.

**Validation.** With the module enabled, `epic.py validate` and `checkpoint`
also report (errors): dangling or malformed references, self-links,
cross-kind supersession, supersession cycles, forks (two items superseding one),
circular support/derivation, and an item that both supports and refutes or
contradicts the same target. Warnings:

- a claim superseded by a link whose verdict is still
  `established`/`conditional`/`open`;
- a claim with verdict `superseded` and no superseder, with its own message when
  that claim supersedes something (the newer claim was given the old one's
  verdict);
- an `established`/`conditional` claim refuted by an item that counts;
- a claim with verdict `refuted` that no counted item refutes, with its own
  message when that claim refutes something (the disproof was given its
  target's verdict). A disproof that was itself disproved by an item that counts
  is a correct record and is not flagged: its own refutations are ignored;
- an `open` claim that refutes something (a claim that refutes is settled; until
  it is, the link to record is `contradicts`);
- an item whose every refuter is itself refuted or superseded. A superseded
  refuter is covered when its latest version restates the refutation and counts;
- an `established`/`conditional` claim that `derives_from` a refuted item, or
  whose premises (everything it derives from or is supported by) are all
  refuted. A refuted supporter beside a live premise is not flagged; the
  derived state `undermined` still shows it;
- an `established` claim that `derives_from` an `open` or `conditional` claim;
- a superseded card still open; a supersession chain whose head is refuted; a
  card or decision that is the latest version and fails the same premise test
  (a claim that is the latest version is covered by the line above);
- each mutual refutation that is not settled (it is settled once exactly one of
  the two claims carries the verdict `refuted`);
- every contradiction between two live items;
- two epics of the repository whose `supersedes` and `superseded_by` fields
  disagree. The rule is the same: the epic that supersedes keeps its own
  status, and the epic it replaces has `status: superseded` and names it in
  `superseded_by`. Also flagged: an epic marked `superseded` that supersedes
  another while nothing supersedes it, an epic replaced by two epics, and an
  epic that names itself. An entry may name an epic by its EOS name, its folder
  name or its `id`; an entry that names no epic of the repository is not
  checked.

A warning about labels is settled by correcting a record: change the verdict,
add the missing link, restate a link on the latest version, or remove a link
that no longer holds (with a History note that says why). A warning about a
real conflict (two live items that contradict each other, an `established`
claim that a counted item refutes) is settled by settling the question, then
recording the outcome. The `refuted` state lists the
refuters that count under `by` and the ones marked `refuted` under `ignored`.

### Links make the graphs

| Link | Set with | Graph edge (`rel`) |
| :--- | :--- | :--- |
| `depends_on` | `--depends-on` | `depends_on` (dependency graph and knowledge graph) |
| `related` | `--related` (cross-epic: `EPIC_ID/<card>`) | `related` |
| `decisions` | `--decisions` | `cites_decision` |
| `spec` | `--spec` | `implements_spec` |
| `moved_to` | `status ... moved --moved-to` | `moved_to` |
| claim `owners` | `claims.yaml` | `owned_by` (claim → card) |
| claim `depends_on` | `claims.yaml` | `depends_on` (claim → claim) |
| decision `supersedes` | `DECISIONS.md` | `supersedes` |
| `supersedes`, `supports`, `derives_from`, `refutes`, `contradicts`, `governs` | `REL relate` / front matter / `claims.yaml` | same name |

`depends_on` is workflow order (what must finish first); `derives_from` and
`supports` are logical. Use both where both hold. A card with no links appears
only as an isolated node: give every theory card at least its dependencies and
the decisions it relies on, and every note or hypothesis a `related` link to the
work it bears on.

---

## 5. Querying

- **Dependency graph:** `EPIC/_eos/generated/DAG.md` (Mermaid; written by
  `render` and `checkpoint`). `PY EOS/epic.py ready --epic EPIC` lists `todo`
  cards whose dependencies are all done.
- **Items by type:** `PY EOS/epic.py ledger --epic EPIC --tag hypothesis --include-closed`;
  notes with `--stage NOT`; everything linked to a card with `--related <ID>`;
  questions waiting on a person with `--awaiting-only`.
- **Claims:** `PY EOS/audit_state.py lookup --epic EPIC --query "TEXT" --format text`;
  per card `--card <ID>`; by verdict `--verdict refuted` (or `established`,
  `conditional`, `open`, `superseded`, `NEEDS_REVIEW`). The full table is
  `EPIC/_eos/generated/AUDIT_STATE.md`; the claim dependency graph is
  `EPIC/_eos/generated/AUDIT_DEPENDENCIES.mmd`.
- **Knowledge graph** (cards, claims, decisions, specs, epics and their edges):
  `PY EOS/epic.py site build --out .eos-site` writes `.eos-site/snapshot.json`
  (key `knowledge`: `nodes` and `edges`) and the dashboard
  `.eos-site/index.html`; `PY EOS/epic.py site serve --port 8765` serves it live
  on localhost. Neighbours of one card from the shell:

  ```sh
  PY -c "import json,sys;k=json.load(open('.eos-site/snapshot.json'))['knowledge'];i=sys.argv[1];[print(e['rel'],e['from'],e['to']) for e in k['edges'] if i in (e['from'],e['to'])]" card/EPIC_ID/IDE-H1
  ```

- **Agent brief for one card:** `PY EOS/epic.py brief <ID> --epic EPIC`.
- **Latest version:** `REL latest <REF> --epic EPIC` follows `supersedes` to the
  head and prints the path and the head's state. `fork`, `cycle` or
  `depth_exceeded` means there is no single head: do not pick one.
- **Reasoning chain:** `REL chain <REF> --epic EPIC [--direction upstream|downstream]`
  lists premises (upstream) and conclusions (downstream) with their end points,
  and every refuted, contested or superseded item along the way.
- **Heads and problems:** `REL heads` lists every supersession head (LIVE or
  DEAD); `REL contested` lists refuted, contested, undermined and stale-premise
  items; `REL show <REF> --epic EPIC` prints one item's state and its links.
  Every command takes `--format json`; `--epic` limits `heads`/`contested`/`validate`
  to one epic while all epics are loaded to resolve links.

- **Dashboard:** with the module on, `epic.py site build` adds a **Reasoning** tab:
  counts, relation errors and warnings, a chain explorer (premises, conclusions, latest version),
  supersession chains marked LIVE or DEAD, and a needs-review list (refuted,
  contested, undermined, stale premise). The Knowledge Graph colours relation edges.
  Without the module the tab does not exist.

Before relying on a prior result, look up its claim and read the bound section.
A missing claim means the result is unknown, not cleared.

---

## 6. Validate after every change

```sh
PY EOS/epic.py checkpoint --epic EPIC     # render, strict validation, stamp STATE.md
PY EOS/audit_state.py validate --epic EPIC
PY EOS/epic.py stale --strict             # missing evidence paths, drifted claim bindings
REL validate                              # relation checks for every epic (checkpoint runs them per epic)
```

Strict validation refuses a missing dependency, a stale DAG or ledger, a
same-epic `moved`, a card closed while a dependency is open unless the card
says why, and the relation errors in §4.

---

## 7. Short example

```sh
E=specs/EPIC_001_THY
PY eos/epic.py new IDE-H1 --epic $E --title "Hypothesis: X follows from Y" \
  --stage IDE --status deferred --tags hypothesis topic-a
PY eos/epic.py new NOT-lit1 --epic $E --title "Reading note on Z" \
  --stage NOT --tags note topic-a --related IDE-H1
PY eos/epic.py new S2-T1 --epic $E --title "Test H1" --stage S2 \
  --tags test topic-a --related IDE-H1
PY eos/epic.py status S2-T1 blocked --epic $E --awaiting owner \
  --question "Accept assumption A for the test?" --note "needs a ruling"
# owner answers -> append D-YYYYMMDD-01 to DECISIONS.md, then:
PY eos/epic.py status S2-T1 in_progress --epic $E --clear-awaiting --note "A accepted (D-YYYYMMDD-01)"
# write '## Refutation of H1' in $E/evidence/round1.md, add claim H1-REF (verdict established,
# refutes [card:IDE-H1], owners [S2-T1]) with the section's sha256, then:
PY eos/audit_state.py validate --epic $E
PY eos/epic.py status S2-T1 done --epic $E --note "H1 refuted: H1-REF"
PY eos/epic.py status IDE-H1 done --epic $E --note "settled by S2-T1: refuted (H1-REF)"
PY eos/epic.py checkpoint --epic $E
PY eos/modules/theory/relations.py show IDE-H1 --epic $E    # state: refuted, by claim H1-REF
PY eos/modules/theory/relations.py contested --epic $E      # every refuted, contested or undermined item

# reasoning links: L2 derives from L1, L2 supports T1, a counterexample refutes L1
# (cards S2-L1, S2-L2, S2-CX, S2-V1, S2-V2 created with epic.py new as above)
REL=eos/modules/theory/relations.py
PY $REL relate S2-L2 derives_from S2-L1 --epic $E --note "L2 uses L1 in step 3"
PY $REL relate S2-L2 supports S2-T1 --epic $E --note "T1 follows from L2"
PY $REL relate S2-CX refutes S2-L1 --epic $E --note "n=3 counterexample"
PY $REL chain S2-T1 --epic $E       # upstream end S2-L1, REFUTED by S2-CX; T1 is undermined
# a new model version
PY $REL relate S2-V2 supersedes S2-V1 --epic $E --note "fixes the boundary term"
PY $REL latest S2-V1 --epic $E      # head: S2-V2
PY $REL contested
```

---

## 8. Installing, enabling and syncing

Fresh install with the module:

```sh
python /path/to/eos/scripts/install.py --destination /path/to/repo --with-module theory
```

Add it to an existing installation:

```sh
python /path/to/eos/scripts/install.py --destination /path/to/repo --upgrade --with-module theory
```

Both copy `modules/theory/` into `eos/modules/theory/` and add `theory` to the
`modules:` line of `eos/eos_repo_config.yaml` (only that line is touched). After
that, every plain `--upgrade` refreshes the module's files from EOS. Then add one
line to the repo's agent instructions (`AGENTS.md`, `CLAUDE.md` or
`.cursor/rules/eos.mdc`; the installer prints it and never edits those files):

> Theory and reasoning work (hypotheses, open questions, notes, proofs,
> refutations, supersession and support/refutation chains) follows
> `eos/modules/theory/THEORY_RULES.md` (EOS optional module `theory`).

Keep repo-specific additions (extra knowledge files, local scripts, naming) in a
separate local file: upgrades overwrite the module's files.

**Off means off.** Without `modules: [theory]` in the config the core never
imports the module: relation keys on a card are rejected as unknown front-matter
keys exactly as before, and validation, rendering and the dashboard are
unchanged. Removing `theory` from the `modules:` line switches it off again
(relation keys already written then fail validation as unknown keys, so remove
them first or keep the module on).

---

## 9. When a user asks for theory work in a repo without the module

Do not create hypothesis cards, reasoning links or supersession records. Tell the
user the `theory` module provides them, and install it (§8) only when they agree.

---

## 10. Git-Native Knowledge Factory (`v1.9.0`)

The Knowledge Factory organizes durable organizational and technical guidance into
three explicit pillars (`knowledge_kind`), governed by `governs` edges, explicit
TTL freshness, and `eos_v19_gates.evaluate_knowledge_curation_gate()`:

| Pillar (`knowledge_kind`) | Purpose | Default Visibility | Layer-1 & Gate Rules |
| :--- | :--- | :--- | :--- |
| `skill` | Reusable agent skills / operational recipes | `tracked` (opt-in `public`/`private`) | Bridged via `eos_skills.index_knowledge_skills()`; rejects any target touching `LAYER1_IMMUTABLE_PATH_PATTERNS` or failing `evaluate_knowledge_curation_gate()` |
| `domain_knowledge` | Architecture invariants, SOPs, domain notes | `tracked` (opt-in `public`/`private`) | Requires evidence/citations, TTL (`valid_until` or `ttl_days`), and `supersedes` lineage instead of silent overwrites |
| `data_access` | Sensitive internal data-access guidance | **`private` (strict default)** | Denied by `evaluate_knowledge_curation_gate()` if set to `public` or `tracked`; stays isolated in private storage |

### Knowledge Factory Operators (`relations.py` & `hooks.py`)

- **`governs`:** Links Knowledge / `SOP-*` / `KFL-*` cards to governed cards (`S2-01`), streams (`stream:<name>`), or file/glob paths (`path:<glob>`).
- **`ttl_expired(card, now_utc=None)`:** Returns `True` if explicit `valid_until` (ISO date/datetime) has passed or `updated`/`created` + `ttl_days` has elapsed (failing closed on malformed TTL values).
- **`stale_governance(cards, now_utc=None)`:** Detects active (non-closed) cards or standing streams/paths governed by expired, superseded, or refuted knowledge cards.
- **`impact(cards_or_graph, card_id, max_depth=8)`:** Computes bounded, cycle-safe transitive downstream impacted items across `governs`, `supports`, `derives_from`, and `supersedes` (useful via `REL impact <REF> --epic EPIC --depth 8`).
- **`evaluate_knowledge_card_curation(card, now_utc=None)`:** Enforces `knowledge_kind in {"skill", "domain_knowledge", "data_access"}`, strict `data_access -> visibility: private`, evidence presence, clean Layer-1/trust scan, non-quarantined status, and valid TTL via `eos_v19_gates.evaluate_knowledge_curation_gate()`.
