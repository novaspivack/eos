<!-- cns-i18n-source: README.md -->
<!-- cns-i18n-source-sha256: 64bb0bede24960eb88fe07af040528cfbe1d86cbb8c537374b64e32cfbb8c2b0 -->
<!-- mcp-name: ai.swarmcns/swarmcns -->

# SwarmCNS™: Fair-Source-, Git-natives Multi-Agenten-OS

[![CI](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml/badge.svg)](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml)
[![Verified by SwarmCNS](https://github.com/swarmcns/swarmcns/actions/workflows/cns-pr-proof.yml/badge.svg)](https://github.com/swarmcns/swarmcns/actions/workflows/cns-pr-proof.yml)
[![Release](https://img.shields.io/github/v/release/swarmcns/swarmcns)](https://github.com/swarmcns/swarmcns/releases/latest)
[![License: Fair Source (FSL-1.1-Apache-2.0)](https://img.shields.io/badge/License-FSL--1.1--Apache--2.0-blue.svg)](../../LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](../../requirements.txt)
[![Follow @swarmcns on X](https://img.shields.io/badge/X-@swarmcns-000000?logo=x&logoColor=white)](https://x.com/swarmcns)
[![Follow @novaspivack on X](https://img.shields.io/badge/X-@novaspivack-000000?logo=x&logoColor=white)](https://x.com/novaspivack)

> **SwarmCNS ist das agentische Nervensystem.**
> **Eine bahnbrechende plattformübergreifende Koordinationsschicht für KI-Agenten und Swarms.**

SwarmCNS ist die 100 % kostenlose, Git-native Steuerzentrale, die die KI-Coding-Agenten, für die du bereits bezahlst, über Chats, IDEs und Rechner hinweg in einfachen Git-Dateien verbindet — und isolierte Tools in einen gedächtnisbeständigen, kollisionsfreien, formal verifizierten Engineering-Swarm verwandelt, ganz ohne Cloud-Server, Datenbank oder API-Keys.

- **IDE-übergreifende Metaswarms:** Koordiniere separate Chats, Tools und Laptops (Claude Code, OpenAI Codex, Antigravity, Cursor, Gemini CLI, OpenClaw) im selben Repository über atomare Karten-Claims, deklarierte Dateisperren und ein Git-synchronisiertes Board — ohne Cloud-Server und ohne API-Keys.
- **Beweis statt Optimismus:** Aufgaben werden nur mit manipulationssicheren SHA-256-Verifikationsquittungen, optionalen blinden Holdout-Szenarien und mechanischer Cross-Model-Prüfung (`Writer != Auditor`) abgeschlossen, gestützt durch formale Lean-4- und TLA+-Invarianten.
- **Konstitutionelle Autonomie:** Bleibe beim Solo-Coding völlig zeremoniefrei oder aktiviere optional Autopilot v2 unter einer für Agenten unveränderlichen Standard-KI-Verfassung (`Layer 0.5`), deterministischen `$0`-Reflexen und einem globalen `<= 5s`-Kill-Switch.

> **Schlanker Kern als Standard — alle Personas, Teams, komponierbaren Workflows, Panels, Gates und Modell-Routing sind 100 % Opt-in.** Im täglichen Solo- oder Kleinswarm-Coding braucht es null Zusatzaufwand über einfache Git-Karten (`new` → `claim` → `verify` → `release`) hinaus.

[Schnellstart](QUICKSTART.de.md) · [Plattform-Architekturkarte](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [Vergleichsmatrix](../../docs/COMPARISON_MATRIX.md) · [**CLI-Spickzettel**](#cli-spickzettel) · [**FAQ (106 F&A)**](../../docs/FAQ.md) · [**Handbücher (46 Leitfäden)**](../../docs/handbooks/README.md) · [Agenten-Berechtigungen](../../docs/AGENT_PERMISSIONS.md) · [Vokabular](../../docs/VOCABULARY.md) · [Sicherheitsmodell](../../SECURITY.md) · [Verifikation](../../docs/VERIFICATION.md)

![SwarmCNS — The Agentic Nervous System for AI Coding Agents](../../docs/images/swarmcns-cover.png)

### Funktioniert mit

- **IDEs & KI-Editoren:** Claude Code · OpenAI Codex · Gemini CLI (inkl. Google Workspace Gemini) · Grok Build (Cursor) · Antigravity · VS Code / GitHub Copilot · Windsurf · Zed · OpenCode · Cline · Roo Code · Goose · Amp
- **Autonome & Remote-Agenten:** OpenHands · Cognition Devin · OpenClaw · Nous Hermes · Headless-Cloud-Runner (`superplane`, GitHub Actions)
- **Offene Protokolle:** MCP (`71` Tools über `6` Profile mit kompaktem Standard `core` [`20` Tools]; `readonly`/`owner_readonly`/`inbox_only`/`cos`/`full` + Loopback-HTTP) · Agent Client Protocol (ACP) · OTLP FinOps

### Wie sich SwarmCNS mit Software-Fabriken, Agent-Harnesses & Frameworks vergleicht

Gehostete Software-Fabriken führen Agenten auf fremden Servern aus, Agent-Harnesses kapseln eine einzelne Coding-Schleife und SDK-Frameworks verlangen eine eigene Orchestrierungsschicht. **SwarmCNS ist die 100 % kostenlose, Local-First- und Git-native Kontrollinstanz, die *alle* KI-Coding-Agenten, die du bereits nutzt (`Claude Code`, `Codex`, `Antigravity`, `Cursor`, `Gemini CLI`, `OpenClaw` u. a.), in deinem eigenen Repository koordiniert, erinnert und verifiziert** — ohne Server, ohne Datenbank und ohne Datenabfluss.

Den vollständigen Vergleich mit gehosteten/selbstgehosteten Software-Fabriken, Agent-Harnesses und Multi-Agenten-Frameworks (plus gemeinsame Nutzung) findest du in der **[SwarmCNS Vergleichsmatrix (`docs/COMPARISON_MATRIX.md`)](../../docs/COMPARISON_MATRIX.md)**.

### Repository mit Stern markieren & Releases verfolgen

**Folge uns auf X:** **[@swarmcns](https://x.com/swarmcns)** — offizieller X-Account · **[@novaspivack](https://x.com/novaspivack)** — Erfinder von SwarmCNS

Wenn SwarmCNS deinem Multi-Agenten-Workflow hilft, hinterlasse einen **Stern**, aktiviere **Watch → Custom → Releases** (oder abonniere den [Releases-Atom-Feed](https://github.com/swarmcns/swarmcns/releases.atom)) und tausch dich in den **[GitHub Discussions](https://github.com/swarmcns/swarmcns/discussions)** aus.

> [!TIP]
> **🌐 Einstiegssprachen (8):** 🇺🇸 [English](../../README.md) · 🇨🇳 [简体中文](README.zh-CN.md) · 🇯🇵 [日本語](README.ja.md) · 🇰🇷 [한국어](README.ko.md) · 🇪🇸 [Español](README.es.md) · 🇧🇷 [Português](README.pt-BR.md) · 🇩🇪 **Deutsch** · 🇫🇷 [Français](README.fr.md)
>
> *Diese 8 Seiten sind das mehrsprachige Einstiegsportal für den schnellen Start — die interaktive **SwarmCNS-Dashboard-UI** selbst unterstützt **14 Sprachen** (einschließlich Arabisch & Hebräisch RTL) unter **Einstellungen → Sprache**.*
>
> Die [englische Version (`README.md`)](../../README.md) ist die maßgebliche Quelle; Verbesserungen per Pull Request durch Muttersprachler sind herzlich willkommen.

---

## Warum es SwarmCNS gibt

Wer echte Software- oder Forschungsprojekte mit KI-Coding-Agenten (**Antigravity, Claude Code, Codex, Grok Build (ehemals Cursor)** oder Multi-Agent-Swarms) entwickelt, stößt schnell auf dieselben Grenzen:

- **Context Rot & Session-Amnesie:** Lange Chats werden kompaktiert oder zurückgesetzt, und Agenten vergessen Architekturentscheidungen, offene Bugs oder warum gestern eine bestimmte Einschränkung galt.
- **Status-Drift:** Pläne liegen in einer Markdown-Datei, Checkboxen in einer anderen und Chat-Zusammenfassungen in einer dritten — bis niemand mehr weiß, was tatsächlich fertig, blockiert oder sicher als Nächstes bearbeitbar ist.
- **Ungeprüfte „Done“-Behauptungen:** Agenten markieren Aufgaben als erledigt, obwohl sich Code später geändert hat oder Tests nie erneut gelaufen sind.
- **Kollisionen zwischen Agenten und Menschen:** Ein Mensch priorisiert eine Aufgabe um oder bearbeitet sie, während ein Swarm-Worker sie aktiv ändert, oder parallele Agenten überschreiben dieselben Dateien.
- **Isolierte Chats & abgeschottete Swarms:** Selbst innerhalb einer einzigen Coding-App — oder über verschiedene Tools und Rechner von Teammitgliedern hinweg — haben getrennte Chats und Swarms keinen nativen Weg, miteinander zu kommunizieren, Dateibesitz auszuhandeln oder sauber zu pausieren, ohne sich gegenseitig in die Quere zu kommen.

SwarmCNS ist direkt aus der praktischen Arbeit an rund **15 Millionen Zeilen agentengestütztem Code** in Cursor, Claude Code, Codex und Antigravity entstanden ([Entstehungsgeschichte lesen](#wie-swarmcns-entstanden-ist)). Deine Coding-Modelle und IDEs sind die **Gehirne**; SwarmCNS ist das **Git-native Nervensystem**, das sie verbindet — mit gemeinsamem Gedächtnis (`DECISIONS.md`, GraphRAG `cns recall`, `cns rewind` Negative Memory), lokalen `$0`-Reflexen vor dem Aufwecken eines LLMs, Koordination und Signalisierung (`.cns-board/`, atomare Sperren, Pfadreservierungen) sowie Sicherheits-Homöostase (Verfassungsleitplanken, Budget-Pacing, `<= 5s`-Kill-Switch, manipulationssichere Verifikationsquittungen).

### Warum SwarmCNS integrierte IDE-Swarms verstärkt

IDE-integrierte Swarms koordinieren bereits Subagenten innerhalb einer einzelnen Chat-Session. SwarmCNS ersetzt sie nicht — es liefert das **persistente Gedächtnis, die Sicherheitsleitplanken und die plattformübergreifende Brücke**, die jeder produktive Swarm benötigt:

- **Gedächtnis über Neustarts und Kompaktierung hinweg:** Kartenstatus, Entscheidungen (`DEC-*`), fehlgeschlagene Vorversuche (`cns rewind`) und hybrides Wissen (`cns recall`) überleben jeden Session-Reset.
- **Atomare Dateisperren & kollisionsfreie Worktrees:** Parallele Agenten beanspruchen explizite Dateiumfänge und isolierte Worktrees vor jeder Bearbeitung, sodass stille Überschreibungen verhindert werden.
- **Kryptografische Beweise statt bloßem Vertrauen:** Jede abgeschlossene Arbeit erfordert echte Tests, SHA-256-Befehlsquittungen, Cross-Model-Audits (`Writer != Auditor`) und Lean-4-geprüfte Regeln.
- **Metaswarm-Brücke zwischen verschiedenen IDEs:** Verbinde eine Claude-Code-Session, einen Antigravity-Swarm, die Codex-CLI und die Gemini-CLI im selben Repository über ein einziges geteiltes Board und Protokoll.

[↑ Nach oben](#inhaltsverzeichnis)

---

## Schnellstart (60 Sekunden)

```sh
# 1. In jedem bestehenden Git-Repository installieren (kein npm, kein Node, keine Datenbank nötig)
uvx swarmcns init

# 2. Oder direkt aus dem Quellcode installieren
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo

# 3. Lokales Loopback-Dashboard öffnen
python3 cns/epic.py site serve --writable --port 8765
```

> Du suchst die automatisierten 1-Zeilen-Prompts, offizielle IDE-Plugins und sichere Upgrades? Siehe **[Vollständige Einrichtung, Offizielle IDE-Plugins & Sichere Upgrades](#vollständige-einrichtung-offizielle-ide-plugins--sichere-upgrades)** unten oder lies **[QUICKSTART.de.md](QUICKSTART.de.md)**.

[↑ Nach oben](#inhaltsverzeichnis)

---


## Inhaltsverzeichnis

> **Vollständiger Plattform-Architekturbaum (`1.` – `11.3`):** Du suchst eine nummerierte Gesamtübersicht aller SwarmCNS-Subsysteme, Integrationen, Guardrails, optionalen Module, Methodiken und Handbücher? Springe direkt zur **[SwarmCNS Plattform-Architektur- & Fähigkeitskarte (`docs/PLATFORM_ARCHITECTURE_MAP.md`)](../../docs/PLATFORM_ARCHITECTURE_MAP.md)**.

1. [Einsatzmöglichkeiten von SwarmCNS](#einsatzmöglichkeiten-von-swarmcns)
   - [1. Tägliches Coding in einer einzelnen IDE](#1-tägliches-coding-in-einer-einzelnen-ide)
   - [2. Tägliches Coding über mehrere IDEs gleichzeitig](#2-tägliches-coding-über-mehrere-ides-gleichzeitig)
   - [3. Metaswarms (Swarms aus Swarms über Chats, IDEs & Rechner hinweg)](#3-metaswarms-swarms-aus-swarms-über-chats-ides--rechner-hinweg)
   - [4. Optionaler intelligenter konstitutioneller Autopilot](#4-optionaler-intelligenter-konstitutioneller-autopilot)
   - [5. Domänen-Fabriken & spezialisierte Anwendungsfälle](#5-domänen-fabriken--spezialisierte-anwendungsfälle)
2. [Neu in `v2.2.1`](#neu-in-v221)
3. [Vollständige Einrichtung, Offizielle IDE-Plugins & Sichere Upgrades](#vollständige-einrichtung-offizielle-ide-plugins--sichere-upgrades)
4. [Kernvokabular & Betriebsmodell](#kernvokabular--betriebsmodell)
5. [Metaswarms, Multi-IDE & Multi-User-Sicherheit](#metaswarms-multi-ide--multi-user-sicherheit)
6. [Nativer MCP-Server, Master Orchestrator & Alarm-Bridges](#nativer-mcp-server-master-orchestrator--alarm-bridges)
7. [Dashboard-Tour & interaktive Live-Demo](#dashboard-tour--interaktive-live-demo)
8. [Formale Verifikation & Engineering-Leitplanken](#formale-verifikation--engineering-leitplanken)
9. [Agenten-Anweisungen, Betriebsregeln & Dashboard-Chat](#agenten-anweisungen-betriebsregeln--dashboard-chat)
10. [Komponierbare optionale Module & reine YAML-Blueprints](#komponierbare-optionale-module--reine-yaml-blueprints)
11. [CLI-Spickzettel](#cli-spickzettel)
12. [Dokumentation & Beispiele](#dokumentation--beispiele)
13. [Betriebsgrenzen](#betriebsgrenzen)
14. [Wie SwarmCNS entstanden ist](#wie-swarmcns-entstanden-ist)
15. [Mitwirken, Sicherheit & Multi-Agent-Credits](#mitwirken-sicherheit--multi-agent-credits)
16. [Lizenz](#lizenz)

---

## Einsatzmöglichkeiten von SwarmCNS

Starte auf der Stufe, die zu deiner heutigen Arbeit passt — jede Stufe nutzt darunter denselben einfachen Git-Dateizustand, ganz ohne Zusatzaufwand beim Solo-Arbeiten.

### Wähle deinen Autonomie-Grad (Stufen 0–5)

Starte für das tägliche Coding auf **Stufe 0** — jede höhere Stufe ist zu 100 % opt-in und behält darunter volle Git-Sicherheit, Dateisperren und Verifikations-Receipts bei.

| Stufe | Modus | Wer steuert die Ausführung | Ideal für | Primärer Befehl / Einstiegspunkt | Sicherheits-Leitplanken |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **0** | **Solo Git Memory** | Du + 1 Coding-Chat | Tägliche Features, Bugfixes und Bewahren von Entscheidungen über Chat-Resets hinweg | `cns new` -> `claim` -> `verify` -> `release` (`/cns-card`) | Null Zeremonie, POSIX-`flock`, SHA-256-Verifikations-Receipts |
| **1** | **Geführter Nächste-Karte-Loop** | 1 Coding-Agent zieht aus deiner priorisierten Queue | Stetiges Abarbeiten eines kleinen Backlogs mit menschlichem Review je Karte | `/cns-next` | Vorrangprüfungen, `owns_paths`-Kollisionssperre, striktes `verify` |
| **2** | **Koordinierte Swarms, Teams, Panels & Workflows** | Parallele Chats/IDEs (`/swarm`) + optionale `13` Spezialisten-Personas, `5` benannte Teams & hybride dialektische Panels | Dateiübergreifende Features, Cross-IDE-Teamwork, Architekturdebatten und wiederholbare SDLC-/F&E-Pipelines | `/swarm` + `/cns-flow`, `/cns-panel`, `cns teams enable` | Disjunkte `owns_paths`-Sperren, Nur-Lese-Personas (`can_edit_code: false`), `awaiting: human`-Schutz |
| **3** | **Autopilot Canary** *(Erster unbeaufsichtigter Schritt)* | Opt-in lokaler Autopilot, der **jeweils 1 Karte** ausführt | Sicheres Ausprobieren unbeaufsichtigter Ausführung an einer umgrenzten Aufgabe oder im `$0` Test Lab | `/cns-autopilot dry-run <epic>` -> `/cns-autopilot start <epic> --once` | Isolierter Git-Worktree, Canary-Welle-1-Sperre, `basic`-Profil, `<= 5s`-Kill-Switch |
| **4** | **Begrenzter Multi-Wave-Autopilot** | Autopilot v2 (`3A–3D`) für einen mehrstufigen Karten-DAG innerhalb harter Limits | Über-Nacht-Sprints mit begrenztem Self-Heal und Draft-PRs für das Morgen-Review | `/cns-autopilot start <epic> --profile engineer --max-waves 2 --budget-cap-usd 5` | Green/Amber/Orange/Red-Ausgabenlimits, monotones `3A`-Self-Heal, Cross-Model-`@verifier`, reine Draft-Auto-PR |
| **5** | **Reflex-gesteuerter Dauer-Autopilot** | `$0`-lokale Reflex-Regeln wecken Worker nur bei handlungsrelevanten Ereignissen | Kontinuierliche Inbox-Triage, CI-Reparatur oder mehrtägige autonome Factories | `cns reflex eval` + `cns service install` + `/cns-govern` | Layer-`0.5`-Verfassung, 3-Optionen-Policy-Studio, `DEC-*`-Blockierung, Causal Rollback, reine Menschen-Schranke `L4` |

**4-Schichten-Opt-in-Orchestrierungs-Stack:** Sobald Stufe 2+ Struktur erfordert, kombiniere **`13` Spezialisten-Personas** (`cns personas catalog`), **`5` benannte Teams** mit `human:<handle>`-Sitzen (`cns teams list`), **hybride dialektische Panels** (`/cns-panel`) und **begrenzte komponierbare Workflows** (`/cns-flow`, `cns workflow list`) — strikt Zero-Tax-still, solange sie nicht aktiviert werden ([Workflows-, Teams-, Personas- & Panels-Handbuch](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)).

**Stufen 3–5 in 60 Sekunden sicher testen (`$0` Tokens):** Starte das Clean-Room-Advanced-Test-Lab von SwarmCNS in einem temporären Wegwerf-Git-Repo, bevor du dein echtes Projekt berührst:

```sh
# Alle deterministischen Autopilot-, Breaker-, Panel-, Team- & Workflow-Suites ausführen ($0 Tokens)
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
```

### 1. Tägliches Coding in einer einzelnen IDE

Selbst mit einer einzelnen Entwicklerin oder einem Entwickler und einer einzigen IDE (**Antigravity, Claude Code, Codex oder Cursor**) ersetzt SwarmCNS fragiles Chat-Gedächtnis durch spezifikationsgetriebene Karten, atomare Claims, verknüpfte Git-Worktrees und `cns rewind` Negative Memory. Wenn deine Codebasis wächst, sammeln sich Architekturentscheidungen, frühere Fixes (`cns recall`) und Verifikationsquittungen in Git an, statt bei Chat-Kompaktierung zu verdampfen — und wenn du zwei oder drei parallele Chats in derselben IDE öffnest, sperrt SwarmCNS deklarierte `owns_paths`, sodass parallele Sessions niemals gegenseitig Dateien überschreiben ([Benutzerhandbuch](../../docs/USER_GUIDE.md) · [Handbuch für Worktrees & `cns rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md)).

### 2. Tägliches Coding über mehrere IDEs gleichzeitig

Betreibe **Antigravity, Claude Code, Codex und Cursor** Seite an Seite im selben Repository auf einem einzigen Rechner — ohne Einladungen und ohne Server. Jede Session übernimmt ihre eigene Karte mit `owns_paths`-Sperren, koordiniert Verträge über das lokale Cross-Session-Board (`.cns-board/`), bleibt vor Fork-Kollisionen geschützt (`ForkedSessionError`) und zeigt Live-Fortschritt im lokalen Loopback-Dashboard ([Handbuch für lokale Metaswarms](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).

### 3. Metaswarms (Swarms aus Swarms über Chats, IDEs & Rechner hinweg)

Ein **Metaswarm** koordiniert mehrere unabhängige Swarms über getrennte IDE-Chats, CLI-Sessions, Laptops von Teammitgliedern oder Cloud-Worker-Container hinweg als ein stimmiges Team. Integrierte **Swarm-Chaining-Sentinels** lassen mehrwellige Nachtläufe sauber warten, bis vorgelagerte Commits CI bestehen, während der optionale **Program Orchestrator** (`--role program-lead`) und der **Master Orchestrator** Multi-Worktree-Ausführung überwachen. Für externe Beitragende und Multi-Device-Sync erzwingt SwarmCNS Out-of-Repo-Supply-Chain-Prüfung (`~/.cns/bin/cns verify-repo`), gehärtete OCI-Sandboxes und Zero-PII-Portale (**Community Team Swarm**).

Zwei unabhängige Antigravity-`/swarm`-Sessions (`S4-01` und `S4-02`) wurden ohne jede Erwähnung des Message-Boards in ihren Prompts gestartet — beide entdeckten sich über `AGENTS.md`, sperrten ihre Dateibereiche, handelten ihren gemeinsamen Vertrag über 5 verschachtelte Nachrichten aus, bestanden 107/107 kombinierte Tests und landeten saubere sequenzielle Commits:

![Live-Metaswarm-Aushandlung im SwarmCNS-Dashboard](../../docs/images/metaswarm-live-negotiation.jpg)

### 4. Optionaler intelligenter konstitutioneller Autopilot

Einfache Headless-Schleifen verbrennen blind Token und vertrauen auf Exit-Code `0`. Der optionale **Autopilot v2** (`--with-module autopilot`) kombiniert begrenzte `cns dispatch`-Ausführung mit einer für Agenten unveränderlichen **Standard-SwarmCNS-KI-Verfassung (`Layer 0.5`)**, **8 feinjustierbaren Autonomie-Reglern** im **3-Optionen-Policy-Studio** (von streng eingeschränkt bis kreativ zielsuchend), **deterministischen `$0`-Reflexen**, einem **globalen `<= 5s`-Kill-Switch** und **Causal Decision Rollback**, das bei menschlichen Commits stoppt und Diamant-Abhängigkeiten bewahrt ([Handbuch zum autonomen Projektlebenszyklus](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md) · [Handbuch für Autopilot, Reflexe, Skills & ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)).

> [!TIP]
> **Intelligentes 3-Stufen-Modell-Routing (Dauerläufe schnell & bezahlbar halten):** Immer deine Wahl — um unbeaufsichtigte Autopilot-Läufe schnell und kosteneffizient zu halten, ohne auf Architektur- oder Review-Qualität zu verzichten:
> 1. **Deterministische `$0`-Schicht:** Nutze `cns reflex` und `wake_on:`-Trigger für Polling, Posteingangsfilterung und Ereignis-Triage (`$0` LLM-Token).
> 2. **Lokale oder kostenoptimierte gehostete Modelle für Dauerläufe:** Erwäge, lange unbeaufsichtigte Autopilot-Schleifen auf lokal gehostete Modelle (**Ollama**, **LM Studio**, **vLLM**) oder kostenoptimierte gehostete Modelle (**DeepSeek**, **OpenRouter** Flash/mini) statt teurer Frontier-Modelle zu routen.
> 3. **Frontier-Modelle für wirkungsvolle Entscheidungen:** Reserviere Frontier-Modelle für Architektur (`/cns-design`), komplexes dateiübergreifendes Debugging und unabhängige Cross-Model-`@verifier`-Audits (`Writer != Auditor`).

### 5. Domänen-Fabriken & spezialisierte Anwendungsfälle

Da der SwarmCNS-Kern aus einfachen Git-nativen Karten, Streams und mechanischen Prüftoren besteht, betreibt dieselbe Engine über optionale Zero-Dependency-Module und Blueprints spezialisierte Workflows:

- **Software-Fabrik:** Verwandle quarantänisierte `#1 Inbox`-Eingänge (`cns intake`, E-Mail-Bridges, Turnstile-Formulare, Jira/Linear/GitHub-Sync) in geprüfte, getestete PRs mit `Verified by SwarmCNS`-Proof-Packets und Merge Confidence ([Handbuch für Inbox & E-Mail-Bridge](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) · [Handbuch für PR Proof Packets](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md)).
- **Knowledge Factory:** Verwandle verteiltes Team-Know-how in Git-versionierte `KFL`/`DEC`-Wissenskarten (*Skills*, *Domain Knowledge*, *Data Access*), verknüpft mit dem Code und den Entscheidungen, die sie regeln, durchsuchbar per `O(N)`-GraphRAG `cns recall`. **SwarmCNS löscht, bereinigt oder lässt Wissen niemals stillschweigend ablaufen** — Ablaufdaten (`valid_until`, `ttl_days`) sind rein zerstörungsfreie Erinnerungen zur Überprüfung veralteter Dokumentation ([Handbuch für Git-native Knowledge Factory](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md)).
- **Theoretische Forschung:** Verfolge Hypothesen, Herleitungen, Widerlegungen und `stale_premise`-Hinweise über Mathematik-, Physik- und Forschungsprogramme hinweg ([Handbuch für Forschung & Theorie](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md)).
- **Lean-4-Beweis-Swarm:** Koordiniere 5–100+ parallele Agenten beim Beweisen von Lean-4-Theoremen gegen eingefrorene Definitionen und disjunkte Blatt-Beweisdateien mit automatischer `#print axioms`-Prüfung ([Handbuch für Lean-4-Beweis-Swarms](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)).
- **CRM & Business Operations:** Verwalte Partner-/Investoren-Pipelines, Outreach-Kadenzen und Watchlists in per `.gitignore` ausgeschlossenen privaten Streams mit harten PII-Commit-Sperren — klar getrennt von DevOps/SRE ([Handbuch für CRM & Business Operations](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md)).
- **AutoResearch / Eval-Ratchet:** Führe mechanisch-orakelbasierte Optimierungsschleifen im Karpathy-Stil (`greedy` oder Top-$k$-`beam`) mit gesperrten Evaluationsskripten und Append-only-Leaderboards aus ([Handbuch für Experimente & AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).
- **Master Orchestrator / Chief of Staff & Externe Bot-Flotte:** Verbinde OpenClaw, Claude Desktop/Cowork, Antigravity, Cursor, Gemini CLI oder externe Social-/Bookmark-/E-Mail-Bots über Least-Privilege-MCP (`73` Tools, `6` Profile mit kompaktem `core`-Standard von `20` Tools; `inbox_only` `2` Tools mit `cns_intake_add` & erstellergebundenem `cns_intake_resolve`; `--profile cos` `71` / `--profile full` `73`) zur Überwachung von Multi-Repo-Engineering, Community-/Sales-/Support-Streams und persönlichen Wissensrepos ([Chief-of-Staff-MCP-Handbuch](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Externe Bots & automatisierte Streams](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md) · [Handbuch für autonome Bot-Flotten](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)).
- **SRE & Incident Operations:** Führe strikt schreibgeschützte Multi-Plane-Health-Sweeps aus, isoliere Anomalien in `INC-*`/`BUG-*`-Karten und schließe schuldfreie Postmortem-Schleifen ([Handbuch für SRE & Incident Operations](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md)).
- **Demo-Projekt, Advanced Test Lab & Collision Lab:** Erkunde die gebündelte 16-Epic-Demo, starte das `$0` 8-Suite-Advanced-Test-Lab und den 20–50-Agenten-Chaos-Skalenbenchmark oder teste lokale Multi-IDE-Koordination in 30 Sekunden unter Last ([Handbuch für Demo-Projekt & Collision Lab](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md) · [Advanced Test Lab](../../examples/advanced-test-lab/README.md)).

[↑ Nach oben](#inhaltsverzeichnis)

---

## Neu in `v2.2.1`

**`v2.2.1`: Opt-in `$0` Self-Housekeeping (`cns housekeep`), erstklassige überwachte Presence-Felder, SPDX-Lizenz-Fix für `DOC-02`/`DOC-03`, Lock-Order-AST-Ratchet-Parität, lokalisierte Kadenz-Anzeige & Release-Routing zu Discussion `#8`** *([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13) · [Installationsanleitung](../../docs/INSTALLATION.md) · [Verifikation](../../docs/VERIFICATION.md))*:

> **Schlanker Kern als Standard — alle Personas, Teams, komponierbaren Workflows, Panels, Gates, Self-Housekeeping und Modell-Routing sind 100 % Opt-in.**

- **Opt-in `$0` Self-Housekeeping (`cns housekeep --dry-run`):** Bei Aktivierung (`housekeeping.enabled: true`) führt SwarmCNS an sicheren Grenzen (`post_checkpoint`, `post_gc`, `post_wave`) oder periodisch einen Zero-Thrash-Bereinigungslauf ohne Löschungen aus — schließt automatisch ausgelieferte Epics, bereinigt abgelaufene Board-Reservierungen, wärmt veraltete Recall-/Suchindizes auf, legt deduplizierte Intake-Karten an (`Tier 2`) und eskaliert Policy-/Doctor-Probleme an den Owner (`Tier 3`), abgesichert durch ein **`576`-Zustände-Lean-4-Aktions-Gate** (`HousekeepActionGateMatrix.lean`, insgesamt `65` Lean-4-Module / `569` öffentliche Theoreme) sowie zwei MCP-Tools (`cns_housekeep_plan`, `cns_housekeep_run`, erweitert MCP auf `35/35/2/20/71/73`) ([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)).

- **Erstklassige überwachte Presence-Felder & Lock-Order-AST-Ratchets:** Nimmt `autopilot` in `VALID_PRESENCE_ROLES` auf und bewahrt `supervisor_run_id`, `supervised_by_autopilot`, `wave_card_ids` und `max_workers` nativ in `cns_board.record_presence()`, wodurch die Antigravity-`/swarm`-Wave-Bridge auf einen einzigen atomaren Schreibvorgang vereinfacht wird, und registriert `autopilot_quarantine_lock` sowie `autopilot_fuse_lock` im statischen Lock-Order-Ratchet ([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)).
- **SPDX-Lizenz-Fix für `DOC-02`/`DOC-03`, lokalisierte Kadenz-Anzeige & Discussion `#8`:** Verhindert falsche Veraltet-Warnungen in `cns doctor` bei Fair-Source- und SPDX-Lizenz-Tokens (`FSL-1.1-Apache-2.0`, `Apache-2.0`, `GPL-2.0` usw.), lokalisiert die Berichts-Kadenz-Pill im Dashboard über alle 14 Sprachen und lenkt Release-Ankündigungen auf die angeheftete Discussion `#8` ([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)).

### Aktuelle Releases (`v1.9.3`–`v2.2.0`)

- **`v2.2.0` — Zuverlässiger Unbeaufsichtigter Autopilot v2.2, Multi-User-Remote-Leases, Epic-weite Parallelität, Antigravity `/swarm`-Wave-Bridge, `/cns-autopilot` & Zero-Tax-Orchestrierungs-UI ([`CHANGELOG.md#220--2026-12-13`](../../CHANGELOG.md#220--2026-12-13)):** Periodische `$0`-Statusberichte (`cns autopilot report`, `cns_autopilot_report` MCP `34/34/2/20/69/71`, `autopilot_status_digest`-Webhooks), 4-Stufen-Eskalation & 4-teiliges Stop-and-Ask-Handoff, Mid-Turn-Stall-Watchdog, Poison-Card-Quarantäne (`cns autopilot unquarantine`) & Serienfehler-Sicherung, Session-Caps & reales Kosten-Parsing, Multi-User-Remote-Git-CAS-Leases & Wave-Boundary-Sync, Epic-scoped Multi-Autopilot (`--allow-shared-epic`), opt-in `--llm-proxy` (`127.0.0.1` + `CNS_RUN_TOKEN`), **`1,600`-Zustände** `ControlLoopAuthorityGateMatrix.lean` (`64` Lean-4-Module / `561` öffentliche / `725` gesamte Theoreme, `0 sorry`) + `CnsSwarmAutopilotBridge.tla` (`11` TLA+-Modelle / `22/22` Configs), `antigravity-swarm`-Wave-Bridge, `/cns-autopilot` (`18.` Skill / `17.` Slash-Befehl) & Autonomiestufen 0–5, `14`-Sprachen-UI sowie sechs Kern-Zuverlässigkeitsfixes.

- **`v2.1.0`:** Multi-Stream-MCP/E-Mail-Intake-Routing (`cns_routing.py`, `IntakeRoutingGateMatrix.lean` `96` Zustände) & Multi-Address-Cloudflare-Email-Worker-Generator, zerstörungsfreie Shipped-Card-GC (`DOC-21`, `cns gc --shipped`), kompaktes `20`-Tool-Standardprofil `core` & erstellergebundenes `cns_intake_resolve`, Core-Extension-SPI (`cns_extensions.py`), telemetriefreies Registrierungsportal (`https://updates.swarmcns.ai`), Härtung von `install.py --upgrade` & `cns doctor --fix` sowie das `$0` 7+1 Advanced Test Lab & 20–50-Agenten-Chaos-Benchmarks ([`CHANGELOG.md#210--2026-12-13`](../../CHANGELOG.md#210--2026-12-13)).

- **`v2.0.1`:** Einheitliche strikte PR-Receipt-Integrität, diff-basierte Test-Abschwächungs-Heuristik, optionaler lokaler Claim-Scope-Hook, ehrliche FinOps-CLI-Ausgabe für ungemessene/ungepreiste Nutzung, Erkennung alternierender `A/B/A/B`-Retry-Schleifen, monotoner Owner-Inbox-Anker `Acked At`, strukturiertes `StaleClaimEpochError` & 4-Signal-Liveness-Diagnose sowie das Korallen-auf-Marineblau-Neural-Splat-Branding ([`CHANGELOG.md#201--2026-12-13`](../../CHANGELOG.md#201--2026-12-13)).

- **`v2.0.0`:** Umbenennung von EOS zu **SwarmCNS™ (`CNS`)** (`swarmcns.ai`, `github.com/swarmcns/swarmcns`, PyPI `swarmcns`, `ai.swarmcns/swarmcns`), Fair-Source-Lizenzierung (`FSL-1.1-Apache-2.0`) für den Kern + `Apache-2.0` für Edge (`docs/LICENSING.md`), kanonische `cns/`-Defaults + `DOC-20` (`cns doctor --fix-legacy-paths` / `cns migrate`) und unterbrechungsfreie Dual-Read-Kompatibilität für ältere `_eos/`-Repositories ([`CHANGELOG.md#200--2026-12-12`](../../CHANGELOG.md#200--2026-12-12)).

- **`v1.10.4`:** Design-Direction-Sprint-Blueprint und Workflow `design-to-delivery`, schreibgeschützte Persona `product_designer` und Team `design_studio`, leiseres Dashboard-Auto-Refresh, FinOps-Feinschliff und kürzere Safe-Upgrades-Dokumentation ([`CHANGELOG.md#1104--2026-12-12`](../../CHANGELOG.md#1104--2026-12-12)).

- **`v1.10.3`:** Schnelles `< 5s`-Ein-Befehl-`install.py --upgrade` mit repo-bezogener FinOps-Auto-Ingestion, repo-bezogenen Claude-Code- und Codex-Session-Logs, 1-Klick-Dashboard-Button **IDE-Kosten importieren** in allen 14 UI-Sprachen, RFC-konformem `304`-Polling und verpflichtender Live-Browser-QA vor jedem Push ([`CHANGELOG.md#1103--2026-12-11`](../../CHANGELOG.md#1103--2026-12-11)).
- **`v1.10.2`:** `O(N)`-Batch-Ingestion von FinOps-Nutzungsdaten mit Einzel-Lock, begrenzten Parse-Warnungen, Resilienz gegenüber unlesbaren Verzeichnissen, `--since-hours`-Alias und Starter-Preisen für `gpt-6` / `codex-auto` ([`CHANGELOG.md#1102--2026-12-11`](../../CHANGELOG.md#1102--2026-12-11)).
- **`v1.10.1`:** `site serve` unter 3 s, schnelles `check_privacy` & `doctor --ack`, `< 100ms`-SQLite-Kartensuche, `< 1s`-Fast-File & `bug`-Parität, passive Auto-Sentinels, Antigravity-`PreToolUse`-Fix, Multi-IDE-FinOps-Transkript-Ingestion und `Acked At`-Watchdog-Anker ([`CHANGELOG.md#1101--2026-12-11`](../../CHANGELOG.md#1101--2026-12-11)).
- **`v1.10.0`:** Benannte Agenten-Teams (`4`), `12` Spezialisten-Personas, komponierbare Workflows (`/cns-flow`), hybride dialektische Panels (`/cns-panel`), Pro-Aufgabe-Modell-Routing (`cns models`), Remote-Git-CAS-Leases, Approved-Base-PR-Proofs, Contributor-Fork-Modus, Opt-in-Plan-/QA-Gates sowie `69` MCP-Tools auf Basis von `63` Lean-4-Modulen und `10` TLA+-Modellen ([`CHANGELOG.md#1100--2026-12-11`](../../CHANGELOG.md#1100--2026-12-11)).
- **`v1.9.3`:** Haltungsbewusster defensiver Datenschutz (`public`/`private_may_publish`/`private_team`/`local_only`), Offline-5-Ebenen-`cns audit-public`, `< 3s`-Fast-Path-Carding + reines Stdlib-`cns_yaml_fallback.py`, Context-Budget-CI-Ratchet und 14-sprachige Datenschutz-Einstellungs-UI ([`CHANGELOG.md#193--2026-12-10`](../../CHANGELOG.md#193--2026-12-10)).

<details>
<summary><b>Neu in `v1.10.0`, `v1.9.3`, `v1.9.2`, `v1.9.1`, `v1.9.0` und früheren Releases</b></summary>

- **`v1.10.0` — Benannte Agenten-Teams, `12` Spezialisten-Personas, komponierbare Workflows (`/cns-flow`), hybride dialektische Panels (`/cns-panel`), Modell-Routing (`cns models`), Stream-Governance, Remote-CAS-Leases & Opt-in-Plan-/QA-Gates ([`CHANGELOG.md#1100--2026-12-11`](../../CHANGELOG.md#1100--2026-12-11) · [Workflows, Teams, Personas & Panels](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md) · [Quality Gates, Remote-Leases & Fork-Modus](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md)):** `4` Opt-in-Benannte-Agenten-Teams + `12` Opt-in-Spezialisten-Personas (`cns personas`/`teams`), `3` komponierbare Starter-Workflows (`cns workflow`/`loop evaluate`, `/cns-flow`), hybride dialektische Panels mit aktiven menschlichen Plätzen (`cns panel`, `/cns-panel`), `breakthrough-discovery`, Autopilot-Routing für Persona/Modell/Methodik + `--kind consult` + Gherkin-AC + `docs_sync`, `$0`-`backlog hygiene` & Dry-Run-`bulk`, `PreToolUse`-Karten-Guard, `cns models` (`12` Presets + OpenRouter), Opt-in-`skills.trusted_catalogs`, stream-bezogener Skeptic + dreistufiges `--override-skeptic` + 10-s-Papierkorb-Undo, `$0`-`wait-card`, Remote-Git-CAS-Leases (`cns lease`), monotone Approved-Base-PR-Proofs + SLSA-PyPI-Attestierungen, `gh work-issue` + Fork-Modus, Opt-in-`plan-gate`/`qa-gate`, `cns sandbox reviewer`, `$0`-`cns digest`, `cns deps check`, `69` MCP-Tools (`33/33/1/67/69`, `2025-06-18`), `16` Slash-Befehle / `17` Skills, `63` Lean-4-Module (`550` öffentliche Theoreme) und `10` TLA+-Modelle (`20` Configs).

- **`v1.9.3` — Haltungsbewusster Datenschutz, 5-Ebenen-Audit `cns audit-public`, `< 3s`-Fast-Path-Carding & Context-Budget-CI-Ratchet ([`CHANGELOG.md#193--2026-12-10`](../../CHANGELOG.md#193--2026-12-10) · [Sicherheitsmodell](../../SECURITY.md)):** Vier Repository-Haltungen (`public`, `private_may_publish`, `private_team`, `local_only`), Out-of-Band-Human-Pins, rein menschliche TOCTOU-Ausnahmen (`VisibilityExceptionGateMatrix.lean`), einseitige `PRIV-06`-Aufteilungen (`Private -> Public`), Offline-5-Ebenen-`cns audit-public`, `< 3s` `cns new --private --auto-id` mit reinem Stdlib-YAML-Fallback, Always-on-Context-Budget-CI-Ratchets und `58` Lean-4-Module / `480` öffentliche Theoreme.

- **`v1.9.2` — Redaktionelle & Positionierungs-Überarbeitung, Standard-5-Teile-Handbucharchitektur für alle 41 Leitfäden & Leitfaden für intelligentes Modell-Routing ([`CHANGELOG.md#192--2026-12-10`](../../CHANGELOG.md#192--2026-12-10) · [Dokumentations-Styleguide](../../docs/DOCS_STYLE_GUIDE.md)):** Durchbruch-Positionierung als **agentisches Nervensystem** & **„Supercharger, nicht redundant“**, Inhaltsverzeichnis nach oben gerückt, 5 verständliche *Einsatzmöglichkeiten von SwarmCNS*, Live-Beweis mit 2 Swarms, einheitliche 5-Teile-Architektur über alle `41` Handbücher, Klarheit zu zerstörungsfreien Knowledge-Factory-TTLs, Abgrenzung von `CRM & Business Operations`, Empfehlung für intelligentes 3-Stufen-Modell-Routing und 14-Dateien-SHA-256-Sync in `docs/i18n/`.

- **Sicherheits- & Kontroll-Härtung (`v1.9.1`, [`v1.9.1`](../../CHANGELOG.md#191--2026-12-10)):** Destructive-Command-Guard (`cns guard`), `/freeze`, Lean-4-Modul #57 (`DestructiveGuardGateMatrix.lean`), `garrytan/gstack`-Interop, Always-On-Auto-Sentinels, plattformübergreifendes `cns service` (`launchd`/`systemd --user`/Task Scheduler), Cloudflare-Turnstile-Kontaktformular für `#1 Inbox`, DeepSeek/xAI/Groq/Mistral-Presets (`local` + `11` Presets) und `60` MCP-Tools.
- **Autonomer Projektlebenszyklus, Standard-KI-Verfassung (`Layer 0.5`), 2-Stufen-Support (`support@swarmcns.ai`) & Git-native Knowledge Factory (`v1.9.0`, [`v1.9.0`](../../CHANGELOG.md#190--2026-12-09)):** Non-Autopilot-Zero-Tax-Standard, agenten-unveränderliche 5-Artikel-KI-Verfassung (`Layer 0.5`), 3-Optionen-Policy-Studio (`9` Vorlagen, `8` Regler, Shadow Mode), Autopilot v2 (`3A–3D`), kausales Entscheidungs-Rollback, 2-Stufen-Support (`support@swarmcns.ai`) + Loopback-HTTP-MCP (`owner_readonly`), Git-native Knowledge Factory (`KFL`/`DEC`), `O(N)`-GraphRAG `cns recall`, Cross-Repo-Links, `wait-human`, reversibles Archiv/Papierkorb, `DOC-19` und `/cns-govern` ([Handbuch zum autonomen Projektlebenszyklus](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md) · [Handbuch für Community & Support](../../docs/handbooks/COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md) · [Knowledge-Factory-Handbuch](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md)).
- **Inbox-to-Ship KI-Fabrik, Dual-E-Mail-Bridge, `/cns-design`, Merge Confidence & `DOC-18` (`v1.8.0`, [`v1.8.0`](../../CHANGELOG.md#180--2026-12-09)):** Quarantäne-Spur (`cns intake`) + blindes `inbox_only`-MCP + Dual-E-Mail-Bridge, `cns doctor --fix-stale-locks` (`DOC-18` + `CnsStaleLockRace.tla`), `rel init-playbook`/`gate-check`, `/cns-design`, `cns_factory.yaml` und `gemini-cli`-Preset.
- **Autonomous Factory Layer `v1.7.0` (`cns dispatch`, `cns reflex`, `cns kill-switch`, `cns acp serve`, `cns skills`) ([`v1.7.0`](../../CHANGELOG.md#170--2026-12-09) · [Handbuch für Autopilot, Reflexe & ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)):** Optionales Modul `autopilot` mit Budget-Caps und `<= 5s`-Kill-Switch, `$0.00`-Reflexbaum, Stdio-ACP-Interoperabilität, SHA-256-Skills, `DOC-17`, `$0`-Sim-Lab `6/6` und SuperPlane-Rezept.
- **Hybride Memory-Abfrage (`cns recall`), `wake_on:`-Trigger + `DOC-16`, `cns bakeoff`, Live-`#epic`-Räume, OTLP-FinOps & `$0` Sim-Lab ([`v1.6.0`](../../CHANGELOG.md#160--2026-12-09)):** Reine Stdlib-Hybridsuche (BM25 + Symbole + Aktualität + semantische Embeddings) und MCP-Tool `cns_recall_related`; deklarative Zero-Polling-`wake_on:`-Trigger; Rollen-Stack-Benchmarks (`cns bakeoff compare`) + Holdout-Verifikation (`verify --holdout`) + typisierte Personas; Live-`#epic`-Factory-Räume + `cns top --portfolio` + lokaler OTLP-Listener (`usage otlp-listen`) + Devin-ACUs; `$0`-Sim-Lab `cns sim-lab` und `--client`-Presets für Zed, Goose & Amp ([Handbuch für Recall, Trigger & Bake-offs](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md)).
- **Vollständiges Sicherheitsaudit, Cross-Seam-Datenschutz-Härtung & Korrektheit ([`v1.5.2`](../../CHANGELOG.md#152--2026-12-09)):** Schließt über 35 Cross-Seam-Befunde, verifiziert auf `0 P0, 0 P1, 0 P2` über 8 unabhängige Kaltprüfungen — vereinheitlicht `exclude_private`-Parität über MCP-Tools/Ressourcen, Dashboard-HTTP/Chronologie/Archive und Bridges, härtet Multi-User-Peer-Fencing, schreibgeschützte `.cns-local`-DevContainer-Mounts, groß-/kleinschreibungsunabhängige/Wildcard-Schutzpfade, 1-Commit-`Owned Files SHA-256`-Ausnahmen, Multi-Epic-Skeptic-Orchestrierung, nicht-mutierende Board-Reader, `doctor --no-global --strict`, Dashboard-Cache/RTL-Verhalten und FinOps-Cache-Write-Preise ([Sicherheitsmodell](../../SECURITY.md) · [Verifikation](../../docs/VERIFICATION.md)).
- **Universelle `Verified by SwarmCNS`-Badges für direkte Pushes, GitHub-Releases & `README.md` ([`v1.5.1`](../../CHANGELOG.md#151--2026-12-09)):** Das 5-zeilige Proof Gate prüft jetzt neben Pull Requests auch direkte Pushes auf `main` (veröffentlicht vollständige Proof Packets in der Actions-Job-Zusammenfassung und schlägt bei Drift oder nicht verknüpften Commits fail-closed fehl), versieht jedes automatisierte GitHub-Release mit einem `Verified by SwarmCNS`-Badge und gibt bei `cns init` offline ein kopierfertiges Live-`README.md`-Badge aus ([PR Proof Packets & Vertrauens-Handbuch](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md)).
- **Native Git-Worktrees & IDE-Auto-Erkennung ([`v1.5.0`](../../CHANGELOG.md#150--2026-12-09)):** Übernimm Karten in isolierte Geschwister-Worktrees (`epic.py claim --worktree`, `epic.py worktree`), erkenne von **Antigravity, Claude Code, Cursor und Devin** erstellte Worktrees automatisch, halte `_cns/` im primären Checkout vereint (`--git-common-dir`), verifiziere Squash-Merges sicher und führe zerstörungsfreies `worktree gc` aus ([Handbuch für Worktrees & `cns rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md)).
- **Time-Travel-Rollback & Negative Memory (`cns rewind`) ([`v1.5.0`](../../CHANGELOG.md#150--2026-12-09)):** Archiviere Dirty-Patches und fehlgeschlagene Testquittungen, bevor fehlgeschlagene Versuche auf ihren Pre-Claim-Snapshot zurückgesetzt werden — dabei bleiben zuvor vorhandene ungetrackte Dateien erhalten und ein geheimnissicherer Eintrag `## Prior Attempt Summary (Do Not Repeat)` wird angehängt, damit der nächste Agent denselben Fehler nie wiederholt.
- **Live-Terminal-Control-Room (`cns top`) & empirisches FinOps ([`v1.5.0`](../../CHANGELOG.md#150--2026-12-09)):** Überwache aktive Swarms und Worktrees in einem reinen Stdlib-Terminal-Cockpit (`cns top`), importiere optional lokale Claude-Code-/Codex-Logs (`cns usage ingest`), überschreibe Preise oder Abo-/Lokalmodi und vergleiche Modelle nach **Kosten pro verifizierter Karte** und **Nacharbeits-Verschwendung** ([Handbuch für Terminal Control Room & FinOps](../../docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md)).
- **12 native `/cns*`-Slash-Befehle, Opt-in-Signaturprüfung für Commits, Dashboard-Power-Fleet-UX & frühere Handbücher ([`v1.5.0`](../../CHANGELOG.md#150--2026-12-09)):** Ergänzt ein **natives `/cns*`-Slash-Befehlspaket mit 12 Befehlen** (`/cns`, `/cns-status`, `/cns-next`, `/cns-card`, `/cns-bug`, `/cns-ship`, `/cns-rewind`, `/cns-top`, `/cns-plan`, `/cns-crucible`, `/cns-audit`, `/cns-harden`) für Antigravity, Claude Code, Cursor und OpenCode, optionale GPG-/SSH-Commit-Verifikation (`require_signed_commits`), reine Zähl-Diffstats, Dashboard-Ansichten für Worktree-Gesundheit, Rewind-Zeitleiste und FinOps-Leaderboard, Upgrade-/Reload-Banner, automatisierte GitHub Releases + schwebendes `@v1`-Tag und die Power-/Trust-Handbücher ([Power-Workflows-Handbuch](../../docs/handbooks/POWER_WORKFLOWS_HANDBOOK.md) · [Handbuch für PR Proof Packets & Trust](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md) · [Handbuch für Cross-Model-Verifikation & Skeptic](../../docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md)).
- **PR Proof Packets, `cns init`, `cns replay`, Cross-Model-Gate & Welle-1-Clients ([`v1.4.0`](../../CHANGELOG.md#140--2026-12-09)):** Verifiziere PRs lokal oder mit einer 5-zeiligen GitHub Action (`actions/cns-proof-check`), starte in 10 Sekunden (`uvx swarmcns init`), exportiere Build-Filme ohne CDN (`cns replay`), aktiviere optional `Writer != Auditor`-Verifikation und verbinde OpenCode, Cline, Roo Code, OpenHands sowie Sentry-/Datadog-/CI-Log-Aufnahme ([Handbuch für PR Proof Packets & Trust](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md) · [Handbuch für Cross-Model-Verifikation & Skeptic](../../docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md)).
- **Datenschutz-Leitplanken, Dirty-Worktree-Diffs, Cognition Devin & Karten-Hochstufung ([`v1.3.2`](../../CHANGELOG.md#132--2026-12-08)):** Erzwinge per `.gitignore` ausgeschlossene private Streams und Pre-Commit-Hooks (`epic.py check-privacy`), prüfe um Secrets bereinigte Diffs zurückgeholter Worktrees lokal (`epic.py diff`), verbinde Cognition Devin (`--client devin`) und stufe zurückgestellte Ideen atomar hoch (`epic.py promote`).
- **Offizielles PyPI-Paket & Multi-Marketplace-Bereitschaft ([`v1.3.1`](../../CHANGELOG.md#131--2026-12-08)):** Installiere die eigenständigen CLIs `cns` und `cns-mcp` überall mit `pip install swarmcns`, dazu geprüfte Manifeste für die **Offizielle MCP Registry** (`registryType: "pypi"`), **Portable Agent Plugins v1.0.0** (`plugins/agent-plugin/` für **Nous Research Hermes Agent**) und strikte **Antigravity Marketplace**-Konformität ([Handbuch für IDE-Plugins & GitHub-Bridge](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)).
- **Tracker-/CRM-Bridge, Fork-Sicherheit & Retry-Loop-Stall-Erkennung ([`v1.3.0`](../../CHANGELOG.md#130--2026-12-08)):** Synchronisiere gefilterte aktive Ausschnitte aus Jira, Linear, Trello, Notion, Salesforce/HubSpot und benutzerdefinierten JSON-Trackern (`epic.py sync`), zäune geforkte `/fork`-Sessions ein (`ForkedSessionError`), fange hängende Tool-Retry-Schleifen ab (`reclaim.retry_loop_threshold`) und pushe Live-Direktiven des Antigravity-Boards automatisch ([Tracker- & CRM-Bridge-Handbuch](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md) · [Handbuch für lokale Metaswarms](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
- **8-Sprachen-Einstiegsdokumentation, 14-Sprachen-RTL-Dashboard & Ökosystem-Bridges ([`v1.0.0`](../../CHANGELOG.md#100--2026-12-06)–[`v1.2.1`](../../CHANGELOG.md#121--2026-12-08)):** Lies `README.md` und `QUICKSTART.md` in **8 Sprachen**, schalte das Dashboard zwischen **14 Sprachen** um (mit Arabisch/Hebräisch-RTL und Multi-Monitor-Pop-out-Tabs), konfiguriere signierte Webhooks (`epic.py notify`) sowie `--with-module github_bridge` und verlasse dich auf SHA-256-Nachweisfixierung + `epic.py verify`-Quittungen.

Vollständige technische Details, CLI-Flags und Release-Historie: **[CHANGELOG.md](../../CHANGELOG.md)** · **[Aktuelles Release](https://github.com/swarmcns/swarmcns/releases/latest)**

</details>

[↑ Nach oben](#inhaltsverzeichnis)

---

## Vollständige Einrichtung, Offizielle IDE-Plugins & Sichere Upgrades

> Du möchtest die vollständige Schritt-für-Schritt-Anleitung? Siehe **[QUICKSTART.de.md](QUICKSTART.de.md)** oder den **[Installationsleitfaden](../../docs/INSTALLATION.md)**.

### Voraussetzungen

- **Git (erforderlich):** SwarmCNS wurde speziell für Git-Repositories entwickelt — Git liefert den unveränderlichen Prüfpfad für Entscheidungen, Rollback-Sicherheit, `.gitignore`-Isolation für lokale/private Zustände sowie geräteübergreifende Koordination.
- **Python 3.10+** und `PyYAML` unter macOS oder Linux.

### Option A: Automatisierte Einrichtung mit deinem Coding-Agenten (Empfohlen — 1 Prompt)

Wähle dein Komfortniveau — vom **risikofreien Probelauf** auf einer isolierten Kopie deines Repos bis hin zur vollständigen Einrichtung in einem **neuen** oder **bestehenden** Repository. Öffne **einen beliebigen** Coding-Agenten (**Antigravity, Claude Code, Codex, Grok Build (ehemals Cursor), Windsurf oder Gemini CLI**) in deinem Git-Repository und füge eine Zeile ein:

- **Du möchtest SwarmCNS zuerst an deinem eigenen Repo ausprobieren? (100 % reversibler Probelauf)** — Klont dein Repo in einen isolierten Geschwisterordner (`../<repo>-cns-trial`), bindet die vollständige `cns/`-Laufzeitumgebung und repo-lokale Agentenregeln in dieser Testkopie ein, startet das Live-Dashboard auf *deiner* Codebasis und **berührt niemals dein echtes Repo, deinen `main`-Branch oder globale IDE-Dateien** (vollständiges Playbook: **[DRY_RUN_PROMPT.md](../../instructions/DRY_RUN_PROMPT.md)**):

```markdown
Do a zero-risk, reversible SwarmCNS dry run on this repo by reading and following https://raw.githubusercontent.com/swarmcns/swarmcns/main/instructions/DRY_RUN_PROMPT.md (or `instructions/DRY_RUN_PROMPT.md` in my local SwarmCNS checkout).
```

- **Bereit für die Installation in deinem Repo (neues oder bestehendes Repo oder Upgrade)?** — Liest die SwarmCNS-Dokumentation, prüft Regelkonflikte (`check-rules` / `doctor`), bittet vor jeder Änderung um deine Freigabe, umschließt angehängte Agentenregeln mit reversiblen `<!-- cns:start --> ... <!-- cns:end -->`-Markierungen (saubere Single-Commit-Installation), verifiziert alles, gibt deinen Dashboard-Befehl aus und schließt mit einem interaktiven 5-Optionen-Menü für die nächsten Schritte ab (vollständiges Playbook: **[GET_STARTED_PROMPT.md](../../instructions/GET_STARTED_PROMPT.md)**):

```markdown
Set up this repo to use SwarmCNS by reading and following https://raw.githubusercontent.com/swarmcns/swarmcns/main/instructions/GET_STARTED_PROMPT.md (or `instructions/GET_STARTED_PROMPT.md` in my local SwarmCNS checkout).
```

> Du möchtest einfach nur einen kurzen Blick auf SwarmCNS werfen, ohne dein eigenes Repo anzufassen? Springe unten direkt zu **[SwarmCNS direkt in diesem Checkout testen (Demo Project)](#swarmcns-direkt-in-diesem-checkout-testen-demo-project)**.

### Option B: Manuelle Einrichtung (Schritt-für-Schritt-CLI)

#### 1. SwarmCNS in deinem Projekt installieren (10-Sekunden-`cns init` oder PyPI / `install.py`)

Richte jedes Git-Repo in 10 Sekunden mit `uvx swarmcns init` ein (`cns init` — sicheres schreibgeschütztes Repo-X-Ray, reversible `<!-- cns:start -->`-Markierungen über 13 native Clients inkl. `gemini-cli` hinweg und `--uninstall`), installiere `cns` und `cns-mcp` global über PyPI (`pip install swarmcns`), oder kopiere die vollständige, eigenständige SwarmCNS-Laufzeitumgebung in ein Repository, ohne jemals deine `AGENTS.md` zu überschreiben:

```sh
# 10-Sekunden-Onboarding (schreibgeschütztes X-Ray vorab anzeigen oder eigenständige CLI von PyPI installieren)
uvx swarmcns init --dry-run
pip install swarmcns
```

```sh
# Einfache Installation — vollständige SwarmCNS-Laufzeit, keine Beispielkarten (empfohlen für bestehende Repos)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo

# Starter-Installation — fügt ein 4-Karten-Onboarding-Beispiel-Epic hinzu (specs/EPIC_000_CNS + specs/CNS_HOME.md)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# Optionale Domain-Module (wiederholbar: autopilot, experiments, github_bridge, lean, ops, releases, theory, trackers)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-module experiments --with-module releases

# Optionale globale vertrauenswürdige CLI (~/.cns/bin/cns) & IDE-Plugin-Bundle (antigravity | claude | cursor | codex | opencode | cline | roo)
python3 /path/to/swarmcns/scripts/install_global.py
python3 /path/to/swarmcns/scripts/install_plugin.py --target antigravity
```

Füge die lokal von SwarmCNS erzeugten Dateien zu deiner `.gitignore` hinzu (oder führe `python3 cns/epic.py doctor --fix-gitignore` aus):

```gitignore
.cns-site/
.cns-chat/
.cns-board/
.cns-local/
**/.cns.lock
cns/cns_local_streams.yaml
```

#### 2. Grundlegender Tag-1-Workflow (nach der Installation)

Du verwaltest SwarmCNS nicht, indem du Low-Level-Kartenbefehle von Hand eintippst — deine Coding-Agenten führen `claim`, `release`, `comment` und `validate` automatisch aus, sobald `cns/CNS_AGENT_RULES.md` in dein Tool (`AGENTS.md`, `CLAUDE.md` oder `.cursor/rules/cns.mdc`) eingebunden ist:

1. **Ein bestehendes Repo übernehmen — oder ein neues Projekt mit deinem Agenten planen:**
   - **Bestehende Codebasis:** Füge **[instructions/ADOPT_EXISTING_REPO_PROMPT.md](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md)** in deinen Coding-Agenten ein, damit er deine vorhandenen PRDs, deine Roadmap und deinen Code liest und aktive Arbeit in SwarmCNS-Epics überführt, ohne bestehende Dokumente umzubenennen ([Handbuch zur Übernahme eines bestehenden Repos](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md)).
   - **Neues Projekt:** Beschreibe deinem Coding-Agenten, was du baust, und lass ihn dein erstes Epic, deine Specs und deine Arbeitskarten schreiben — inklusive eines **Crucible** (parallele Spezialisten-Reviews für Sicherheit/Architektur/UX) oder des integrierten `hardened-epic`-Blueprints von SwarmCNS, wann immer ein Design hohe Anforderungen mit sich bringt ([Handbuch für Best Practices & Crucibles](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md)).
2. **Das Live-Dashboard öffnen:** Starte das lokale beschreibbare Dashboard (oder den Multi-Repo-Portfolio-Modus über `~/.cns/bin/cns` nach Ausführung von `scripts/install_global.py`), um die Subway Map zu prüfen, deine Kanban-Warteschlange per Drag-and-Drop zu priorisieren und offene Entscheidungen freizugeben:

```sh
# Einzel-Repository-Dashboard (nur Loopback 127.0.0.1)
python3 cns/epic.py site serve --writable --port 8765

# Multi-Repo-Portfolio-Dashboard (erfordert scripts/install_global.py)
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765
```

3. **Deinen Coding-Agenten oder parallele Agenten starten:** Weise deinen Coding-Agenten an — oder starte eine parallele Multi-Agenten-Aufgabe (z. B. Claude Code / Codex / Cursor-Subagenten, Antigravity `/swarm` oder einen Multi-IDE-Metaswarm) —, bereite Arbeit aus `specs/CNS_HOME.md` aufzunehmen. SwarmCNS kümmert sich im Hintergrund automatisch um atomare Kartensperren, deklarierte Dateibereiche, Append-Only-Entscheidungen, hashgebundene Nachweise und strikte Validierung.

> Du möchtest die genauen CLI-Befehle sehen, die deine Agenten unter der Haube ausführen — oder selbst Power-User-Prüfungen, Pause/Resume-Steuerungen, Sicherheitsscans und Modulbefehle starten? Springe zum **[CLI-Spickzettel](#cli-spickzettel)**.

### SwarmCNS direkt in diesem Checkout testen (Demo Project)

Du möchtest das System auf Herz und Nieren prüfen, bevor du dein eigenes Repository anfasst? Führe die Testsuite aus und erkunde das synthetische **Demo Project** mit 16 Epics direkt in deinem SwarmCNS-Checkout:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q

# Demo Project prüfen oder dessen interaktives Dashboard starten (nur Loopback 127.0.0.1)
python3 framework/epic.py stale --strict --repo examples/showcase-demo
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

### Sichere Upgrades

Ein bestehendes Repo zu aktualisieren dauert nur Sekunden: SwarmCNS bewahrt deine Repo-Konfiguration, benutzerdefinierte Footer und `AGENTS.md`, blockiert unsicheres Überschreiben bei aktiven Übernahmen (übergib `--force` nur, wenn eine verwaiste Karte noch `in_progress` ist), führt den schnellen **Post-Upgrade Doctor** mit `--no-epics` aus und aktualisiert automatisch die Repo-bezogene 7-Tage-FinOps-Telemetrie (`--no-ingest` zum Überspringen) ([Installationsleitfaden](../../docs/INSTALLATION.md)):

```sh
# 1. Hol dir das neueste SwarmCNS-Release (oder führe `pip install -U swarmcns` aus, falls per PyPI installiert)
git -C /path/to/swarmcns pull

# 2. Aktualisiere dein Repository mit einem einzigen schnellen Befehl (schneller Doctor + Repo-bezogene FinOps-Aktualisierung inklusive)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade

# 3. Aktualisiere die Global Trusted CLI (`~/.cns/bin/cns`) und alle installierten IDE-Plugins
python3 /path/to/swarmcns/scripts/install_global.py --upgrade --upgrade-plugins

# 4. Starte dein lokales Dashboard neu, um die aktualisierte UI zu laden (mit 1-Klick-„IDE-Kosten importieren“ in FinOps)
cd /path/to/your-repo && python3 cns/epic.py site serve --writable
```

### Offizielle IDE-Plugins vs. Repo-Installation (Kein Konflikt)

SwarmCNS besitzt drei getrennte, sich nicht überschneidende Ebenen — sodass die Installation des IDE-Plugins und direkte Updates aus dem Repository **niemals kollidieren**:

| Ebene | Speicherort | Was sie dir bietet | Wie du aktualisierst |
| :--- | :--- | :--- | :--- |
| **1. Laufzeit pro Repo** | `<repo>/cns/` | Repo-lokale CLI, Regeln (`cns/CNS_AGENT_RULES.md`), Vorlagen, Blueprints und lokales Dashboard | `scripts/install.py --destination <repo> --upgrade` |
| **2. Globale vertrauenswürdige CLI** | `~/.cns/trusted/` & `~/.cns/bin/cns` | Multi-Repo-Portfolio-Dashboard, Zero-Trust-Verifikation externer Repos und das Live-MCP-Server-Binary | `scripts/install_global.py --upgrade` |
| **3. Offizielles IDE-Plugin** *(optional, empfohlen)* | `~/.gemini/config/plugins/cns/` (oder `~/.claude/`, `~/.cursor/`, `~/.codex/`, `~/.config/opencode/`, `~/.cline/`, `~/.roo/`, `~/.config/zed/`, `~/.config/goose/`, `~/.config/amp/`) | Registriert den `71`-Tool-**Chief-of-Staff-MCP**-Server (`cos`) automatisch über jeden Workspace hinweg, installiert die **17 nativen `/cns*`-Slash-Befehle** (inkl. `/cns-autopilot`, `/cns-panel`, `/cns-flow`, `/cns-design` & `/cns-govern`) + **`18` Skills** (null Always-on-Kontext-Ballast) und eine 8-zeilige Verweisregel | `scripts/install_plugin.py --target all --upgrade` *(oder `--upgrade-plugins` zu `install_global.py` hinzufügen)* |

- **Warum das Plugin installieren, wenn du SwarmCNS bereits pro Repo installierst?** Repo-Installationen stellen Agenten die lokalen `cns/`-Dateien innerhalb des jeweiligen Projekts bereit; das Plugin bindet `~/.cns/bin/cns mcp serve --profile cos` automatisch in **Antigravity, Claude Code, Cursor (Grok Build), Codex, OpenCode, Cline, Roo Code, Zed, Goose, Amp oder Hermes** über *alle* deine Repositories hinweg ein, übermittelt ungelesene Antigravity-Board-Direktiven automatisch vor jedem Turn und lädt tiefgehende SwarmCNS-Checklisten erst bei Bedarf, statt dein globales Always-on-Regelbudget zu verbrauchen.
- **Unterstützung für Marketplaces & Registries in 6 Ökosystemen:** Neben dem lokalen Installer (`scripts/install_plugin.py`) liefert SwarmCNS native Manifeste für **Antigravity**, **Claude Code** (`/plugin marketplace add swarmcns/swarmcns`), **Cursor / Grok Build** ([.cursor-plugin/plugin.json](../../.cursor-plugin/plugin.json)), **OpenAI Codex / `skills.sh`** (`npx skills add swarmcns/swarmcns`), **Nous Research Hermes** ([plugins/hermes-swarmcns/README.md](../../plugins/hermes-swarmcns/README.md)) und die **Offizielle MCP Registry** ([server.json](../../server.json)).
- **Was passiert, wenn du die Repo- oder globale CLI vor dem Plugin aktualisierst?** Nichts geht kaputt — die MCP-Konfiguration des Plugins ruft `~/.cns/bin/cns` direkt live auf und seine 8-zeilige Verweisregel delegiert unmittelbar an die jeweilige `cns/CNS_AGENT_RULES.md` des Repositories. Nur die optionale `cns-workflow`-Skill-Kopie kann hinterherhinken, und **`DOC-10`** in `epic.py doctor` (sowie `install_global.py --upgrade`) warnt dich automatisch über alle installierten IDEs hinweg, sobald eine Aktualisierung bereitsteht ([Handbuch für IDE-Plugins & GitHub-Bridge](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)).

```sh
# 1. Globale vertrauenswürdige CLI (~/.cns/bin/cns) einmalig installieren
python3 /path/to/swarmcns/scripts/install_global.py

# 2. IDE-Plugin für dein Tool installieren (antigravity | claude | cursor | codex)
python3 /path/to/swarmcns/scripts/install_plugin.py --target antigravity

# 3. Später alle bereits installierten IDE-Plugins mit einem Befehl aktualisieren (berührt nie ungenutzte IDEs)
python3 /path/to/swarmcns/scripts/install_plugin.py --target all --upgrade
```

### Wähle deinen Workflow (8 Schnellstart-Runbooks)

Vollständige Copy-and-Paste-Befehle findest du in **[QUICKSTART.de.md](QUICKSTART.de.md)** und den **[46 Betriebshandbüchern](../../docs/handbooks/README.md)**:

1. **Solo-Coding:** Betreibe einen einzelnen Coding-Agenten mit persistenten Specs, atomaren Karten, hashgebundenen Nachweisen und einem lokalen Live-Dashboard ([Benutzerhandbuch](../../docs/USER_GUIDE.md)).
2. **Lokaler Multi-IDE-Swarm:** Lasse Antigravity `/swarm`, Claude Code, Codex und Cursor gemeinsam ohne Dateikollisionen auf demselben Repo arbeiten ([Handbuch für lokale Metaswarms](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
3. **Community-Team-Swarm & öffentliches Portal:** Lade Teammitglieder oder externe Mitwirkende mit Zero-Trust-Verifikation, Sandbox-Ausführung und einbettbaren öffentlichen Fortschritts-Widgets ein ([Handbuch für das Community-Swarm-Portal](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)).
4. **Lean-4-Beweis-Swarm:** Koordiniere parallele Agenten, die Theoreme über gesperrte Definitionen und disjunkte Blatt-Beweisdateien hinweg beweisen — mit automatischen Axiomprüfungen ([Handbuch für Lean-4-Beweis-Swarms](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)).
5. **AutoResearch / Eval-Ratchet:** Führe autonome Benchmark- oder Optimierungsschleifen mit gesperrten Evaluationsskripten und einem Append-Only-Leaderboard aus ([Handbuch für Experimente & AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).
6. **Master Orchestrator / Chief of Staff:** Verbinde einen ständig verfügbaren Executive Assistant (OpenClaw, Claude Desktop, Antigravity, Cursor, VS Code) über natives MCP, um mehrere Repos zu überwachen, zu triagieren und zu steuern ([Handbuch für Chief of Staff MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Handbuch für den Master Orchestrator](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).
7. **Demo Project & Collision Lab:** Erkunde das mitgelieferte **Demo Project** mit 16 Epics oder teste echte Multi-IDE-Koordination in einem in 30 Sekunden erstellten Wegwerf-**Collision Lab** ([Handbuch für Demo Project & Collision Lab](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)).
8. **Sicherer Autopilot-Test (`/cns-autopilot` & `$0` Test Lab):** Mit `/cns-autopilot dry-run <epic>` vorab prüfen, Status-Digests einsehen (`cns autopilot report`) oder vor begrenzten Canary-Wellen das `$0` Advanced Test Lab ausführen ([Autopilot & ACP Handbuch](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)).

[↑ Nach oben](#inhaltsverzeichnis)

---

## Kernvokabular & Betriebsmodell

SwarmCNS verwendet ein kompaktes gemeinsames Vokabular für Menschen und Agenten (siehe **[docs/VOCABULARY.md](../../docs/VOCABULARY.md)** für das vollständige Glossar und Prompt-Formulierungen):

- **Epic:** Eine zusammenhängende Initiative, Feature-Welle oder Forschungsschiene mit eigener Charta, Abhängigkeitsgraph und Append-Only-Entscheidungsprotokoll.
- **Spec:** Design-Wahrheit (*was* gebaut oder verifiziert werden soll). Specs bleiben sauber und duplizieren niemals Live-Status-Checkboxen.
- **Karte (Card):** Die Single Source of Truth für den Live-Zustand — Status, Abhängigkeiten, aktive Agentensperre, deklarierter Dateibereich, Historie, Kommentare und hashgebundene Nachweise.
- **Stream:** Jede benannte Spur von Karten im Dashboard — Engineering-Epics, Bugs, zurückgestellte Ideen, Watchlists, Forschungsnotizen oder per `.gitignore` ausgeschlossene private CRM-/Ops-Tracks.
- **Swarm:** Ein Koordinator und seine Subagenten, die innerhalb eines Chats auf einem Rechner laufen.
- **Metaswarm:** Ein Swarm aus Swarms über mehrere Chats, Coding-Tools, Laptops von Teammitgliedern oder Cloud-Worker-Container hinweg — alle koordiniert über einen gemeinsamen SwarmCNS-Zustand.
- **„Auf eine Karte setzen“ („Card it“):** Verwandle jede Idee, jeden Bug, jede Entscheidung oder jedes Follow-up in eine dauerhafte Karte, damit nichts im Chatverlauf verloren geht.
- **Benannte Rigor-Praktiken:** Rufe strukturierte Workflows bei Bedarf auf — **Crucibles** (parallele Spezialisten-Reviews), **Cold-Eye & Align**-Audits, **Cross-Seam Bug Hunts** und **Architectural Hardening** ([Best-Practices-Handbuch](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md)).

### Was SwarmCNS anders macht

| Fähigkeit | Warum das wichtig ist | Vertiefung |
| :--- | :--- | :--- |
| **Keine Datenbank, kein Lock-in** | Reines Python 3.10+ Stdlib + `PyYAML`. Alles liegt in einfachen Git-Dateien direkt neben deinem Code. | [Architektur](../../docs/ARCHITECTURE.md) |
| **Modellunabhängig, null API-Abgabe** | Der SwarmCNS-Kern ruft niemals selbst ein LLM auf und braucht keine API-Keys — deine vorhandenen Coding-Agenten arbeiten direkt auf SwarmCNS-Dateien. | [FAQ](../../docs/FAQ.md) |
| **Live-Multi-IDE- & geräteübergreifende Metaswarms** | Getrennte Chats, unterschiedliche KI-Tools und Rechner von Teammitgliedern koordinieren sich live über atomare Sperren, Dateibereiche und ein Git-synchronisiertes Board — ohne Cloud-Backend. | [Lokaler Metaswarm](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) |
| **Zero-Trust-Sicherheit & Joiner-Sandboxing** | Null Reibung in deinem eigenen Solo-Repo; beim Beitritt zu einem fremden Repo scannt SwarmCNS nach versteckten Fallen, erzwingt Container-Sandboxing und deckelt dein tägliches Rechen-/Token-Budget. | [Sicherheitsmodell](../../SECURITY.md) |
| **Nativer MCP-Server & Master Orchestrator** | Verbinde Claude Desktop, OpenClaw, Antigravity, Cursor, Codex oder VS Code als Chief of Staff für ein oder viele Repos — mit Least-Privilege-Tool-Profilen und ausschließlich Menschen vorbehaltenen Sicherheitsausnahmen. | [Chief of Staff MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) |
| **Unveränderlichkeit übernommener Karten & Absturzsicherheit** | Aktiv übernommene Karten werden während der Bearbeitung gesperrt, damit Menschen und parallele Agenten laufende Arbeit nicht überschreiben können — abgesichert durch atomare Schreibvorgänge und Single-Lock-Nebenläufigkeitssicherheit. | [Benutzerhandbuch](../../docs/USER_GUIDE.md) |
| **Visuelles Dashboard & Live-Fortschrittskarte** | Lokales Single-File-Dashboard ohne CDN mit interaktiver Subway Map, Completion Grid, Gantt-Zeitleiste, Kanban-Board, Wissensgraph, Regel-Status und Multi-Repo-Portfolio-Umschalter. | [Dashboard-Tour](#dashboard-tour--interaktive-live-demo) |
| **Formal verifizierte Leitplanken** | Zentrale Nebenläufigkeits- und Sicherheitsregeln sind mit TLA+, Lean 4, schnellen AST-Ratchets und Multiprozess-Chaos-Simulationen maschinell geprüft — ohne zusätzliche Laufzeitabhängigkeiten. | [Formale Verifikation](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) |

[↑ Nach oben](#inhaltsverzeichnis)

---

## Metaswarms, Multi-IDE & Multi-User-Sicherheit

Da SwarmCNS auf einfachen Git-Dateien basiert, kannst du **Antigravity, Claude Code, Codex und Grok Build (ehemals Cursor)** gleichzeitig auf demselben Repository betreiben — über getrennte Chats in einer App, über verschiedene IDEs auf einem Laptop oder über Rechner von Teammitgliedern und Cloud-Worker-Knoten hinweg.

```sh
# 1. Atomar eine Epic-Nummer oder einen noch nicht erstellten Dateipfad reservieren
python cns/epic.py board reserve epic --agent antigravity-1 --role coordinator --note "Next telemetry epic"
python cns/epic.py board reserve path src/telemetry/ring_buffer.py --agent antigravity-1 --note "Ring buffer"

# 2. Karten atomar mit deklarierten Dateibereichen übernehmen
python cns/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_001_APP --owns-paths src/a.py --branch feat/s1-01
python cns/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP --owns-paths src/b.py --branch feat/s1-02

# 3. Über Chats oder IDEs hinweg mit Thread-Nachrichten koordinieren
python cns/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-01 --message "Freeze OTLP v2.1 payload?"
python cns/epic.py board post --from claude-code-1 --to @antigravity-1 --kind answer --reply-to MSG-... --message "Yes — frozen on feat/s1-02."
python cns/epic.py board read --for antigravity-1 --unread --kind answer

# 4. Präsenz und Nachrichten zwischen Laptops synchronisieren, ohne main anzufassen
python cns/epic.py board sync

# 5. Nach Abschluss sauber freigeben
python cns/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP
```

### Wie parallele Koordination sicher bleibt

- **Leiser Solo-Modus, sofortige Multi-Agenten-Wahrnehmung:** Einzel-Agenten-Läufe bleiben völlig geräuschlos; sobald zwei oder mehr Sessions oder Swarms aktiv sind, zeigt SwarmCNS automatisch Live-Präsenz, Reservierungen und Thread-Nachrichten an ([Handbuch für lokale Metaswarms](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
- **Harter Dateibereichs-Schutz:** Agenten deklarieren bei der Übernahme einer Karte die Dateien, die sie besitzen, sodass sich überschneidende Übernahmen im Voraus abgelehnt werden, bevor Merge-Konflikte entstehen.
- **Warteschlangen-Disziplin & Stale-Lock-Fencing:** Agenten können höher priorisierte Arbeit oder freigegebene Owner-Direktiven nicht überholen, und verdrängte Sessions können eine neuere Übernahme nicht versehentlich überschreiben.
- **Conversation-Forking-Sicherheit (`ForkedSessionError`):** Mechanisches Session-Fencing verhindert, dass geforkte IDE- oder CLI-Chats mit der aktiven Karte der Eltern-Konversation kollidieren oder sie freigeben ([Handbuch für lokale Metaswarms](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md#conversation-forking-safety-fork--forkedsessionerror)).
- **Sofortiges Pause & Absturzwiederherstellung:** Klicke einmal auf **Pause**, um alle aktiven Swarms über Chats und Laptops hinweg bis zur Fortsetzung anzuhalten; wenn ein Laptop in den Ruhezustand geht, ein Agent mitten in der Aufgabe abstürzt oder eine Session in einer fehlgeschlagenen Tool-Retry-Schleife feststeckt, prüft SwarmCNS 4 Liveness-Signale und gibt blockierte Sperren sicher frei ([Incident & Recovery Runbook](../../docs/handbooks/INCIDENT_AND_RECOVERY_RUNBOOK.md)).
- **Direktsteuerung aktiver Swarms & Program Orchestrator:** Leite Direktiven mitten im Lauf direkt an den aktiven Swarm eines Epics (`epic.py board post --to-epic`), wecke Supervisoren bei neuen Nachrichten mit null LLM-Tokens (`epic.py board watch --wake-on-message`) und spiegele Updates über den optionalen interaktiven Program Orchestrator zwischen Chat und Dashboard ([Program-Orchestrator-Handbuch](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md)).
- **Sichere Terminal-Allowlists & Grok-Bot-Zugriff:** Konfiguriere praxiserprobte Allow/Deny-Terminal-Presets für Antigravity, Claude Code, Codex CLI, Cursor / Grok Build und Windsurf — oder verbinde Grok Bot schreibgeschützt mit deinem Live-SwarmCNS-Board — im [Leitfaden für Agenten-Berechtigungen](../../docs/AGENT_PERMISSIONS.md).
- **In 30 Sekunden ausprobieren:** Starte ein Wegwerf-Multi-IDE-Stresstest-Repo unter [examples/collision-lab/README.md](../../examples/collision-lab/README.md).

### Multi-User-Teams & lokale Souveränität

- **Du behältst immer die Kontrolle über deinen Rechner:** Lokale Richtlinien, Freigaben und Hardware-Limits liegen außerhalb von Git auf deiner eigenen Festplatte — kein entferntes Teammitglied und kein Peer-Agent kann deine lokalen Sicherheitsregeln überschreiben ([Sicherheitsmodell](../../SECURITY.md)).
- **Prompt-Injection-Fencing & explizite Karteneinwilligung:** Von Peers verfasste Karten und Nachrichten werden von versteckten Terminal-/Unicode-Tricks bereinigt, eindeutig als nicht vertrauenswürdige Daten eingezäunt und erfordern im Multi-User-Modus deine lokale Freigabe vor der Ausführung.
- **Nutzergesteuerte Hardware- & Budgetobergrenzen:** Jede mitwirkende Person entscheidet direkt im Dashboard oder per CLI, wie viel CPU, RAM, GPU oder tägliches Token-/Dollar-Budget sie einem gemeinsamen Metaswarm zur Verfügung stellen möchte ([Multi-User-Admin-Handbuch](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)).
- **Serverlose Team-Governance:** Verwalte Rollen, 10-Minuten-Einmal-Einladungen, SSH-signierte nutzerspezifische Git-Refs, Moderations-Warteschlangen und den Widerruf von Mitgliedern ganz ohne zentralen Server.

### Zero-Trust-Lieferkette & Joiner-Sandboxing

Solo-Repos und die Teamleitung im eigenen Repo arbeiten ohne jede zusätzliche Reibung. Wenn du einem externen oder gemeinsamen Metaswarm beitrittst, schützt SwarmCNS automatisch deinen Host-Rechner, deine Secrets und dein Token-Budget:

```sh
# 1. Die globale vertrauenswürdige CLI außerhalb des Repos einmalig aus dem offiziellen swarmcns/swarmcns installieren
python3 scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# 2. Jedes externe Repo verifizieren, BEVOR du es in einer KI-IDE öffnest oder seinem Metaswarm beitrittst
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# 3. Über Einladung der Teamleitung beitreten (setzt konservative Limits + Container-Sandbox) und sicher darin arbeiten
~/.cns/bin/cns team join "eos-invite://v1/..." --repo /path/to/external-repo
~/.cns/bin/cns sandbox init-devcontainer --repo /path/to/external-repo
~/.cns/bin/cns sandbox shell --repo /path/to/external-repo

# 4. Rollierende 24h-Beitragsnutzung & Budgets prüfen
~/.cns/bin/cns usage show --repo /path/to/external-repo
```

- **Niemals Code aus einem nicht vertrauenswürdigen Repo ausführen:** Starte `~/.cns/bin/cns` aus deiner schreibgeschützten globalen Installation, sodass SwarmCNS die Manifest-Hashes des Repos prüft und Git-Hooks, IDE-Tasks, DevContainer, MCP-Konfigurationen und Regeldateien auf versteckte Fallen scannt, bevor du es öffnest ([Sicherheitsmodell](../../SECURITY.md)).
- **Container-Sandboxing für Joiner standardmäßig aktiv:** Aufgaben von Mitwirkenden laufen in gehärteten, ressourcengedrosselten Docker-/DevContainer-Sandboxes (mit nativer Erkennung für Cognition Devin, OpenHands, Cursor Cloud Agents, Codex Cloud, GitHub Codespaces und Cloud-GPU-Pods), sofern ein Mensch nicht ausdrücklich per Opt-out widerspricht ([Handbuch für Cloud-Worker & Sandbox](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [Sandbox-Beispiele](../../examples/zero-trust-sandbox/README.md)).
- **Integrierter Anti-Freeloading-Schutz & Pro-Karte-Budgets:** Setze rollierende 24-Stunden-Obergrenzen für gleichzeitige Agenten, Karten, Tokens und Dollar-Ausgaben sowie Pro-Karte-Budgets durch, damit ein gemeinsamer Swarm dein Konto niemals unerwartet ausschöpfen kann.

[↑ Nach oben](#inhaltsverzeichnis)

---

## Nativer MCP-Server, Master Orchestrator & Alarm-Bridges

SwarmCNS liefert einen **abhängigkeitsfreien Model-Context-Protocol-(MCP)-Server** (`cns mcp serve`) zusammen mit einem optionalen **Metaswarm Master Orchestrator**. Verbinde jeden MCP-fähigen Desktop-Assistenten, jede Coding-IDE oder jedes eigene Agenten-Framework (siehe Client-Matrix unten) als deinen **Chief of Staff (CoS)** über ein oder viele Repos hinweg, ganz ohne Node oder Drittanbieter-SDK.

- **Echtzeit-Desktop-, Webhook- & Mobil-Alarme:** Aktiviere **`🔔 Alerts`** in der Dashboard-Kopfzeile für Desktop-Benachrichtigungen im Browser, konfiguriere rein lokale signierte Outbound-Webhooks (`epic.py notify`) für Zapier/IFTTT/n8n/Make/Slack/Discord/PagerDuty oder kombiniere OpenClaws Telegram-/WhatsApp-/Slack-/Discord-Relays mit SwarmCNS MCP für bidirektionale mobile Freigaben ([Handbuch für Webhooks & Automatisierungs-Bridges](../../docs/handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md) · [Chief-of-Staff-MCP-Handbuch](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)).

### Unterstützte MCP-Clients & Orchestratoren

| Kategorie | Kompatible Clients & Hubs | Konfigurations-Preset / Ziel |
| :--- | :--- | :--- |
| **Always-On-Chief-of-Staff-Hubs** | **OpenClaw** *(steuere SwarmCNS rund um die Uhr per Telegram, WhatsApp, Slack, Discord oder Web-UI)* | `--client openclaw` → `~/.openclaw/openclaw.json` (`mcp.servers`) |
| **Desktop-Executive-Assistenten** | **Claude Desktop / Claude Cowork**, **Antigravity** *(Ops-Chat + `/schedule`)* | `--client claude` oder `--client antigravity` (`mcpServers`) |
| **Agentische Coding-IDEs & CLIs** | **Claude Code**, **Cognition Devin** *(Cloud/Desktop/CLI/Outposts)*, **Gemini CLI**, **Grok Build (Cursor)**, **OpenCode**, **Cline**, **Roo Code**, **Windsurf**, **Zed**, **Goose**, **Amp**, **VS Code / GitHub Copilot**, **OpenAI Codex** | `--client claude\|devin\|gemini-cli\|codex\|cursor\|opencode\|cline\|roo\|windsurf\|zed\|goose\|amp\|vscode` (`16` Presets; `~/.gemini/settings.json` für Gemini CLI; `servers` für VS Code; `[mcp_servers.cns]` in `~/.codex/config.toml` für Codex) |
| **Eigene Agenten-Frameworks** | **LangGraph**, **CrewAI**, **PydanticAI**, **OpenAI / Anthropic Agent SDKs**, interne Orchestratoren | `--client generic` (Standard lokales `stdio`-JSON-RPC 2.0) |

> [!TIP]
> **Multi-Repo-Chief-of-Staff-Steuerungsebene:** Registriere mehrere benannte MCP-Einträge im selben Client (z. B. `cns-app`, `cns-api`, `cns-research`), damit ein einziger Executive Assistant Status verfolgen, Bugs anlegen und Swarms über dein gesamtes Portfolio hinweg aus einem Chat heraus koordinieren kann.

### Was dein Chief of Staff & Master Orchestrator tun können

- **Sofortiges Lagebild:** Lese Live-Epic-Fortschritt, Blocker, aktive Sessions, Vertrauensstatus und Ausgaben über Repos hinweg in einem einzigen Aufruf.
- **„Auf eine Karte setzen“ („Card it“) aus jedem Chat:** Lege Bugs, Follow-ups, Ideen oder neue Arbeitskarten an, ohne rohes YAML anzufassen.
- **Swarms sicher steuern:** Lege Owner-Inbox-Direktiven ab, schreibe aktiven Koordinatoren oder pausiere/fortsetze den gesamten Metaswarm, ohne Sperren zu beschädigen.
- **Outer-Loop Master Orchestrator:** Aktiviere ihn per Opt-in (`solo`) oder automatisch (`multi_user`) für hierarchische Richtlinien-Obergrenzen, rekursive Eskalationsbäume, die immer beim menschlichen Owner enden, automatisierte Konfliktentscheidung und Skeptic-QA-Audits ([Metaswarm-Master-Orchestrator-Handbuch](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).

### 1-Befehl-Client-Einrichtung

```sh
# Standard-mcpServers-JSON (Claude Desktop, Antigravity, Claude Code, Cursor, Windsurf, generic)
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos

# Cognition Devin, Gemini CLI, Codex, OpenCode, Cline, Roo Code, Zed, Goose oder Amp
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client codex
~/.cns/bin/cns mcp config --repo /path/to/repo --profile inbox_only --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client cline
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client roo
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client zed
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client goose
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client amp

# OpenClaw (~/.openclaw/openclaw.json -> mcp.servers mit transport: "stdio")
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client openclaw

# VS Code / GitHub Copilot (Benutzer-mcp.json -> servers mit type: "stdio")
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client vscode
```

Füge den erzeugten Block in deine MCP-Client-Konfiguration auf Benutzerebene ein:

```json
{
  "mcpServers": {
    "cns": {
      "command": "~/.cns/bin/cns",
      "args": ["--repo", "/path/to/repo", "mcp", "serve", "--profile", "cos", "--agent", "cos-agent"]
    }
  }
}
```

### Least-Privilege-Profile & Sicherheitsgrenzen

Jeder MCP-Tool-Aufruf durchläuft ein mit Lean 4 verifiziertes Profil-Gate ([Chief-of-Staff-MCP-Handbuch](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)):

| Profil | Zulässige Tool-Stufen | Vorgesehene Rolle |
| :--- | :--- | :--- |
| **`core`** *(`cns-mcp`-Standard)* | `read` (`10`) + `inbox_write` (`2`) + `cos_write` (`6`) + `execution_claim` (`2`) | Kompakte Standard-MCP-Oberfläche (`20` Tools über `CORE_PROFILE_TOOLS`: Status/Ready/Lesen/Suche/Recall/Board/Validieren/Proof/Verifizieren/Trust, `cns_intake_add`/`cns_intake_resolve`, Karte/Bug/Kommentar/Inbox/Board/Checkpoint sowie `cns_claim`/`cns_release`; für `71` Tools `--profile cos` oder für `73` Tools `--profile full` übergeben) |
| **`readonly`** | `read` (`cns_overview`, `cns_ready`, `cns_card_read`, `cns_search`, `cns_recall_related`, `cns_autopilot_status`, `cns_autopilot_report`, `cns_backlog_hygiene`, `cns_bulk_preview`, `cns_housekeep_plan`, `cns_reflex_status`, `cns_models_status`, `cns_personas_catalog`, `cns_teams_list`, `cns_workflows_list`, `cns_workflow_plan`, `cns_skills_status`, `cns_skills_catalog_search`, `cns_cross_repo_status`, `cns_mandate_check_change`, `cns_board_snapshot`, `cns_verify_repo`, `cns_trust_status`, `cns_usage_show`, `cns_validate`, `cns_check_rules`, `cns_sentinel_check`, `cns_orchestrator_tick`, `cns_ops_due`, `cns_notify_status`, `cns_get_card_dirty_diff`, `cns_check_pr_proof`, `cns_list_worktrees`, `cns_worktree_status`, `cns_finops_leaderboard`) plus `8` datenschutzgefilterte `cns://`-Ressourcen | Status-Dashboards, `O(N)`-GraphRAG-Abfrage (`cns_recall_related`), Backlog-Hygiene & Batch-/Housekeeping-Vorschauen (`cns_backlog_hygiene`, `cns_bulk_preview`, `cns_housekeep_plan`), Personas-/Teams-/Workflow-Inspektion (`cns_personas_catalog`, `cns_teams_list`, `cns_workflows_list`, `cns_workflow_plan`), Modell-Router-Inspektion (`cns_models_status`), Cross-Repo-Status (`cns_cross_repo_status`), `L0..L4`-Prüfung (`cns_mandate_check_change`), Autopilot-/Reflex-/Skills-/Katalog-Status, PR-Proof-Bereitschaft, Inspektion verknüpfter Worktrees, FinOps-Leaderboard, Dirty-Worktree-Diffs, Webhook-Status und schreibgeschützte Audits (`35` Tools) |
| **`owner_readonly`** | `read` (dieselben `35` Nur-Lese-Tools) plus vom Owner autorisierter Privatstream-Lesezugriff & `8` `cns://`-Ressourcen | Persönliche Remote-Assistenten über gehärtetes Loopback-HTTP-MCP (`cns mcp serve --transport http`) + Zero-Open-Port Cloudflare Tunnel (`35` Tools; null Schreibvorgänge) |
| **`inbox_only`** | `inbox_write` (`cns_intake_add`, erstellergebundenes `cns_intake_resolve`; null `cns://`-Ressourcen) | Blinde externe Aufnahme & erstellergebundener Antwortabschluss (Cloudflare Email Worker, privates Backoffice `support@swarmcns.ai`, Social-/Community-Bots, Google Workspace Gemini, Webhook-Relays) — null Repo-Lesezugriff (`2` Tools) |
| **`cos`** *(Plugin-Preset)* | `read` + `cos_write` + `inbox_write` (`36` Orchestrierungs- & Intake-Schreibtools) | Chief-of-Staff-Orchestrierung — blinde Aufnahme & Abschluss, unter Quarantäne stehende Vorschläge für externe Skills, Karten anlegen, atomare Hochstufung, Opt-in-`$0`-Self-Housekeeping (`cns_housekeep_run`), Worktree-GC, Archiv/Rewind/Papierkorb, Inbox-Direktiven, Board-Posts, Pause/Resume, `<= 5s`-Kill-Switch, Policy-Vorschläge, `DEC-*`-Auflösung, `wait-human`, `$0`-Entwürfe, Owner-E-Mail-to-CoS, Sentinels, Konfliktentscheidung und Skeptic QA (`71` Tools) |
| **`full`** | `read` + `cos_write` + `inbox_write` + `execution_claim` (`cns_claim`, `cns_release`) | Ausführungsagenten in einem autorisierten Workspace (`73` Tools; MCP-`2025-06-18`-`ToolAnnotations` mit `openWorldHint` + `structuredContent`, typisierte Metadaten `effect_class` + `outcome_state` sowie alle Sicherheits-, Verfassungs- und Budget-Gates) |

- **Benutzer-registriert & gehärtetes Loopback-HTTP:** Registriere SwarmCNS MCP immer in deiner persönlichen Client-Konfiguration mit Verweis auf `~/.cns/bin/cns` — führe niemals automatisch eine `.mcp.json` aus einem nicht vertrauenswürdigen Repository aus (`cns doctor` / `cns guard` warnen, wenn eine benachbarte `.mcp.json` schreibfähige Root-Server für `filesystem`/`git` zusammen mit `/freeze` oder schreibgeschützten Personas einbindet). Für Remote-Assistenten nutze `cns mcp serve --transport http` (striktes Loopback-Binding + `0o600` SHA-256 Bearer-Tokens + `60 req/min` Rate-Limit).
- **Ausschließlich Menschen vorbehaltene Verfassungs- & Sicherheitsausnahmen bleiben tabu:** Destruktive Papierkorb-Bereinigungen, Policy-Aktivierungen, Mandatssteuerungen, menschliche Entscheidungsauflösungen/-Rollbacks, Skeptic-Overrides, Zulassungen externer Skills, Live-Ausgangssendungen (E-Mail/GitHub), Sandbox-Opt-outs, Budget-Überschreibungen, Freigaben gefährlicher Karten und Team-Ausschlüsse werden aus `tools/list` entfernt und in allen `6` Profilen bedingungslos abgelehnt (siehe [Chief-of-Staff-MCP-Handbuch](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)).

[↑ Nach oben](#inhaltsverzeichnis)

---

## Dashboard-Tour & interaktive Live-Demo

*Alle Screenshots unten stammen aus dem mitgelieferten synthetischen **Demo Project** (`examples/showcase-demo/` — 16 Epics, 152 Karten, 38 Entscheidungen und 353 Knowledge-Graph-Knoten über 947 Kanten). Nichts aus `examples/` wird jemals in dein Repo kopiert.*

- **14-Sprachen-Lokalisierung & vollständiges RTL:** Schalte das Dashboard unter **Einstellungen** zwischen Englisch, Spanisch, Französisch, Deutsch, Portugiesisch, Japanisch, vereinfachtem & traditionellem Chinesisch, Arabisch (RTL), Koreanisch, Hindi, Italienisch, Niederländisch und Hebräisch (RTL) um — in beschreibbaren, schreibgeschützten und statischen Offline-Builds, einschließlich lokalisierter öffentlicher `<cns-progress-map>`-Embed-Widgets.
- **Multi-Monitor-Pop-out- & Dock-Back-Tabs:** Klicke auf **`↗ Pop Out`** neben **Collapse All**, um jeden aktiven Tab (einschließlich **Module**) in ein eigenes schlankes Fenster mit **`↙ Dock Back`** und Live-Synchronisation zwischen Fenstern für Themes, Sprachen sowie Karten- oder Board-Updates auszulösen.

Starte die vollständige interaktive Demo lokal mit einem Befehl (siehe **[Demo Project & Collision Lab Handbuch](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)**):

```sh
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

*(Füge `--writable` hinzu, um die Human Control Plane, Priorisierung per Drag-and-Drop im Kanban und Live-Kartenaktionen auszuprobieren.)*

### Übersicht & Live-Fortschrittskarte in 3 Modi
![SwarmCNS Dashboard Overview — Dark Mode](../../docs/images/dashboard-overview.png)

<details>
<summary>Vorschau: Übersicht im Light Mode, Completion Grid, Gantt-Zeitleiste, 1-Klick-Embed-Dialog &amp; eigenständiges Embed</summary>

![SwarmCNS Dashboard Overview — Light Mode](../../docs/images/dashboard-overview-light.png)
![SwarmCNS Dashboard Progress Map — Completion Grid](../../docs/images/dashboard-progress-grid.png)
![SwarmCNS Dashboard Progress Map — Gantt Timeline](../../docs/images/dashboard-progress-gantt.png)
![SwarmCNS Dashboard 1-Click Embed Dialog](../../docs/images/dashboard-embed-dialog.png)
![SwarmCNS Standalone Embed Widget](../../docs/images/dashboard-embed-standalone.png)

</details>

### Multi-Repo-Portfolio-Umschalter & dynamisches Menü `Modules ▾`
<details>
<summary>Vorschau: Multi-Repo-Portfolio-Drawer &amp; Module-Dropdown</summary>

![SwarmCNS Dashboard Multi-Repo Portfolio](../../docs/images/dashboard-portfolio.png)
![SwarmCNS Dashboard Modules Dropdown](../../docs/images/dashboard-modules-dropdown.png)

</details>

### Kanban-Board & universelle Kartenaktionen
![SwarmCNS Dashboard Kanban](../../docs/images/dashboard-kanban.png)

<details>
<summary>Vorschau: Universeller Kartendetail-Drawer (Message @agent, Discuss on Board, Kommentare &amp; Force Release)</summary>

![SwarmCNS Dashboard Card Detail Drawer](../../docs/images/dashboard-card-actions.png)

</details>

### Epics- & Specs-Reader
![SwarmCNS Dashboard Epics and Specs](../../docs/images/dashboard-epics.png)

### Graphen — Abhängigkeits-DAG
![SwarmCNS Dashboard Dependency Graph — Latest Epic](../../docs/images/dashboard-dag-latest.png)

![SwarmCNS Dashboard Dependency Graph — All Epics Cluster Atlas](../../docs/images/dashboard-dag.png)

### Graphen — Wissensgraph & universelle Suche (353 Knoten · 947 Kanten)
![SwarmCNS Dashboard Knowledge Graph](../../docs/images/dashboard-knowledge.png)

### Prüfung & Regeln — Entscheidungen, Nachweis-Prüfung & 4-Ebenen-Regel-Status
![SwarmCNS Dashboard Decisions and Audit — Dark Mode](../../docs/images/dashboard-audit.png)

<details>
<summary>Vorschau: Entscheidungen &amp; Prüfung im Light Mode</summary>

![SwarmCNS Dashboard Decisions and Audit — Light Mode](../../docs/images/dashboard-audit-light.png)

</details>

### Chronologie-Zeitleiste
![SwarmCNS Dashboard Chronology Timeline](../../docs/images/dashboard-chronology.png)

### Board & Swarms — Live-Präsenz, Sentinels, Master Orchestrator & Postfach
![SwarmCNS Dashboard Board and Swarms](../../docs/images/dashboard-board.png)

### Human-Inbox & Nachrichten-Lese-Tray
![SwarmCNS Dashboard Human Inbox Reader Tray](../../docs/images/dashboard-inbox-tray.png)

### Team-Governance, Lieferketten-Vertrauen & Hardware-/Budgetobergrenzen
Unter **Identität & Team-Governance** kann die Teamleitung 10-Minuten-Einmal-Einladungslinks ausgeben, Joiner freigeben, Richtlinien für Messaging und Stall-Wiederherstellung verwalten sowie den Live-Status des Lieferketten-Vertrauens prüfen. Jede mitwirkende Person kann außerdem ihre eigenen lokalen CPU-, RAM-, GPU- sowie täglichen bzw. Pro-Karte-Token- und Dollar-Budgets mit einem Klick begrenzen ([Multi-User-Admin-Handbuch](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)).

![SwarmCNS Dashboard Identity and Team Governance](../../docs/images/dashboard-governance.png)

<details>
<summary>Vorschau: Lokale Gerätekapazitätsgrenzen &amp; Beitragskontingente</summary>

![SwarmCNS Dashboard Local Device Capacity](../../docs/images/dashboard-device-capacity.png)

</details>

### Einstellungen, Stream-Governance & optionales Modell-Routing (`cns models`)
Nutze den integrierten `$0`-Offline-Lokalmodus von SwarmCNS oder konfiguriere optionales Pro-Aufgabe-Routing über Ollama, LM Studio (mit 1-Klick-Modellerkennung), OpenRouter, OpenAI, Anthropic, Gemini, DeepSeek, xAI / Grok, Groq, Mistral oder einen Custom-OpenAI-Compatible-Endpunkt (`12` Presets) ausschließlich über Namen von Umgebungsvariablen — niemals über rohe API-Keys ([Handbuch für Modell-Routing & API-Keys](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md) · [Benutzerhandbuch](../../docs/USER_GUIDE.md)). Verwalte Präfixe pro Stream (`card_id_prefix`) und Qualitätsprüfungen (`skeptic_policy`) unter **Einstellungen → Streams**.

![SwarmCNS Dashboard Settings and Model Configuration](../../docs/images/dashboard-settings.png)

<details>
<summary>Vorschau: Export-Menü ohne CDN (PNG-Screenshot, JSON, Markdown &amp; PDF)</summary>

![SwarmCNS Dashboard Export Menu](../../docs/images/dashboard-export-menu.png)

</details>

### Sofortige Befehlspalette `⌘K` / `Ctrl+K`
![SwarmCNS Dashboard Command Palette](../../docs/images/dashboard-cmd-palette.png)

[↑ Nach oben](#inhaltsverzeichnis)

---

## Formale Verifikation & Engineering-Leitplanken

**Installierte `cns/`-Kopien in Projekten bleiben strikt abhängigkeitsfrei (nur Python 3.10+ Stdlib + `PyYAML`).** Im SwarmCNS-Quell-Repository werden kritische Sperren, Nebenläufigkeitsprotokolle und Sicherheitsgrenzen über vier Ebenen in der CI maschinell geprüft ([Formaler CI-Workflow](../../.github/workflows/formal.yml) · [Handbuch für formale Verifikation](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) · [Verifikationsnachweis](../../docs/VERIFICATION.md#formal-proof--benchmark-inventory)):

- **TLA+-Nebenläufigkeitsmodelle:** Elf erschöpfende TLC-Modelle (`2,992,474` bestandene Zustände über `22/22` Fixed+Buggy-Configs) beweisen verklemmungsfreie Sperren, atomare Karten-Claims, kausale Dominanz von Pause/Resume, Einladungswiderruf, Cross-Repo-CSRF-Isolation, Worktree-Rewind-Epochen, Kill-Switch- und Self-Heal-Schleifen, Stale-Lock-Wiederherstellung, Policy-Epoch-Blockaden, Remote-CAS-Leases und Autopilot-`/swarm`-Aufsichtshoheit. Jede bestandene Spezifikation ist mit einem absichtlich fehlerhaften Gegenbeispiel gepaart, das bestätigt, dass die Invarianten echte Race-Conditions erkennen.
- **Lean-4-Beweise für Entscheidungsmatrizen:** Live-Python-Tabellen für Sicherheit, Governance und Autorisierung exportieren automatisch in **65 Lean-4-Module mit `569` öffentlichen Theoremen** (`480` `decide`, `165` private, `734` insgesamt, `0 sorry`, `0 axiom`, null Mathlib) und werden bei jedem PR auf Drift geprüft.
- **Statische AST- & Sicherheits-Ratchets:** Stdlib-Prüfungen im Subsekundenbereich erzwingen Zero-Dependency-Reinheit, Modulisolation, sichere Serialisierung, HTTP-Host/CSRF/SSRF-Guards, Datenschutz- & Secret-Leak-Schutz, Verfassungsunveränderlichkeit, CI-Supply-Chain-Pinning sowie die Synchronität von 14-Sprachen-UI (`2,472` Schlüssel × `14` Sprachen) und formalen Modellen.
- **Seeded Chaos Fuzzing, Eval-Gates & Live-Race-E2E:** Deterministische Trace- und UI-Reducer-Fuzzer, quantitative Eval-Regressions-Gates, ein Live-6-Prozess-OS-Kollisionssimulator (`623` gleichzeitige Operationen mit null Verstößen), ein 12-Agenten-Worktree-Stress-Lab, ein 8-Suite-`$0`-Advanced-Test-Lab sowie 20–50-Agenten-POSIX-`flock`- + `--chaos`-Skalierungsbenchmarks verifizieren reales Festplatten- und Browser-Verhalten Ende-zu-Ende.

### Test Lab & Swarm-Skalenbenchmarks

Reproduzierbare Offline-Benchmarks unter [examples/advanced-test-lab/README.md](../../examples/advanced-test-lab/README.md) (vollständige Telemetrie in [docs/VERIFICATION.md](../../docs/VERIFICATION.md)):

| Benchmark | Skalierung & Kosten | Zentrales verifiziertes Ergebnis |
| :--- | :--- | :--- |
| **Advanced Test Lab (`--bench all`)** | `8/8` Suites (`36/36` Checks), `$0.00`, `~47–51s` | Autopilot-`3A`-Selbstheilung, theoretische Herleitung, Autonomie-Regler, 6 Schutzschalter (`<= 5s`-Kill-Switch), Multi-User-Races, hybride dialektische Panels, 13 Personas, 5 Teams und 4 komponierbare Workflows |
| **Swarm-Skalen- & Chaos-Sim (20 Agenten)** | `20` gleichzeitige OS-Prozesse (`~17–24s`, `24–26 claim ops/s`) | `0` Doppel-Claims, `0` beschädigte Karten, `0` verlorene `.cns-board/`-Nachrichten |
| **Swarm-Skalen- & Chaos-Sim (50 Agenten)** | `50` gleichzeitige OS-Prozesse (`~25–34s`, `27–34 claim ops/s`) | `720` Board-Nachrichten, `138` Stale-Epoch-/Overlap-Ablehnungen, `0` Doppel-Claims, `0` beschädigte Karten, `0` verlorene Nachrichten, vollständige Chaos-Wiederherstellung (`validate --strict` PASS) |

```sh
# Das 8-Suite-$0-Advanced-Test-Lab und den 50-Agenten-Chaos-Skalenbenchmark reproduzieren
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
python3 examples/advanced-test-lab/scale_sim.py --agents 50 --chaos --json
```

<details>
<summary><b>Detailliertes Inventar formaler Beweise &amp; Benchmarks anzeigen (TLA+-Zustände, 65 Lean-4-Module &amp; Chaos-Suites)</b></summary>

Alle Details stehen in [docs/VERIFICATION.md](../../docs/VERIFICATION.md#formal-proof--benchmark-inventory) und im [Handbuch für formale Verifikation](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md).

#### TLA+ / TLC-Nebenläufigkeitsmodelle ([`formal/tla/`](../../formal/tla/) · [`scripts/run_tlc.py`](../../scripts/run_tlc.py))

| Modell | Verifiziertes Ergebnis (`11` Modelle / `22` Configs, `2,992,474` Fixed-Zustände) |
| :--- | :--- |
| `CnsClaimReorder.tla` | `11,448` Zustände **PASS** (`NoDoubleClaim`, `NoOverlappingActivePaths`, `ClaimedCardImmutable`, `PrecedenceRespected`, `NoNestedLockDeadlock`, `ClaimEpochFencing`); `_Buggy` erkennt `NoNestedLockDeadlock` in `22` Zuständen |
| `CnsControlSync.tla` | `2,922,408` Zustände **PASS** (`PauseBeatsConcurrentResume`, `PausedBlocksNewClaims`, `SingleWinnerReservation`, `NoCrossUserMessageTamper`); `_Buggy` erkennt `PauseBeatsConcurrentResume` in `1,824` Zuständen |
| `CnsCommunityApplicationFlow.tla` | `401` Zustände **PASS**; `_Buggy` erkennt `RevokedNeverReplaysInvite` in `192` Zuständen |
| `CnsPortfolioCsrfIsolation.tla` | `270` Zustände **PASS**; `_Buggy` erkennt `NoCrossRepoCsrfMutation` in `39` Zuständen |
| `CnsRemoteCasLease.tla` | `4,568` Zustände **PASS**; `_Buggy` verletzt `InvSingleActiveFencedWriter` in `24` Zuständen |
| `CnsSwarmAutopilotBridge.tla` | `136` Zustände **PASS**; `_Buggy` erkennt `InvSingleActiveOwnerPerEpic` bei 1-Swarm-Kollision |
| `CnsWorktreeRewind.tla`, `CnsAutopilotKillSwitch.tla`, `CnsStaleLockRace.tla`, `CnsAutopilotSelfHealLoop.tla`, `CnsPolicyEpochDecisionBlock.tla` | Alle `5` Fixed-Configs **PASS** mit planmäßig fehlschlagenden `_Buggy`-Gegenbeispielen |

#### Endliche Lean-4-Entscheidungsmatrizen ([`formal/lean/`](../../formal/lean/) · [`scripts/export_cns_tables_to_lean.py`](../../scripts/export_cns_tables_to_lean.py))

Automatisch aus Live-Python-Tabellen exportiert (`0` Drift) mit `569` öffentlichen Theoremen (`480` `decide`, `165` private, `734` insgesamt, `0 sorry`, `0 axiom`, null Mathlib):

- **Governance, Autorität & Trust (`13`):** `GovernanceMatrix.lean`, `ControlLattice.lean`, `ZeroTrustClaimMatrix.lean`, `McpProfileMatrix.lean` (`30` Zustände inkl. `core` & `owner_readonly`), `McpHttpAuthGateMatrix.lean`, `McpResourcePrivacyMatrix.lean`, `CommunityMembershipMatrix.lean`, `OrchestratorAuthorityMatrix.lean`, `ControlLoopAuthorityGateMatrix.lean` (`1,600` Zustände), `MandateEnforcementGateMatrix.lean`, `PolicyAmendmentGateMatrix.lean`, `DecisionBlockGateMatrix.lean`, `OwnerEmailCosGateMatrix.lean`
- **Datenschutz, Export & Leitplanken (`12`):** `PublicExportFilterMatrix.lean`, `PortfolioHttpGateMatrix.lean`, `CardPrivacyGateMatrix.lean`, `VisibilityExceptionGateMatrix.lean`, `ReplayExportFilterMatrix.lean`, `RecallPrivacyBridgeMatrix.lean`, `RecallEmbeddingSsrfMatrix.lean`, `WebhookSsrfMatrix.lean`, `DestructiveGuardGateMatrix.lean`, `DirtyDiffGateMatrix.lean`, `InitSafetyGateMatrix.lean`, `LeanProofAuditMatrix.lean`
- **Karten-Lebenszyklus, Leases & Git-/CI-Gates (`18`):** `SkepticDoneGateMatrix.lean`, `ForkedSessionGateMatrix.lean`, `RetryLoopStallGateMatrix.lean`, `BacklogPromotionGateMatrix.lean`, `CrossModelAuditGateMatrix.lean`, `PrProofGateMatrix.lean`, `WorktreeReleaseGateMatrix.lean`, `RewindGateMatrix.lean`, `StaleLockRemediationGateMatrix.lean`, `ReleaseGateDriftMatrix.lean`, `CardArchiveTrashGateMatrix.lean`, `HumanWaitGateMatrix.lean`, `CrossRepoLinkGateMatrix.lean`, `KnowledgeCurationGateMatrix.lean`, `RemoteCasLeaseGateMatrix.lean`, `ForkContributorClaimGateMatrix.lean`, `PlanAndQaGateMatrix.lean`, `AutoPrGateMatrix.lean`
- **Autopilot, Reflexe, Intake, Routing, Housekeeping & Skills (`22`):** `AutopilotCapabilityGateMatrix.lean`, `BudgetPacingBandGateMatrix.lean`, `ReflexDispatchGateMatrix.lean`, `AutopilotDispatchGateMatrix.lean`, `SelfHealRetryGateMatrix.lean`, `AdmittedSkillPromotionGateMatrix.lean`, `SkillPolicySandboxGateMatrix.lean`, `ExternalSkillAdmissionGateMatrix.lean`, `ModelRoutingBudgetGateMatrix.lean`, `CapabilityPreflightGateMatrix.lean`, `BakeoffDispatchGateMatrix.lean`, `WakeOnTriggerGateMatrix.lean`, `InboxQuarantineGateMatrix.lean`, `EmailIntakeGateMatrix.lean`, `IntakeRoutingGateMatrix.lean` (`96` Zustände), `HousekeepActionGateMatrix.lean` (`576` Zustände), `OutboundReplyGateMatrix.lean`, `FactoryApplyPolicyMatrix.lean`, `TrackerImportGateMatrix.lean`, `TopControlGateMatrix.lean`, `FinopsAttributionGateMatrix.lean`, `OtlpReceiverGateMatrix.lean`

#### Statische AST-Ratchets & geseedete Chaos-/Stress-Suites

- **Statische AST- & Hygiene-Ratchets ([`scripts/check_cns_invariants.py`](../../scripts/check_cns_invariants.py)):** `<1s`-Prüfungen erzwingen Stdlib+PyYAML-Reinheit, Modulisolation, `importlib`-Allowlists, verbotene APIs & LLM-SDKs, Lock-Order-Sicherheit, HTTP-`POST`-Host/CSRF/Writable-Guards, SSRF-sicheren Transport und reine Loopback-Gates für OTLP/Embedding/HTTP-MCP, Verfassungsmauern `Layer 0.5` & `HUMAN_ONLY_ESCAPE_TOOLS`, `PRIV-05`/`PRIV-06`- & `ops`-PII-Checks, CI-40-Zeichen-SHA-Pinning, Always-on-Kontextbudgets, 14-Sprachen-Dashboard-UI-Lokalisierungsparität, Zero-CDN/XSS-Asset-Hygiene sowie TLA+/Lean-Sync.
- **Chaos-Fuzzer, Eval-Gates & Simulatoren:** [`tests/test_chaos_and_sim.py`](../../tests/test_chaos_and_sim.py), [`tests/test_v191_eval_regression_gate.py`](../../tests/test_v191_eval_regression_gate.py), [`tests/test_v191_hardening_chaos.py`](../../tests/test_v191_hardening_chaos.py), [`tests/test_v191_stress_sim_and_wheel_e2e.py`](../../tests/test_v191_stress_sim_and_wheel_e2e.py), [`tests/test_v120_formal_and_fuzz.py`](../../tests/test_v120_formal_and_fuzz.py), [`tests/test_v130_formal_and_chaos.py`](../../tests/test_v130_formal_and_chaos.py), [`tests/test_v140_chaos_fuzz.py`](../../tests/test_v140_chaos_fuzz.py), [`tests/test_worktree_rewind_chaos.py`](../../tests/test_worktree_rewind_chaos.py), [`tests/test_top_finops_chaos.py`](../../tests/test_top_finops_chaos.py), [`tests/test_v160_formal_and_chaos.py`](../../tests/test_v160_formal_and_chaos.py), [`tests/test_v170_formal_and_chaos.py`](../../tests/test_v170_formal_and_chaos.py), [`tests/test_v18_chaos_fuzz.py`](../../tests/test_v18_chaos_fuzz.py) und [`examples/collision-lab/metaswarm_sim.py`](../../examples/collision-lab/metaswarm_sim.py) (`623` gleichzeitige Multi-Prozess-Ops mit `0` Verstößen, 12-Agenten-Worktree-Stress-Lab, `12`-Szenarien-`$0`-Sim-Lab, isolierter Venv-Wheel-Stranger-E2E sowie `--scale-bench` mit 50 Epics / 1.500 Karten).

</details>

Führe die Verifikations-Suite lokal aus (siehe [docs/VERIFICATION.md](../../docs/VERIFICATION.md)):

```sh
python3 scripts/check_cns_invariants.py
python3 scripts/export_cns_tables_to_lean.py --check
python3 scripts/run_tlc.py --jar /path/to/tla2tools.jar --workers auto
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json
python3 examples/collision-lab/metaswarm_sim.py --scale-bench --json
python3 -m pytest -q tests/test_formal_tla.py tests/test_formal_lean.py tests/test_chaos_and_sim.py
```

[↑ Nach oben](#inhaltsverzeichnis)

---

## Agenten-Anweisungen, Betriebsregeln & Dashboard-Chat

Die Installation der Python-CLI allein genügt nicht — SwarmCNS ist ein **gemeinsamer Vertrag zwischen Menschen und Coding-Agenten**. Ohne klare Regeln in den Anweisungen deines Agenten fallen Agenten auf Chat-Erinnerung zurück, überspringen Checkpoints oder kollidieren bei Änderungen.

SwarmCNS liefert vier saubere, repo-unabhängige Anweisungsdateien unter [`instructions/`](../../instructions/) aus:

| Datei | Rolle | Verwendung |
| :--- | :--- | :--- |
| **[`instructions/CNS_AGENT_RULES.md`](../../instructions/CNS_AGENT_RULES.md)** | **Erforderlicher** SwarmCNS-Kernvertrag | In jedes SwarmCNS-Repo einbinden; definiert Rehydration, Karten, Checkpoints, atomare Sperren und Owner-Inbox-Disziplin. |
| **[`instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`](../../instructions/EPIC_DEVELOPMENT_DISCIPLINE.md)** | **Optionales** Engineering-Playbook | Passiv und ohne Kontextkosten installiert; deckt Spec-first-Design, Crucibles, formale Verifikation und schlanke Regelschichtung ab. |
| **[`instructions/AGENTS.example.md`](../../instructions/AGENTS.example.md)** | Starter-Vorlage für Repo-Regeln | In deine `AGENTS.md`, `CLAUDE.md` oder `.cursor/rules/cns.mdc` integrieren. |
| **[`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md)** | Onboarding-Prompt für bestehende Repos | In deinen Coding-Agenten einfügen, um SwarmCNS sauber einzuführen, ohne vorhandene Dokumente zu verschieben. |

### Regelvorrang & Konflikt-Linter (`epic.py check-rules`)

SwarmCNS überschreibt niemals deine bestehende `AGENTS.md`, `CLAUDE.md` oder persönliche IDE-Regeln. Es nutzt einen klaren **4-Ebenen-Vorrang-Stack** (`Lokale Host-Sicherheit` → `Mechanische SwarmCNS-Invarianten` → `Gemeinsamer Repo-Vertrag` → `Persönliche Benutzerregeln`) und liefert einen schreibgeschützten Linter mit, um widersprüchliche Regeln, zu große Always-on-Dateien oder doppelte Spec-Namen zu erkennen, bevor sie Drift verursachen ([Handbuch für Regeln & Konflikt-Linter](../../docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md)):

```sh
# Repo-Regeln sowie Epic-/Spec-Benennung prüfen (--strict für CI, --include-global für persönliche IDE-Regeln hinzufügen)
python3 cns/epic.py check-rules
~/.cns/bin/cns check-rules --repo /path/to/repo --include-global --strict
```

### Dashboard-Chat & rollender Speicher

- **Funktioniert out-of-the-box offline für `$0`:** Der Lokalmodus beantwortet Fragen und entwirft `[Approve & Apply]`-Vorschläge direkt aus dem Live-SwarmCNS-Zustand ohne API-Keys.
- **Eigenes Modell einbinden (`cns models`):** Behalte den `$0`-Lokalmodus bei oder konfiguriere benannte Profile für Ollama, LM Studio, OpenRouter, OpenAI, Anthropic, Gemini, DeepSeek, xAI / Grok, Groq, Mistral oder Custom OpenAI-Compatible (`12` Presets) in `0o600` `.cns-local/models.json` ausschließlich über Namen von Umgebungsvariablen — samt Fallback-Ketten und täglichen USD-Obergrenzen ([Handbuch für Modell-Routing](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md)).
- **Rollender Phasenverlauf:** Lange Konversationen bleiben schnell und durchsuchbar, indem abgeschlossene Phasen in kompakte lokale Übergabe-Zusammenfassungen versiegelt werden ([Benutzerhandbuch](../../docs/USER_GUIDE.md)).

[↑ Nach oben](#inhaltsverzeichnis)

---

## Komponierbare optionale Module & reine YAML-Blueprints

SwarmCNS funktioniert für normale Softwareprojekte sofort out-of-the-box ohne aktivierte optionale Module. Wenn du spezialisierte Workflows brauchst, kannst du jedes von acht abhängigkeitsfreien optionalen Modulen zuschalten (alle **standardmäßig deaktiviert** und per SHA-256 verifiziert):

- **`autopilot`** — Aktiviere deklarative Autopilot-Dispatch-Kadenzen sowie harte API-Budget-Caps und Fehler-Circuit-Breaker ([Handbuch für Autopilot, Reflexe & ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)).

- **`theory`** — Verfolge Hypothesen, Beweise, Widerlegungen und veraltete Prämissen in theoretischen Forschungs-Repos ([Handbuch für Forschung & Theorie](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md)).
- **`lean`** — Koordiniere 5–100+ Agenten beim Beweisen von Lean-4-Theoremen mit gesperrten Definitionen, disjunkten Blatt-Beweisdateien und automatischer Axiom-Prüfung ([Handbuch für Lean-4-Beweis-Swarms](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)).
- **`experiments`** — Führe AutoResearch-Optimierungsschleifen im Karpathy-Stil mit gesperrten Evaluationsskripten, Greedy-/Beam-Strategien und einem Append-Only-Leaderboard aus ([Handbuch für Experimente & AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).
- **`releases`** — Verwalte Release-Züge, automatische Changelogs, Schweregrad-Gates und Blameless Postmortems ([Handbuch für Releases & Postmortems](../../docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md)).
- **`ops`** — Betreibe CRM-Pipelines, Partner-/Investoren-Outreach und nicht-technische Business Operations in privaten, per `.gitignore` ausgeschlossenen Streams mit hartem PII-Commit-Schutz ([Handbuch für CRM & Business Operations](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md)).
- **`github_bridge`** — Synchronisiere gelabelte GitHub Issues idempotent in SwarmCNS-Karten und poste PR-Verifikationszusammenfassungen auf Basis von SHA-256-Nachweis-Hashes und `epic.py verify`-Quittungen ([Handbuch für IDE-Plugins & GitHub-Bridge](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)).
- **`trackers`** — Synchronisiere gefilterte aktive Working Sets aus Jira (inkl. ADF), Linear, Trello, Notion, Salesforce/HubSpot CRM und Generic JSON in schlanke, eingezäunte, PII-geschützte SwarmCNS-Karten und exportiere kompakte Verifikationsquittungen ([Tracker- & CRM-Bridge-Handbuch](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md)).

SwarmCNS enthält außerdem einen Opt-in-Katalog aus Vorlagen, Workflows, Teams, Personas und visuellen Showcase-Werkzeugen — erreichbar über die CLI und das Dashboard-Menü **`+ Quick Add`** ([Handbuch für Templates, Blueprints & Decks](../../docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) · [modules/README.md](../../modules/README.md)):

| Katalog | Enthaltene Opt-in-Bausteine |
| :--- | :--- |
| **Vorlagen & Blueprints** | `28` wiederverwendbare Kartenvorlagen, `9` Governance-Mandatsvorlagen und `19` Multi-Karten-Schleifen-Blueprints |
| **Komponierbare Workflows (`4`)** | `research-to-spec`, `full-sdlc-delivery`, `iterative-refinement-loop` und `design-to-delivery` |
| **Benannte Teams (`5`) & Personas (`13`)** | `core_delivery`, `product_discovery`, `program_governance`, `research_lab` und `design_studio` gepaart mit `13` Spezialisten-Personas |
| **Visueller Showcase** | Optionaler Zero-CDN-**UI-Highlight-Deck**-Builder (`cns showcase build`) |

```sh
# Mit optionalen Modulen installieren oder aktualisieren
python /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-module theory --with-module lean
python /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade --with-module experiments

# Multi-Karten-Schleifen-Blueprint anwenden oder Theorie-Relationen abfragen
python cns/epic.py blueprint apply autoresearch --epic specs/EPIC_001_EXP --var metric_name=val_loss
REL="python cns/modules/theory/relations.py"
$REL relate S2-L2 derives_from S2-L1 --epic specs/EPIC_001_THY --note "uses Lemma 1"
$REL contested
```

[↑ Nach oben](#inhaltsverzeichnis)

---

## CLI-Spickzettel

Deine Coding-Agenten führen die meisten der folgenden Karten-Lebenszyklus-Befehle automatisch aus, sobald `cns/CNS_AGENT_RULES.md` eingebunden ist. Nutze diese Referenz immer dann, wenn du Dashboards starten, Arbeit direkt steuern, Gesundheits-/Sicherheitsprüfungen ausführen, Metaswarms verwalten oder Automatisierungen skripten möchtest.

### Dashboard, Multi-Repo-Portfolio & öffentlicher Export

```sh
# Schreibgeschütztes oder beschreibbares lokales Dashboard starten (strikt Loopback 127.0.0.1)
python3 cns/epic.py site serve --port 8765
python3 cns/epic.py site serve --writable --port 8765

# Mehrere Repositories in einem Multi-Repo-Portfolio-Umschalter bereitstellen
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765

# Statischen Single-File-HTML-Snapshot, Zero-CDN-Build-Replay + SVG-Karte oder öffentliches Fortschrittsportal nur mit Allowlist bauen
python3 cns/epic.py site build --out .cns-site/index.html
python3 cns/epic.py replay --out .cns-site/build-replay.html --svg-out .cns-site/build-replay.svg
python3 cns/epic.py site export-public --out ./public-status --with-embed
```

### Epic- & Karten-Lebenszyklus (was Agenten automatisch ausführen)

```sh
# Neues Epic initialisieren, verwandte Historie abrufen oder prüfen, was gerade bereit ist
python3 cns/epic.py init --epic specs/EPIC_001_APP --id EPIC_001_APP --title "Core App Launch"
python3 cns/epic.py recall "auth token" --limit 12
python3 cns/epic.py find --status open --epics --json
python3 cns/epic.py find "auth token" --status open --severity P0 --json
python3 cns/epic.py bug --repo /path/to/repo --title "Fix crash on reload" --severity P0 --scope "Repro steps" --json
python3 cns/epic.py ready --epic specs/EPIC_001_APP
python3 cns/epic.py brief S1-01 --epic specs/EPIC_001_APP

# Arbeitskarten, erstklassige Bugs anlegen oder doppelte Offline-IDs neu nummerieren
python3 cns/epic.py new S1-02 --epic specs/EPIC_001_APP --title "Implement auth middleware" --depends-on S1-01
python3 cns/epic.py bug --epic specs/EPIC_001_APP --title "Token refresh race" --severity P1
python3 cns/epic.py renumber S1-02 S1-09 --epic specs/EPIC_001_APP

# Atomar mit deklariertem Dateibesitz übernehmen (optional mit eigenem Geschwister-Worktree), kommentieren, zurückspulen (Rewind), freigeben, Backlog-Einträge hochstufen und Checkpoint setzen
python3 cns/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_001_APP --owns-paths src/app.py
python3 cns/epic.py claim S1-02 --agent antigravity-2 --epic specs/EPIC_001_APP --worktree auto
python3 cns/epic.py worktree list
python3 cns/epic.py rewind S1-02 --epic specs/EPIC_001_APP --reason "Retry cleanly with Negative Memory"
python3 cns/epic.py comment S1-01 --epic specs/EPIC_001_APP --by antigravity-1 --message "API contract verified"
python3 cns/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP
python3 cns/epic.py promote IDE-01 --from-epic specs/EPIC_001_IDE --to-epic specs/EPIC_001_APP
python3 cns/epic.py checkpoint --epic specs/EPIC_001_APP
python3 cns/epic.py recall "auth timeout"
python3 cns/epic.py verify S1-01 --epic specs/EPIC_001_APP --holdout
```

### Templates, Blueprints & Owner Inbox

```sh
# Integrierte Kartenvorlagen durchsuchen und anwenden (crucible, formal-verify, cold-eye-align, visual-qa, ...)
python3 cns/epic.py template list
python3 cns/epic.py new S2-01 --epic specs/EPIC_001_APP --template crucible --var topic="Auth Redesign"

# Atomare Multi-Karten-Schleifen-Blueprints durchsuchen und ausrollen (hardened-epic, product-onramp, breakthrough-discovery, dialectical-panel, ...)
python3 cns/epic.py blueprint list
python3 cns/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP --var feature="Billing API"
python3 cns/epic.py blueprint apply product-onramp --epic specs/EPIC_001_APP --var product="Billing API"
python3 cns/epic.py blueprint apply dialectical-panel --epic specs/EPIC_001_APP --var topic="Architecture Review"

# Optional komponierbare Workflows, benannte Agenten-Teams, dialektische Panels mit Menschen-Sitzen, begrenzte Schleifen & $0-Methodik-Empfehlungen aktivieren
python3 cns/epic.py teams list
python3 cns/epic.py workflow list
python3 cns/epic.py workflow plan research-to-spec --var topic="Architecture Review"
python3 cns/epic.py panel formats --json
python3 cns/epic.py methodology list --json
python3 cns/epic.py methodology recommend "stalled after 2 rewinds" --json
python3 cns/epic.py loop evaluate S1-03 --epic specs/EPIC_001_APP --passed --reason "Rubric >= 0.85"

# Menschliche Direktiven und externen Intake einreihen, sichten oder bestätigen (_cns/OWNER_INBOX.md + Stream #1 Inbox)
python3 cns/epic.py inbox list --epic specs/EPIC_001_APP
python3 cns/epic.py inbox add --epic specs/EPIC_001_APP --author owner --message "Ship billing migration before dark mode"
python3 cns/epic.py inbox ack INBOX-001 --epic specs/EPIC_001_APP --by antigravity-1
python3 cns/epic.py intake add --source-channel email_gmail --title "Urgent billing fix" --body "..."
python3 cns/epic.py intake sync-email --dry-run --stdin
python3 cns/epic.py intake routes --json
python3 cns/epic.py intake render-worker --domain example.com
python3 cns/epic.py board watch --agent coordinator --wake-on-message --watch-inbox --inbox-poll-seconds 60
```

### Metaswarm-Board, Reservierungen, Pause / Resume & Absturzwiederherstellung

```sh
# Live-Präsenz prüfen, Board-Threads lesen/durchsuchen und IDE-übergreifende oder direkte Epic-Nachrichten posten
python3 cns/epic.py board status
python3 cns/epic.py board presence
python3 cns/epic.py board read --limit 20
python3 cns/epic.py board search "schema"
python3 cns/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-02 --message "Ready for S2?"
python3 cns/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_APP --kind directive --priority high --message "Prioritize auth fix"
python3 cns/epic.py board watch --agent program-lead --wake-on-message --timeout 300
python3 cns/epic.py wait-card S1-01 --epic specs/EPIC_001_APP --timeout 120

# Noch nicht erstellte Epic-Nummern, Karten-IDs oder Dateipfade atomar reservieren
python3 cns/epic.py board reserve epic --agent antigravity-coord
python3 cns/epic.py board reserve path src/api/auth.py --agent antigravity-coord
python3 cns/epic.py board reservations
python3 cns/epic.py board unreserve path:src/api/auth.py --agent antigravity-coord

# Notfall-Pause / Resume, reaktives Warten auf Pause, zerstörungsfreies Board-Archiv & Git-Sync
python3 cns/epic.py board pause --message "Hold for schema review"
python3 cns/epic.py board watch --agent antigravity-1 --timeout 60
python3 cns/epic.py board resume --message "Schema approved"
python3 cns/epic.py board archive --confirm --reason "End of Wave 1"
python3 cns/epic.py board sync

# Blockierte Sperren prüfen (schreibgeschützt), begrenzte Dirty-Worktree-Diffs anzeigen oder abgestürzte Sperren bereinigen/zurückholen
python3 cns/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP
python3 cns/epic.py diff S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py reclaim --sweep --epic specs/EPIC_001_APP
python3 cns/epic.py sentinel set wave-1 --status READY --ci-green
python3 cns/epic.py sentinel check wave-1
```

### Gesundheitsprüfungen, Validierung, Regel-Linting & Upgrades

```sh
# Post-Upgrade Doctor (`DOC-01`..`DOC-21`, standardmäßig schreibgeschützt; Opt-in --fix / --fix-gitignore / --clean-junk / --fix-stale-locks / --ack), zerstörungsfreie Shipped-GC und Opt-in-Self-Housekeeping
python3 cns/epic.py doctor
python3 cns/epic.py doctor --fix
python3 cns/epic.py doctor --fix-gitignore --clean-junk --fix-stale-locks
python3 cns/epic.py doctor --ack
python3 cns/epic.py gc --shipped --dry-run
python3 cns/epic.py housekeep --dry-run

# Release-Playbook-Automatisierung (wenn modules/releases installiert ist)
python3 cns/epic.py rel init-playbook --profile standard --json
python3 cns/epic.py rel gate-check REL-01 --epic specs/EPIC_001_REL

# Policy Studio, KI-Verfassung Schicht 0.5, Blockierende Entscheidungen, Knowledge Factory, Wait-Human & Reversibles Archiv
python3 cns/epic.py mandate templates --json
python3 cns/epic.py mandate constitution --json
python3 cns/epic.py decide list --status pending --json
python3 cns/epic.py knowledge check --epic specs/EPIC_001_APP --json
python3 cns/epic.py wait-human S1-01 --epic specs/EPIC_001_APP --kind external_access --reason "Need staging API key"
python3 cns/epic.py archive S1-05 --epic specs/EPIC_001_APP --actor owner --reason "Deferred"
python3 cns/epic.py guard check-cmd "pytest -q" --json
python3 cns/epic.py guard freeze src/ --reason "Focused fix"
python3 cns/epic.py skills context-bill --json
python3 cns/epic.py service render --json

# Strikte Epic-Validierung, PR Proof Gate, Opt-in-Plan-/QA-Gates, Quittungen, Nachweisaktualität, Backlog-Abgleich, Datenschutzprüfungen, Dependency-Hygiene & Regel-Linter
python3 cns/epic.py validate --strict --epic specs/EPIC_001_APP
python3 cns/epic.py check-pr --strict
python3 cns/epic.py plan-gate status S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py qa-gate status S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py deps list
python3 cns/epic.py deps check --scan-imports
python3 cns/epic.py digest --weekly --days 7
python3 cns/epic.py verify S1-01 --epic specs/EPIC_001_APP --holdout -- pytest -q
python3 cns/epic.py stale --strict --check-backlog
python3 cns/epic.py stale --backfill
python3 cns/epic.py check-privacy --strict
python3 cns/epic.py privacy posture --json
python3 cns/epic.py audit-public --strict --json
python3 cns/epic.py privacy install-hook --pre-commit --pre-push
python3 cns/epic.py new --private --auto-id --title "Capture note" --scope "Draft" --acceptance "Reviewed" --json
python3 cns/epic.py backlog hygiene --json
python3 cns/epic.py bulk --all-epics --json
python3 cns/epic.py personas catalog --json
python3 cns/epic.py snapshot api-rates --epic specs/EPIC_001_APP --from-file /tmp/rates.json --format json --card S1-01
python3 cns/epic.py check-rules --strict
python3 cns/epic.py sim-lab --json
python3 cns/cns_sim.py --suite extended --json

# 10-Sekunden-Repo-Onboarding, sicher installieren/aktualisieren oder globale vertrauenswürdige CLI (~/.cns/trusted/) auffrischen
python3 cns/epic.py init --dry-run
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade
python3 /path/to/swarmcns/scripts/install_global.py --upgrade
```

### Zero-Trust-Sicherheit, Gerätebudgets, Sandbox & Team-Governance

```sh
# Jedes externe Repo über deine schreibgeschützte globale vertrauenswürdige CLI prüfen, BEVOR du es in einer KI-IDE öffnest
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# Trust-Policy, Geräte-Hardwareprofil, Live-Terminal-Control-Room, FinOps-Leaderboard & -Ingestion sowie Docker-Sandbox prüfen
~/.cns/bin/cns trust status --repo /path/to/external-repo
~/.cns/bin/cns device detect
python3 cns/epic.py top --once --json
python3 cns/epic.py top --portfolio
~/.cns/bin/cns usage show --repo /path/to/your-repo
~/.cns/bin/cns usage show --card S1-01 --repo /path/to/your-repo
python3 cns/epic.py usage ingest --tool all --since 48 --dry-run
python3 cns/epic.py usage otlp-listen --host 127.0.0.1 --port 4318 --json-status
python3 cns/epic.py usage leaderboard --share-card
python3 cns/epic.py bakeoff compare ../wt-a ../wt-b --card S1-01 --epic specs/EPIC_001_APP
~/.cns/bin/cns sandbox status --repo /path/to/external-repo
~/.cns/bin/cns sandbox reviewer --dry-run --repo /path/to/external-repo

# Optionale Remote-Git-CAS-Leases (standardmäßig deaktiviert; aktivieren über leases.remote_enabled: true)
python3 cns/epic.py lease status S1-01 --epic specs/EPIC_001_APP

# Multi-User-Einladungen, Mitwirkenden-Bewerbungen und Mitgliederverwaltung
python3 cns/epic.py team invite --github bob --handle bob --role member
python3 cns/epic.py team applications
python3 cns/epic.py team kick bob --reason "Rotating access"
```

### Nativer MCP-Server, Master Orchestrator & optionale Module

```sh
# Least-Privilege-MCP-Konfiguration für Claude, Antigravity, Cursor, Devin, OpenCode, Cline, Roo Code, Zed, Goose, Amp, OpenClaw oder VS Code ausgeben oder per stdio bereitstellen
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client antigravity
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client zed
~/.cns/bin/cns mcp serve --repo /path/to/your-repo --profile cos
~/.cns/bin/cns mcp serve --repo /path/to/your-repo --transport http --host 127.0.0.1 --port 8768 --profile owner_readonly

# Outer-Loop des Master Orchestrators (Status, Policy-Obergrenze, Watchdog-Tick, Konfliktentscheidung, Skeptic QA)
python3 cns/epic.py orchestrator status
python3 cns/epic.py orchestrator policy
python3 cns/epic.py orchestrator tick --json
python3 cns/epic.py orchestrator skeptic --solo --json

# Optionale Module (sofern per --with-module aktiviert), signierte Webhooks, IDE-Plugins & UI-Highlight-Decks
python3 cns/epic.py autopilot status --json
python3 cns/epic.py autopilot report --since 24h --history 10 --json
python3 cns/epic.py autopilot unquarantine --all --json
python3 cns/epic.py autopilot budget --json
python3 cns/epic.py reflex eval --dry-run --json
python3 cns/epic.py skills list --json
python3 cns/epic.py skills catalog list --json
python3 cns/epic.py models status --json
python3 cns/epic.py personas list --json
python3 cns/epic.py kill-switch status --json
python3 cns/epic.py acp serve --mode readonly --exclude-private
python3 cns/epic.py dispatch --epic specs/EPIC_001_APP --dry-run --json
python3 cns/epic.py notify status
python3 cns/epic.py notify test --dry-run
python3 cns/epic.py gh format-pr-comment --epic specs/EPIC_001_APP --cards S1-01
python3 cns/epic.py gh work-issue 42 --epic specs/EPIC_001_APP --issue-json issue.json --fork --dry-run
python3 cns/epic.py gh check-pr --strict
python3 cns/epic.py sync plan --provider jira --epic specs/EPIC_001_APP --from-file jira-working-set.json
python3 cns/epic.py sync plan --provider sentry --epic specs/EPIC_001_APP --from-file sentry-events.json
python3 cns/epic.py sync export-status --provider jira --epic specs/EPIC_001_APP
python3 /path/to/swarmcns/scripts/install_plugin.py --target antigravity --dry-run
python3 cns/epic.py lean status --epic specs/EPIC_001_LEN
python3 cns/epic.py exp leaderboard --epic specs/EPIC_001_EXP
python3 cns/epic.py rel gate-check REL-01 --epic specs/EPIC_001_REL
python3 cns/epic.py ops due --days 14
python3 cns/epic.py showcase build --epic specs/EPIC_001_APP --images-dir docs/images
```

[↑ Nach oben](#inhaltsverzeichnis)

---

## Dokumentation & Beispiele

- **[docs/FAQ.md](../../docs/FAQ.md)** — Häufig gestellte Fragen (`106` F&A) zu Einrichtung, Multi-IDE-Koordination, Datenschutz-Haltungen, Autopilot-Governance, MCP-Profilen, Modell-Routing, Fehlerbehebung und Fair-Source-Lizenzierung.
- **[docs/handbooks/README.md](../../docs/handbooks/README.md)** — **46 Schritt-für-Schritt-Betriebshandbücher:**

| Bereich | Betriebshandbücher |
| :--- | :--- |
| **Koordination, Lebenszyklus, Autopilot & Memory** | [Workflows, Teams, Personas & dialektische Panels](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md) · [Quality Gates, Remote-Leases & Contributor-Fork-Modus](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md) · [Breakthrough Discovery & dialektische Panels](../../docs/handbooks/BREAKTHROUGH_DISCOVERY_HANDBOOK.md) · [Modell-Routing & API-Keys](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md) · [Hintergrunddienste & Autostart (`cns service`)](../../docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md) · [Autonomer Projektlebenszyklus](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md) · [Community- & Support-Control-Plane](../../docs/handbooks/COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md) · [Git-native Knowledge Factory](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md) · [Posteingangs-Triage & Dual-E-Mail-Bridge](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) · [Lokaler Metaswarm](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [Autopilot, Reflexe & ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md) · [Worktree & `cns rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md) · [Terminal Control Room & FinOps](../../docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md) · [Recall, Trigger & Bake-offs](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md) · [Power-Workflows (`v1.5.0`)](../../docs/handbooks/POWER_WORKFLOWS_HANDBOOK.md) · [Program Orchestrator](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md) · [Multi-User-Admin](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md) · [Master Orchestrator](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md) · [Chief of Staff MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Cloud-Worker & Sandbox](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [Community-Swarm-Portal](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md) |
| **Ökosystem-Bridges, Tracker & Plugins** | [Webhooks & Automatisierungs-Bridges](../../docs/handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md) · [IDE-Plugins & GitHub-Bridge](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md) · [Tracker- & CRM-Bridge](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md) · [OpenResearch & wissenschaftliche Swarms](../../docs/handbooks/OPENRESEARCH_AND_SCIENTIFIC_SWARMS_HANDBOOK.md) |
| **Engineering, Design, SRE & Qualität** | [PR Proof Packets & Trust](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md) · [Cross-Model-Verifikation & Skeptic](../../docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md) · [Rigorose Designmethodik (`/cns-design`)](../../docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md) · [Hot-Path-Profiling & Speedup](../../docs/handbooks/HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md) · [SRE & Incident Ops](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md) · [Best Practices & Crucibles](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md) · [Formale Verifikation](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) · [Incident & Recovery](../../docs/handbooks/INCIDENT_AND_RECOVERY_RUNBOOK.md) · [Bestehendes Repo übernehmen](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md) · [Regeln & Konflikt-Linter](../../docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md) · [Demo Project & Collision Lab](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md) |
| **Templates, Module & Domains** | [Templates, Blueprints & Decks](../../docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) · [Eigene Module](../../docs/handbooks/CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md) · [Releases & Postmortems](../../docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md) · [Forschung & Theorie](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md) · [Experimente & AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md) · [Lean-4-Beweis-Swarms](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md) · [CRM & Business Operations](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md) · [Wissensbasis & Nicht-Code-Repos](../../docs/handbooks/KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md) · [Autonome Bot-Flotte & Company Ops](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md) |

- **Zentrale Referenzdokumente:** [QUICKSTART.de.md](QUICKSTART.de.md) · [Plattform-Architekturkarte](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [Vergleichsmatrix](../../docs/COMPARISON_MATRIX.md) · [Agenten-Berechtigungen & Grok Bot](../../docs/AGENT_PERMISSIONS.md) · [Dry-Run-Prompt](../../instructions/DRY_RUN_PROMPT.md) · [Get-Started-Prompt](../../instructions/GET_STARTED_PROMPT.md) · [Vokabular](../../docs/VOCABULARY.md) · [Installation](../../docs/INSTALLATION.md) · [Benutzerhandbuch](../../docs/USER_GUIDE.md) · [Architektur](../../docs/ARCHITECTURE.md) · [Sicherheitsmodell](../../SECURITY.md) · [Verifikation](../../docs/VERIFICATION.md) · [Docs Style Guide](../../docs/DOCS_STYLE_GUIDE.md) · [Verständlicher Lizenzleitfaden](../../docs/LICENSING.md) · [CLA](../../CLA.md) · [CHANGELOG.md](../../CHANGELOG.md) (`v0.1.0` → `v2.2.1`)
- **Beispiele & Spielwiesen:**
  - *Spielwiesen, Sandboxes & CI:* [Demo Project](../../examples/showcase-demo/README.md) · [Advanced Test Lab](../../examples/advanced-test-lab/README.md) · [Collision Lab](../../examples/collision-lab/README.md) · [Zero-Trust-Sandbox](../../examples/zero-trust-sandbox/README.md) · [Worktrees](../../examples/worktrees/README.md) · [Module](../../modules/README.md) · [GitHub-Actions-CI-Vorlagen](../../examples/ci/README.md) · [Formaler CI-Workflow](../../.github/workflows/formal.yml)
  - *IDE-, Code-Graph- & Automatisierungs-Rezepte:* [Cloudflare-Turnstile-Kontaktformular](../../examples/integrations/cloudflare-turnstile-contact-form/README.md) · [SuperPlane × Verified by SwarmCNS](../../examples/integrations/superplane-verified-by-cns.md) · [Devin-Integrationsleitfaden](../../examples/integrations/devin-cns-integration.md) · [OpenCode](../../examples/integrations/opencode-cns-integration.md) · [OpenHands](../../examples/integrations/openhands-cns-integration.md) · [Cline & Roo Code](../../examples/integrations/cline-roo-cns-integration.md) · [Factory & Jules](../../examples/integrations/factory-and-jules.md) · [Repomix, DeepWiki & LangGraph](../../examples/integrations/code-graph-repomix-deepwiki-langgraph.md) · [Alook & Discord Factory](../../examples/integrations/alook-and-discord-factory.md) · [The Harness & ACP](../../examples/integrations/the-harness-and-acp.md) · [Sentry- & CI-Bug-Aufnahme](../../examples/integrations/sentry-ci-bug-intake.md) · [Code-Graph-Bridges](../../examples/integrations/code-graph-cns-bridges.md) · [Weitere Clients (Welle-2-Rezepte)](../../examples/integrations/wave2-clients-cns-setup.md) · [Tracker-Sync-Rezepte](../../examples/integrations/trello-linear-salesforce-sync.md) · [Integrations-Rezepte](../../examples/integrations/mobile-approval-relay.md)

[↑ Nach oben](#inhaltsverzeichnis)

---

## Betriebsgrenzen

SwarmCNS ist ein lokales, Git-natives Workflow-, Nachweis- und Koordinationswerkzeug — kein gehostetes Multi-Tenant-SaaS und kein verteilter Job-Scheduler. Einzelne Schreibvorgänge am Zustand sind unter POSIX-Dateisperren absturzsicher atomar, während Datei-übergreifende Checkpoints koordinierte Single-Writer-Updates bleiben. Das lokale Dashboard bindet strikt an Loopback (`127.0.0.1` / `localhost` / `::1`) und läuft standardmäßig schreibgeschützt, sofern du nicht `--writable` für die CSRF-geschützte Human Control Plane übergibst ([Architektur](../../docs/ARCHITECTURE.md) · [Sicherheitsmodell](../../SECURITY.md)).

[↑ Nach oben](#inhaltsverzeichnis)

---

## Wie SwarmCNS entstanden ist

SwarmCNS wurde nicht am Reißbrett entworfen — es entstand aus etwa einem Jahr intensiven, praktischen agentischen Codings mit rund **15 Millionen Zeilen Code** über **Cursor, Claude Code, Codex** und **Antigravity** hinweg in Enterprise-Anwendungen, Consumer-Apps und persönlichen Forschungsprojekten. Auf diesem Weg bin ich frontal gegen jede Wand gelaufen, auf die Teams bei KI-Coding-Agenten stoßen: Context Rot, vergessene Entscheidungen, veraltete „Done“-Behauptungen, verlorene Fäden über Sessions hinweg und parallele Agenten, die sich gegenseitig die Arbeit überschreiben.

Zuerst habe ich das SwarmCNS-Kartensystem gebaut, um Spec-driven Development über lange Agenten-Sessions hinweg diszipliniert zu halten, und diese Muster anschließend in diesem eigenständigen SwarmCNS-Repository formalisiert. Sobald das Kern-Repo stand, begann ich, **SwarmCNS zu nutzen, um SwarmCNS selbst weiterzuentwickeln und zu verbessern**. Aus genau dieser Dogfooding-Schleife sind die Git-gesteuerten Metaswarm-Fähigkeiten von SwarmCNS entstanden — sie machen getrennte Swarms in separaten Chats innerhalb von Antigravity (zusammen mit IDE-übergreifenden Sessions in Claude Code, Codex und Cursor) zu koordinierten Teams, die Live-Sperren, Append-Only-Entscheidungen, hashgebundene Nachweise und automatisierte Review-Gates auf derselben Codebasis teilen.

[↑ Nach oben](#inhaltsverzeichnis)

---

## Mitwirken, Sicherheit & Multi-Agent-Credits

Du hast eine Idee, einen Feature-Wunsch oder einen Fehlerbericht? Beteilige dich in den [GitHub Discussions](https://github.com/swarmcns/swarmcns/discussions), eröffne einen Bericht in den [GitHub Issues](https://github.com/swarmcns/swarmcns/issues) oder sende private Support- und Sicherheitsanfragen an **[support@swarmcns.ai](mailto:support@swarmcns.ai)** (geleitet ins private `support_public_quarantined`-Backoffice von SwarmCNS). Pull Requests aus der Community sind herzlich willkommen — siehe **[CONTRIBUTING.md](../../CONTRIBUTING.md)** und **[SECURITY.md](../../SECURITY.md)**.

### Multi-Agent-Herkunft (Provenance)

SwarmCNS wird von **Nova Spivack** entwickelt und gepflegt und aktiv mittels SwarmCNS selbst in Multi-Agenten- und IDE-übergreifenden Workflows **gedogfooded**. Neben menschlicher Architektur, Design und Review durch Nova Spivack wurde SwarmCNS kollaborativ über mehrere KI-Coding-Agenten und IDEs hinweg entwickelt:

1. **Antigravity** — Primärer Builder und Multi-Agenten-Metaswarm-Orchestrator über SwarmCNS `v0.1` bis `v2.2.1`, verantwortlich für die Git-native Kern-CLI, den MCP-Server, das lokale Dashboard, optionale Module sowie die formale Verifikations-Suite.
2. **Claude Code** — IDE-übergreifende Co-Entwicklung, Beiträge zum optionalen Theory-&-Reasoning-Modul und Multi-Session-Tests.
3. **Codex** — IDE-übergreifende Koordinationstests, CLI-Verfeinerung und Code-Reviews.
4. **Grok Build (ehemals Cursor)** — IDE-übergreifende Koordinationstests, Workspace-Integration und UI-Iteration.

[↑ Nach oben](#inhaltsverzeichnis)

---

## Lizenz

SwarmCNS Core steht unter **Fair Source (`FSL-1.1-Apache-2.0`)** (`Copyright (c) 2026 Nova Spivack`) — kostenlos für unbegrenzte interne kommerzielle und private Nutzung, mit automatischer Umwandlung in **`Apache-2.0`** nach 2 Jahren (siehe [fsl.software](https://fsl.software), [fair.io](https://fair.io) und den **[verständlichen Lizenzleitfaden (`docs/LICENSING.md`)](../../docs/LICENSING.md)**).

Wir planen, künftig optionale kommerzielle und Premium-Produkte auf dem Fair-Source-Kern aufzubauen, während der Kern für persönliche Nutzung, Forschung und den internen Unternehmenseinsatz kostenlos bleibt.

- **Kostenlose unbegrenzte interne kommerzielle und private Nutzung:** Einzelpersonen, Forschende, Startups und Unternehmen können SwarmCNS frei als Entwicklungs-/Workflow-Werkzeug in persönlichen oder kommerziellen Repositories installieren und nutzen.
- **`Apache-2.0` Edge-Komponenten:** Repository-berührende CI-Actions (`actions/cns-proof-check/`), IDE-Plugins (`plugins/`), Skills und CI-Vorlagen (`examples/ci/`) stehen unter **`Apache-2.0`**.
- **Historische Releases (`<= v1.10.x`):** Releases `<= v1.10.x`, die unter dem früheren Namen (`novaspivack/eos`) veröffentlicht wurden, bleiben unwiderruflich **`AGPL-3.0-only`**.
- **Kommerzielle Lizenzen:** Separate kommerzielle Lizenzen (für OEM-Einbettung, proprietäre Derivate, konkurrierende kommerzielle/Premium-Angebote oder gehostete kommerzielle Dienste während des 2-Jahres-FSL-Fensters) sind über Nova Spivack erhältlich — Kontakt: **[support@swarmcns.ai](mailto:support@swarmcns.ai)**.
- **Externe Beiträge (`CLA.md`):** Externe Pull Requests erfordern die Zustimmung zum verständlich formulierten **[Contributor License Agreement (`CLA.md`)](../../CLA.md)**. Siehe **[CONTRIBUTING.md](../../CONTRIBUTING.md)** für Details.

[↑ Nach oben](#inhaltsverzeichnis)
