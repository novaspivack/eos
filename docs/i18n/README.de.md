<!-- cns-i18n-source: README.md -->
<!-- cns-i18n-source-sha256: 9263d140bda8c86e5fa53ba9f3bfefc81afca5f96827f28c917c99cd81f8e17d -->
<!-- mcp-name: ai.swarmcns/swarmcns -->
![SwarmCNS (CNS) — Das zentrale Nervensystem für KI-Coding-Agenten](../../docs/images/swarmcns-cover.png)

# SwarmCNS™ (CNS): Fair-Source-, Git-natives zentrales Nervensystem für KI-Agenten

[![CI](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml/badge.svg)](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/swarmcns/swarmcns)](https://github.com/swarmcns/swarmcns/releases/latest)
[![PyPI](https://img.shields.io/pypi/v/swarmcns)](https://pypi.org/project/swarmcns/)
[![License: Fair Source (FSL-1.1-Apache-2.0)](https://img.shields.io/badge/License-FSL--1.1--Apache--2.0-blue.svg)](../../LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](../../requirements.txt)
[![GitHub stars](https://img.shields.io/github/stars/swarmcns/swarmcns?style=flat)](https://github.com/swarmcns/swarmcns/stargazers)
[![Verified by SwarmCNS](https://github.com/swarmcns/swarmcns/actions/workflows/cns-pr-proof.yml/badge.svg)](https://github.com/swarmcns/swarmcns)
[![Follow @swarmcns on X](https://img.shields.io/badge/X-@swarmcns-000000?logo=x&logoColor=white)](https://x.com/swarmcns)
[![Follow @novaspivack on X](https://img.shields.io/badge/X-@novaspivack-000000?logo=x&logoColor=white)](https://x.com/novaspivack)

Sag einfach *"card this in your CNS"* in einem beliebigen Coding-Agenten — **SwarmCNS™ (`CNS`)** (`pip install swarmcns`, CLI: `cns` / `swarmcns`) verbindet die KI-Coding-Agenten, für die du bereits bezahlst, über Chats, IDEs und Rechner hinweg in einfachen Git-Dateien. Deine Modelle und IDEs sind die **Gehirne**; SwarmCNS ist das **zentrale Nervensystem**, das sie verbindet — mit persistentem **Gedächtnis**, Live-**Nerven & Sinnen**, `$0`-**Sicherheitsreflexen** und optionaler **höherer Orchestrierung**, ganz ohne Cloud-Server, Datenbank oder API-Keys.

[Schnellstart](QUICKSTART.de.md) · [Installation & Plugins](../../docs/INSTALLATION.md) · [CLI-Referenz](../../docs/CLI_REFERENCE.md) · [Dashboard-Tour](../../docs/DASHBOARD_TOUR.md) · [Plattform-Karte](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [Vergleichsmatrix](../../docs/COMPARISON_MATRIX.md) · [Handbücher (47 Leitfäden)](../../docs/handbooks/README.md) · [FAQ (112 F&A)](../../docs/FAQ.md) · [Sicherheit](../../SECURITY.md) · [Verifikation](../../docs/VERIFICATION.md)

**Folge uns auf X:** **[@swarmcns](https://x.com/swarmcns)** · **[@novaspivack](https://x.com/novaspivack)** | **Star, Anmeldung & Updates:** **[Star auf GitHub](https://github.com/swarmcns/swarmcns)** · **[updates.swarmcns.ai](https://updates.swarmcns.ai)** ([Ankündigungs-Atom](https://updates.swarmcns.ai/feed.atom) · [Release-Atom](https://github.com/swarmcns/swarmcns/releases.atom) · [Discussions](https://github.com/swarmcns/swarmcns/discussions))

*Sprachen: 🇺🇸 [English](../../README.md) · 🇨🇳 [简体中文](README.zh-CN.md) · 🇯🇵 [日本語](README.ja.md) · 🇰🇷 [한국어](README.ko.md) · 🇪🇸 [Español](README.es.md) · 🇧🇷 [Português](README.pt-BR.md) · 🇩🇪 **Deutsch** · 🇫🇷 [Français](README.fr.md)* *(Dashboard-UI unterstützt **14 Sprachen** inkl. Arabisch & Hebräisch RTL)*

*KI-Coding-Agenten: Lest [`llms.txt`](../../llms.txt) für eine vollständige Plattformübersicht in einem Zug.*

---

## Live-Dashboard & Visuelle Tour

Starte das lokale Dashboard ohne CDN (`cns ui` oder `python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766` für das integrierte **Demo Project** mit 16 Epics):

![SwarmCNS Live-Dashboard-Übersicht](../../docs/images/dashboard-overview.png)

<table>
  <tr>
    <td width="50%">
      <img src="../../docs/images/dashboard-kanban.png" alt="Kanban & Kartenaktionen">
      <br><b>Kanban &amp; Kartenaktionen</b> — Drag-and-drop-Priorisierung, Dateisperren und Live-Aktionen.
    </td>
    <td width="50%">
      <img src="../../docs/images/dashboard-board.png" alt="IDE-übergreifendes Metaswarm-Board & Präsenz">
      <br><b>IDE-übergreifendes Metaswarm-Board &amp; Präsenz</b> — Live-Multi-IDE-Sessions, Reservierungen und Thread-Übergaben.
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="../../docs/images/dashboard-autopilot.png" alt="Opt-in Autopilot v2 & Kill Switch">
      <br><b>Opt-in Autopilot v2 &amp; Kill Switch</b> — Begrenzte autonome Wellen, Budgetbänder und <code>&lt;= 5s</code>-Stopp.
    </td>
    <td width="50%">
      <img src="../../docs/images/dashboard-knowledge.png" alt="Wissensgraph & GraphRAG Recall">
      <br><b>Wissensgraph &amp; GraphRAG Recall</b> — Interaktiver 353-Knoten-Graph zwischen Entscheidungen, Specs und Code.
    </td>
  </tr>
</table>

Alle 20+ Screenshots findest du in der **[Dashboard-Tour (`docs/DASHBOARD_TOUR.md`)](../../docs/DASHBOARD_TOUR.md)**.

---

## Warum es SwarmCNS gibt

Eingebaute IDE-Swarms in Antigravity, Claude Code, Codex und Cursor sind flüchtig und in einem einzelnen Chat gefangen. Wie ein biologisches **zentrales Nervensystem** verbindet SwarmCNS jeden Agenten über vier Schichten: **Gedächtnis** (Git-native Epics, Karten, Entscheidungen und lokaler GraphRAG-Recall über Chat-Resets hinweg), **Nerven & Sinne** (IDE-übergreifendes Metaswarm-Board, atomare Sperren sowie externe Bots für X, E-Mail, CRM und Support), **`$0`-Sicherheitsreflexe** (deterministische Reflexe, Layer-0.5-KI-Verfassung, Stall-/Loop-Schutzschalter, Giftkarten-Quarantäne, `<= 5s`-Kill-Switch und `$0`-Selbstpflege) und **optionale höhere Orchestrierung** (Autopilot v2, Spezialistenteams & Personas, komponierbare Workflows, dialektische Panels / Crucibles, reine YAML-Blueprints und FinOps — bis zum Opt-in ein schlanker Kern ohne Ballast).

Zusammen lösen diese Schichten die sieben realen Probleme der Multi-Agenten-Entwicklung:

- **Context Rot & Session-Amnesie:** Chat-Resets löschen Entscheidungen — SwarmCNS sichert `DECISIONS.md`, GraphRAG `cns recall` und `cns rewind` Negative Memory dauerhaft in Git.
- **Kollidierende Agenten & Branch-/Worktree-Drift:** Parallele Sessions überschreiben Dateien — atomare Claims, harte `owns_paths`-Blockierung im selben Arbeitsbaum (plus `strict_path_locks: true` / `--strict-paths`, um Überschneidungen auch über getrennte Worktrees hart zu blockieren), verknüpfte Worktrees und `ForkedSessionError`-Fencing verhindern Konflikte vor dem Merge.
- **Ungeprüfte „Done“-Behauptungen:** Agenten melden Erfolg ohne erneute Tests — SwarmCNS verlangt `Owned Files SHA-256`-Quittungen, blinde Holdouts und `Writer != Auditor`-Cross-Model-Reviews.
- **Ausreißende Kosten & stille Endlosschleifen:** Unbeaufsichtigte Agenten verbrennen Tokens — Retry-Breaker, Budgetgrenzen, Quarantäne und Stall-Watchdogs stoppen Verschwendung sofort.
- **Cloud-DB- & Einzel-IDE-Lock-in:** Statt SaaS-Fabriken oder Einzel-Tool-Zwang läuft alles zu 100 % in Git-Dateien ohne Server, DB oder Pflicht-API-Keys.
- **Verstreute externe Bots ohne gemeinsames Gedächtnis:** X-, E-Mail-, CRM- und Support-Bots laufen isoliert — SwarmCNS bündelt sie über Quarantäne-Streams.
- **Fehlende menschenkontrollierte Leitplanken:** Erzwingt eine unveränderliche `Layer 0.5`-Verfassung, einen `<= 5s`-Kill-Switch und Fail-closed-Datenschutz (`PRIV-06`).

Den direkten Vergleich mit gehosteten Fabriken und Frameworks liefert die **[Vergleichsmatrix (`docs/COMPARISON_MATRIX.md`)](../../docs/COMPARISON_MATRIX.md)**.

---

## Bahnbrechende Fähigkeiten

- **IDE-übergreifende Metaswarms & Ambient Discovery in reinem Git:** Koordiniere Claude Code, Codex, Antigravity, Cursor (Grok Build), Gemini CLI und OpenClaw gleichzeitig im selben Repo mit **Ambient Cross-Chat Discovery**, Vorab-Edit-Aushandlung und Single-Spokesperson-Arbitration (`cns ambient`) — ohne Cloud-Server, DB oder API-Keys ([Lokales Metaswarm-Handbuch](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
- **Formal verifiziert & im Live-Test-Lab gehärtet:** Wir haben 20–50 parallele Agenten darauf losgelassen — samt absichtlichen Stalls, Lock-Konflikten, Giftkarten und Kill-Switches mitten in der Welle — mit **null verlorenen Claims, null Korruption, `<= 5s`-Halt und `<40ms` p95-Latenz** (`8/8` Autopilot-Test-Lab-Suites, `cns sim-lab`). Darunter liegt echte Mathematik statt Prompt-Hoffnung: **`78` `sorry`-freie Lean-4-Beweismodule (`863` Theoreme)**, **`13` TLA+-Modelle (`26` Configs, `2,99 Mio.+` Zustände)** und `<1s`-AST-Ratchets ([docs/VERIFICATION.md](../../docs/VERIFICATION.md)).
- **Single-Orchestrator-Ketten, dauerhafte Follow-Ons & optionale Orchestrierung:** Solo ohne Zeremonie starten oder Multi-Stream-**Hintergrund-Swarm-Ketten** (`cns chain`) und ein verlustfreies **Follow-On-Ledger** (`cns followon`) über Chat, Dashboard und **Autopilot v2** ausführen — zusammen mit **`13` Spezialisten-Personas**, **`5` Teams**, **komponierbaren Workflows** (`/cns-flow`), **dialektischen Panels** (`/cns-panel`), **YAML-Blueprints** (`24` Loops: `19` Engineering + `5` vertikal / `28` Vorlagen), **Layer-0.5-KI-Verfassung**, Remote-CAS-Leases und `$0`-**Selbstpflege** (`cns housekeep`) ([Autonomer-Lebenszyklus-Handbuch](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)).
- **Lokaler GraphRAG Recall, `<100ms`-Suche & lokales Strategie-Briefing:** Finde frühere Fixes, Entscheidungen und Widersprüche sofort via SQLite FTS5 + Personalized PageRank (`cns recall`), `cns find` und rein lokalen **Strategie-Digests** auf Abruf (`cns digest --strategy`) ([Knowledge-Factory-Handbuch](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md)).
- **Externe Bots, Multi-Stream- & OpenAPI-3.x-Hub über Code hinaus:** Leite X, E-Mail, CRM, Support und Dry-Run-Standard-**OpenAPI-3.x-Specs** (`cns openapi`) über `cns_routing.yaml`, `cns_intake_add` / `cns_intake_resolve` und signierte Webhooks in isolierte Workflows ([Externe-Bots-Handbuch](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md)).
- **14-Sprachen-Offline-Dashboard, FinOps & kompakter MCP/ACP-Server:** Zero-CDN-UI (`2,731` UI-Schlüssel × `14` Sprachen inkl. RTL Arabisch/Hebräisch, Subway Map, Ketten- & Follow-On-Cockpit, Wissensgraph, Ambient-Peer-Konflikte, Upstream Drift Radar), FinOps pro Karte, `cns_extensions`-SPI, `cns acp serve` und **`86` MCP-Tools** (`20`-Tool-Standard `core`) ([Chief-of-Staff-MCP-Handbuch](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)).
- **Zero-Trust-Datenschutz (`PRIV-06`) & Fair-Source-Freiheit:** Vier Privacy-Posturen, OCI-Sandboxing und `FSL-1.1-Apache-2.0` Core + `Apache-2.0` Edge — **100 % kostenlos** für Privatpersonen, Forschung und internen Unternehmenseinsatz ([SECURITY.md](../../SECURITY.md) · [docs/LICENSING.md](../../docs/LICENSING.md)).

---

## Schnellstart (60 Sekunden)

Erfordert **Git** und **Python 3.10+** (`PyYAML`) unter macOS oder Linux.

```sh
# 1. SwarmCNS CLI & MCP-Server von PyPI installieren
pip install swarmcns

# 2. Git-Repository sicher & reversibel initialisieren (Standard: --profile light, oder --profile full)
cns init --repo .

# 3. Karte erstellen, sperren, mit echten Tests verifizieren und abschließen
cns new S1-01 --epic specs/EPIC_001_APP --title "Implement auth"
cns claim S1-01 --agent agent-1 --epic specs/EPIC_001_APP --owns-paths src/auth.py
cns verify S1-01 --epic specs/EPIC_001_APP -- pytest -q
cns release S1-01 --agent agent-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP

# 4. Lokales Live-Dashboard öffnen (nur Loopback 127.0.0.1)
cns ui
```

Oder füge den **[Get-Started-Prompt](../../instructions/GET_STARTED_PROMPT.md)** in einen beliebigen Coding-Agenten ein (für einen isolierten Testlauf siehe **[Dry-Run-Prompt](../../instructions/DRY_RUN_PROMPT.md)**). Details zu Plugins und Upgrades in **[QUICKSTART](QUICKSTART.de.md)** und **[docs/INSTALLATION.md](../../docs/INSTALLATION.md)**.

**Funktioniert mit:** Claude Code · OpenAI Codex · Google Antigravity · Gemini CLI · Grok Build (Cursor) · OpenClaw · Cognition Devin · OpenCode · Cline · Roo Code · Windsurf · Zed · Block Goose · Sourcegraph Amp · VS Code / GitHub Copilot · Claude Desktop · Nous Research Hermes · LangGraph · CrewAI · Google ADK · OpenAI Agents SDK · PydanticAI · und jedem MCP- oder ACP-Client.

---

## Einsatzmöglichkeiten

**Schlanker Kern als Standard** — starte auf Level 0 mit reinen Git-Karten (`new` → `claim` → `verify` → `release`); Teams, Workflows, Panels, Autopilot und Selbstpflege sind 100 % Opt-in:

- **Solo-Entwickler:** Zeremoniefreie Git-Karten, persistentes `DECISIONS.md`, Worktrees und `cns rewind` Negative Memory ([Benutzerhandbuch](../../docs/USER_GUIDE.md) · [Worktree- & `cns rewind`-Handbuch](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md)).
- **Multi-IDE-Metaswarm:** Antigravity `/swarm`, Claude Code, Codex, Cursor, Gemini CLI und OpenClaw kollisionsfrei im selben Repository ([Lokales Metaswarm-Handbuch](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [Sicherheit](../../SECURITY.md)).
- **Teams, Workflows, Dialektische Panels & Blueprints (Opt-in):** `5` Teams (`core_delivery`, `research_lab`, `product_discovery`, `program_governance`, `design_studio`), `13` Personas, rekursive Workflows (`/cns-flow`), Hybrid-Panels (`/cns-panel`) und `24` YAML-Blueprints (`19` Engineering + `5` vertikale Starter-Loops) ([Workflows & Panels Handbuch](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)).
- **Externe Bot-Zentrale (über Code hinaus):** Bots für X, E-Mail, CRM und Support über `inbox_only` MCP (`cns_intake_add` / `cns_intake_resolve`) einbinden ([Externe Bots](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md) · [Inbox & E-Mail-Bridge](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md)).
- **Opt-in Autopilot v2 & `$0`-Selbstpflege:** Aktiviere `cns dispatch` (`/cns-autopilot`, `cns autopilot report`, `cns_autopilot_report`) in den Stufen 0–5 mit **Layer-0.5-Verfassung**, `<= 5s`-Kill-Switch und `$0` `cns housekeep`. Sicher testen im **[Advanced Test Lab](../../examples/advanced-test-lab/README.md)** (`python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json`) ([Autonomer Lebenszyklus](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)).

### Autonomie-Stufe wählen (Levels 0–5)

| Stufe | Modus | Haupteinstieg | Wichtige Leitplanken |
| :--- | :--- | :--- | :--- |
| **0–1** | **Solo-Git-Gedächtnis & geführte Queue** | `cns new` → `claim` → `verify` → `release`, `/cns-next` | Keine Zeremonie, POSIX `flock`, SHA-256-Quittungen |
| **2** | **Koordinierte Swarms, Teams & Panels** | `/swarm`, `/cns-flow`, `/cns-panel`, `cns teams` | Disjunkte `owns_paths`, `13` Personas (`can_edit_code: false`), `awaiting: human` |
| **3–4** | **Autopilot-Canary & Multi-Wave** | `/cns-autopilot dry-run` → `start --once` / `--profile engineer` | Isolierte Worktrees, Budgetgrenzen, `Writer != Auditor`, `<= 5s`-Kill-Switch |
| **5** | **Reflex-gesteuerter Dauer-Autopilot** | `cns reflex eval` + `cns service install` + `/cns-govern` | Layer-`0.5`-Verfassung, `DEC-*`-Sperre, Causal Rollback, `L4`-Menschenmauer |

---

## Plattform-Fähigkeiten auf einen Blick

| Bereich | Was SwarmCNS bietet | Details |
| :--- | :--- | :--- |
| **Formale Verifikation & Live Test Labs** | **78 Lean-4-Module** (`683` öffentl. / `863` gesamt, `0 sorry`), **13 TLA+-Modelle** (`26` Configs, `2,99 Mio.+` Zustände), `<1s`-AST-Ratchets, `$0`-**Autopilot-Test-Lab** (`8/8` Suites, `36/36` Checks, `cns sim-lab`) und **20–50-Agenten-Skalenlab** (`0` Doppel-Claims, `0` Korruption, `0` Verluste, `p95 <= 36ms`). | [docs/VERIFICATION.md](../../docs/VERIFICATION.md) · [Formale Verifikation](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) |
| **Nativer MCP- & ACP-Server** | Abhängigkeitsfreier `stdio`- & Loopback-HTTP-MCP (**`86` Tools in `6` Profilen**: `core` `20` Standard, `readonly` `43`, `owner_readonly` `43`, `inbox_only` `2`, `cos` `84`, `full` `86`), `16` Presets, Agent-Framework-Rezepte (`LangGraph`, `CrewAI`, `Google ADK`, `OpenAI Agents SDK`) und `cns acp serve`. | [Chief of Staff MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [MCP-Profile](../../docs/CLI_REFERENCE.md#least-privilege-mcp-profiles--tool-tiers) |
| **Offizielle IDE-Plugins & Upgrades** | Konfliktfreie **3-Schichten-Installation** für **10 IDE-Ökosysteme** + **6 Marketplaces** (`17` `/cns*`-Befehle, `18` Skills, `0` Kontext-Bloat) und `<5s` `--upgrade`. | [docs/INSTALLATION.md](../../docs/INSTALLATION.md) · [IDE-Plugins](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md) |
| **Lokaler GraphRAG Recall & Suche** | SQLite FTS5 `0o600` + 2-Hop-Graph (`cns recall`) und `cns find` mit `<100ms` inkrementellem Refresh und strikter `PRIV-06`-Trennung. | [Knowledge Factory](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md) · [Recall-Handbuch](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md) |
| **Module, Blueprints & `cns_extensions` SPI** | Schlanker Kern (`PyYAML` + Stdlib), `8` optionale Module, `28` Vorlagen, `24` Blueprints (`19` Engineering + `5` vertikal), `13` Personas, `5` Teams, `4` Workflows und `47` Handbücher. | [Plattform-Karte](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [47 Handbücher](../../docs/handbooks/README.md) |

---

## Neu in `v2.5.2`

- **Stärkere Prüfung privater Verweise, sicherere Datenschutz- und Audit-Gates (`v2.5.2`):** Jedes Beziehungsfeld einer Karte wird jetzt auf Verweise zu privaten Karten und Epics geprüft, exakte private IDs werden erkannt und CI-Logs zeigen statt der privaten ID einen kurzen `private-ref:`-Code. Unlesbare Konfigurationsdateien sowie abgeschnittene oder flache Git-Historie blockieren nun, statt stillschweigend durchzugehen, die Git-Hooks prüfen genau das, was du committest und pushst, `age`-Schlüssel werden sicherer maskiert, unbekannte Sichtbarkeitswerte werden strikt behandelt und `ssh-keygen` wird nur in vertrauenswürdigen Systempfaden gesucht, auch unter NixOS und Linuxbrew ([`CHANGELOG.md#252--2026-12-18`](../../CHANGELOG.md#252--2026-12-18)).

### Aktuelle Releases

- **Native OpenCode-Lifecycle-Hooks, FinOps-Cache-Trefferquote & Auto-Attribution, Opt-in-Auto-Import & Dauerhafter Dashboard-Dienst (`v2.5.1`):** Liefert das abhängigkeitsfreie TypeScript-OpenCode-Plugin (`plugins/opencode-swarmcns/cns.ts` via `scripts/install_plugin.py --target opencode` mit `tool.execute.before`-Card-Guard, Live-`.cns-board/`-Direktiven- & Follow-on-Injektion, `cns doctor` `DOC-10` und `cns verify-repo`-Audit); berechnet anbietergenaue Prompt-Cache-Trefferquoten für Antigravity, Claude Code und Codex (`cns usage leaderboard --json` + 14-Sprachen-Dashboard-KPI & Spalte, `2,731` Schlüssel), automatische IDE-Session-/Claim-Fenster-Zuordnung und `gemini-4-hydrogen-tiered-high` (+ Gemini-4-Varianten); ergänzt einen standardmäßig deaktivierten **Auto-Import IDE Costs**-Schalter in den Einstellungen, den Loopback-Dienst `cns site service install|uninstall|status|restart` (`launchd`/`systemd --user`) mit automatischem Neustart beim `~/.cns`-Upgrade sowie IP-Pinning im Remote-Transport und mobile Header-Politur ([`CHANGELOG.md#251--2026-12-17`](../../CHANGELOG.md#251--2026-12-17)).

- **Opt-in-Upstream-Drift-Radar ohne Rauschen & abgestufte Auto-Wartung (`v2.5.0`):** Überwacht optional (standardmäßig deaktiviert) abhängigkeitsfreie externe CLIs, MCP-Spezifikationen, IDE-Integrationen und SDK-Adapter, filtert Routine-Release-Rauschen heraus, sodass nur Breaking-, Protokoll- oder Sicherheits-Drift deduplizierte Posteingangs-Warnungen öffnet, schützt konsumierende Repositories durch strikte Core-Boundary- und Lean-4-Gates (`78` Module / `683` öffentl. / `863` Theoreme gesamt) über die Modi `report_only`, `approve_pr` und Opt-in-`autopilot_patch`, ergänzt wöchentliche isolierte Live-SDK-Canary-CI (`LangGraph`, `CrewAI`, `Google ADK`, `OpenAI Agents SDK`), fügt das schreibgeschützte MCP-Tool `cns_upstream_status` hinzu (`86` Tools bei festem `core=20`), bietet 14-sprachige Dashboard-Radar-Steuerung und verbessert die Ubuntu-CI-Zuverlässigkeit ([`CHANGELOG.md#250--2026-12-16`](../../CHANGELOG.md#250--2026-12-16) · [Upstream-Drift-Radar-Handbuch](../../docs/handbooks/UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md)).

- **Community-Feinschliff — MCP-Claim-Warnungen, `strict_path_locks` & Export-`source_id`-Stempel (`v2.4.1`):** Gibt Warnungen zu Worktree- und Shared-Additive-Überlappungen direkt in MCP `cns_claim` und CLI `cns claim --json` zurück, hebt `strict_path_locks: true` hervor, ergänzt `PRIV-06`-sichere `source_id`-Stempel auf exportierten Artefakten und beschleunigt macOS-CI ([`CHANGELOG.md#241--2026-12-16`](../../CHANGELOG.md#241--2026-12-16)).

- **Zweistufiges Preflight-Kohärenz-Gate, Light-Adoption, Schwarm-Ergonomie, Agent-Framework-Interop & lokales Devcontainer-QA (`v2.4.0`):** Ergänzt `<200ms` Epic-übergreifende Preflight-Prüfungen (`cns preflight` / MCP `cns_preflight_check`, `85` MCP-Tools bei festem `core=20`), `cns init --profile light|full` + reversibles `cns upgrade-profile` & leise abblendbare `cns hints`, Tages- und Provenienz-Werkzeuge (`cns today`, `cns find --since`, `cns knowledge coverage`, Recall-Provenienzgewichtung, Reclaim-Patch-Triage, `reads_paths` + optionales `cns stale --rerun`, CoW-Worktree-Seeding, `shared_additive_paths` + Merge-Driver-Hooks, Rebase-Wachschutz), Null-Abhängigkeits-Rezepte für **LangGraph, CrewAI, Google ADK und OpenAI Agents SDK** ([examples/integrations/agent-frameworks/](../../examples/integrations/agent-frameworks/README.md)), ephemere lokale Docker/Colima-Devcontainer-QA (`cns qa-gate devcontainer`) sowie `4` neue Lean-4-Matrizen (`77` Module / `674` öffentl. / `854` gesamt, `0 sorry`) ([`CHANGELOG.md#240--2026-12-16`](../../CHANGELOG.md#240--2026-12-16)).
- **Nutzenbestätigtes Hebbian-GraphRAG-Traversal (`v2.3.3`):** Ersetzt reine Abruf-Selbstverstärkung durch echte Koaktivierung und Nutzungsbestätigung — Verstärkungen zur Abfragezeit gelten nur noch für direkt getroffene Anker-zu-Anker-Brücken, unbesuchte Nachbarn warten in einem 15-minütigen `PRIV-06`-partitionierten Fenster bis zum tatsächlichen Öffnen (`cns brief`, MCP `cns_card_read`, Dashboard `/api/doc`) oder Zitieren beim Release (`cns release --status done`), interne Anker-Helfer setzen `reinforce=False`, und das 64-Zustands-Signalgate ist formal in Lean 4 bewiesen ([`CHANGELOG.md#233--2026-12-16`](../../CHANGELOG.md#233--2026-12-16)).
- **Einheitliches Next-Batch-Audit, Entwurfs- vs. geprüfte Arbeitsnotizen & Dashboard-Upgrade-Banner (`v2.3.2`):** Führe `cns next` (oder `cns_next_batch` MCP) für einen `$0`-Repo-weiten Triage-Batch über Quarantäne-Intake, Fast-Filed-Cards, offene Follow-Ons, Abschlüsse, Entwürfe und bereite Aufgaben aus (`tier1`/`tier2`/`tier3`-Autopilot-Policy-Stufen), unterscheide ungeprüfte Agenten-Arbeitsnotizen mit `cns new --draft`, `cns review` und `cns recall --reviewed-only`, und zeige ein offline ausblendbares **What's New**-Banner sowie einen Hardware-Plattformfilter unter **Experiments** in allen 14 Dashboard-Sprachen (`2,634` Schlüssel) ([`CHANGELOG.md#232--2026-12-15`](../../CHANGELOG.md#232--2026-12-15)).

- **Idle/Geplant vs. Aktiv-Klarheit, Mechanischer Follow-On-Harvester & Mobil-Politur (`v2.3.1`):** Markiert Ambient-Peers als `[running:<card>]`, `[editing:<paths>]` oder `[idle]` mit `(R running, E editing)`-Zählern, zeigt den abgeleiteten Epic-`execution_state` (`planned | idle | running | blocked | complete`) in CLI, `cns top` und dem 14-Sprachen-Dashboard, erfasst interaktive `## Follow-on tasks` automatisch per `$0`-`Stop`-Hook + `<50ms`-`PreInvocation`-Sweeper + `cns release --followon` und ergänzt mobilen FAB-Abstand in `#boardChainsFollowonsPanel` ([`CHANGELOG.md#231--2026-12-15`](../../CHANGELOG.md#231--2026-12-15)).
- **Single-Orchestrator-Hintergrundketten, Follow-On-Ledger & Hebbian GraphRAG (`v2.3.0`):** Deklarative Multi-Stream-Ketten aus einem Orchestrator-Chat steuern (`cns chain`), verlustfreie `cns followon`-Einträge über Chat, 14-Sprachen-Dashboard und Autopilot v2 verfolgen, häufig genutzte GraphRAG-Pfade mit datenschutzgetrenntem Hebbschem Lernen + `0.20`-Zerfallsuntergrenze stärken (`cns recall`), Nicht-Engineering-Repos mit `5` vertikalen Blueprints starten, rein lokale `$0`-Strategie-Digests ziehen (`cns digest --strategy`) und mit `70` Lean-4-Modulen / `13` TLA+-Modellen verifizieren ([`CHANGELOG.md#230--2026-12-14`](../../CHANGELOG.md#230--2026-12-14)).
- **Praxis-Härtung, atomare Auto-IDs, `cns_card_status` im `core`-MCP & `cns status --reopen` (`v2.2.4`):** Exklusive `--auto-id`-Sperre, reiner Privacy-Pin-Hash für nicht-private Streams, einheitliche kurze `--epic`-Auflösung, `cns find --stream`-v3-Index, `cns_card_status` im `20`-Tool-`core`-MCP und `cns status <ID> todo --reopen` ([`CHANGELOG.md#224--2026-12-14`](../../CHANGELOG.md#224--2026-12-14)).
- **Ambient Cross-Chat Discovery & Gouvernierte OpenAPI-3.x-Brücke (`v2.2.3`):** Solo geräuschlos, automatische Edit-Überlappungsverhandlung (`cns_edit_guard.py`), Einzel-Sprecher-Eskalation (`cns ambient`), 14-Sprachen-Antwortbox und Standard-Dry-Run-REST-Brücke (`cns openapi`) ([`CHANGELOG.md#223--2026-12-14`](../../CHANGELOG.md#223--2026-12-14)).
- **Zero-Loss-`README.md`-Redesign & `llms.txt` (`v2.2.2`):** Klares Front-Door-Format mit `docs/CLI_REFERENCE.md`, `docs/DASHBOARD_TOUR.md`, zusammengeführter `docs/INSTALLATION.md`, Root-[`llms.txt`](../../llms.txt) und 7-Sprachen-Sync `docs/i18n/README.*.md` ([`CHANGELOG.md#222--2026-12-13`](../../CHANGELOG.md#222--2026-12-13)).
- **Opt-in `$0`-Selbstpflege & Autopilot v2.2 (`v2.2.0`–`v2.2.1`):** Löschfreie Bereinigung hinter `576`-Zustände-Lean-4-Gate (`cns housekeep`), `$0`-Berichte (`cns autopilot report`), 4-Stufen-Eskalation, Remote-CAS-Leases und Autonomie-Stufen 0–5 ([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)).
- **Auf dem Laufenden bleiben (`updates.swarmcns.ai`):** Release-Hinweise und Atom-Feeds unter **[https://updates.swarmcns.ai](https://updates.swarmcns.ai)** oder die volle Historie in **[CHANGELOG.md](../../CHANGELOG.md)**.

---

## Wichtige CLI-Befehle (6 Alltagskommandos)

| Befehl | Zweck |
| :--- | :--- |
| `cns ready --epic specs/EPIC_001_APP` | Bereite Karten ohne offene Abhängigkeiten auflisten |
| `cns claim S1-01 --agent a1 --epic specs/EPIC_001_APP --owns-paths src/a.py` | Karte atomar sperren und Dateipfade deklarieren |
| `cns verify S1-01 --epic specs/EPIC_001_APP -- pytest -q` | Manipulationssichere SHA-256-Prüfquittung erzeugen |
| `cns release S1-01 --agent a1 --status done --note "Tests green" --epic specs/EPIC_001_APP` | Sperre freigeben und Aufgabe abschließen |
| `cns recall "auth token" --limit 8` / `cns digest --strategy` | Lokalen GraphRAG-Speicher durchsuchen oder lokales Strategie-Briefing ausgeben |
| `cns chain status` / `cns followon list` / `cns doctor` | Hintergrund-Swarm-Ketten, Follow-On-Ledger oder `DOC-01`..`DOC-21` prüfen |
| `cns upstream status` / `cns upstream check --dry-run` | Optionale Ökosystem-Beobachtungen ohne Rauschen prüfen |

```sh
# Täglicher Agenten-Loop in 4 Befehlen (oder `cns ui` für das Live-Dashboard)
cns ready --epic specs/EPIC_001_APP
cns claim S1-01 --agent agent-1 --epic specs/EPIC_001_APP --owns-paths src/app.py
cns release S1-01 --agent agent-1 --status done --note "Tests green" --epic specs/EPIC_001_APP
cns checkpoint --epic specs/EPIC_001_APP

# Single-Orchestrator-Ketten, Follow-Ons, lokales Strategie-Briefing & optionales Upstream-Radar
cns chain status
cns followon list
cns digest --strategy
cns upstream status
```

Alle Unterbefehle, Board-Kommandos, Sandboxes und MCP-Flags stehen in der **[CLI-Referenz (`docs/CLI_REFERENCE.md`)](../../docs/CLI_REFERENCE.md)**.

---

## Fair-Source-Lizenz, Entstehung & Community

### Fair-Source-Lizenz (`FSL-1.1-Apache-2.0` Core + `Apache-2.0` Edge)

- **100 % kostenlos für Privat, Forschung & interne Unternehmensnutzung:** Einzelpersonen, Startups und Unternehmen können SwarmCNS (`FSL-1.1-Apache-2.0`, `Copyright (c) 2026 Nova Spivack`) frei in privaten oder kommerziellen Repositories einsetzen; nach 2 Jahren erfolgt die automatische Umwandlung in **`Apache-2.0`** ([LICENSE](../../LICENSE) · [Lizenzleitfaden (`docs/LICENSING.md`)](../../docs/LICENSING.md)).
- **`Apache-2.0`-Edge-Komponenten:** CI-Actions (`actions/cns-proof-check/`), IDE-Plugins (`plugins/`), Skills und CI-Vorlagen (`examples/ci/`) stehen unter **`Apache-2.0`**. *(Historische Releases `<= v1.10.x` unter `novaspivack/eos` bleiben `AGPL-3.0-only`; kommerzielle OEM-/Hosted-Lizenzen über **[support@swarmcns.ai](mailto:support@swarmcns.ai)**.)*
- **Betriebsgrenzen:** SwarmCNS ist eine lokale Git-native Steuerungsebene — Einzeldateischreibvorgänge sind über POSIX `flock` + `fsync` absturzsicher, Multi-Datei-Checkpoints sind koordinierte Single-Writer-Updates, und das lokale Dashboard lauscht ausschließlich auf Loopback (`127.0.0.1` / `localhost` / `::1`) im Nur-Lese-Modus ohne `--writable` ([Architecture](../../docs/ARCHITECTURE.md) · [Security Model](../../SECURITY.md)).

### Entstehungsgeschichte & Multi-Agenten-Mitwirkung

SwarmCNS entstand aus dem Schreiben von rund **15 Millionen Zeilen agentenbasiertem Code** mit Cursor, Claude Code, Codex und Antigravity — und nutzt seither sich selbst zur Koordination von Multi-IDE-Metaswarms am eigenen Code. Entwickelt und gepflegt von **Nova Spivack**, gemeinsam erbaut mit:

1. **Antigravity** — Hauptentwickler und Metaswarm-Orchestrator über SwarmCNS `v0.1` bis `v2.5.2` für CLI, MCP-Server, Dashboard, Module und formale Verifikation.
2. **Claude Code** — IDE-übergreifende Co-Entwicklung, Theory-&-Reasoning-Beiträge und Multi-Session-Tests.
3. **Codex** — IDE-übergreifende Koordinationstests, CLI-Feinschliff und Code-Reviews.
4. **Grok Build (ehemals Cursor)** — Koordinationstests, Workspace-Integration und UI-Iterationen.

### Mitwirken, Sicherheit & Community

- **Beiträge & Sicherheitsmeldungen:** PRs willkommen gemäß **[CONTRIBUTING.md](../../CONTRIBUTING.md)** und **[CLA.md](../../CLA.md)**; Sicherheits- oder Support-Anfragen bitte an **[support@swarmcns.ai](mailto:support@swarmcns.ai)** ([SECURITY.md](../../SECURITY.md)).
- **Star, Registrierung & Austausch:** **[Repo mit Star markieren](https://github.com/swarmcns/swarmcns)** · **[Registrieren unter updates.swarmcns.ai](https://updates.swarmcns.ai)** · **[GitHub Discussions](https://github.com/swarmcns/swarmcns/discussions)**.
