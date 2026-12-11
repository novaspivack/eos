<!-- eos-i18n-source: README.md -->
<!-- eos-i18n-source-sha256: 3b3d3968d2eae53d790219a3688724cf482ea649b5f21949cf456833a1ea7af0 -->
<!-- mcp-name: io.github.novaspivack/eos -->

# EOS: 100 % kostenloses, Git-natives Open-Source-Multi-Agenten-OS

[![CI](https://github.com/novaspivack/eos/actions/workflows/ci.yml/badge.svg)](https://github.com/novaspivack/eos/actions/workflows/ci.yml)
[![Verified by EOS](https://github.com/novaspivack/eos/actions/workflows/eos-pr-proof.yml/badge.svg)](https://github.com/novaspivack/eos/actions/workflows/eos-pr-proof.yml)
[![Release](https://img.shields.io/github/v/release/novaspivack/eos)](https://github.com/novaspivack/eos/releases/latest)
[![License: AGPL-3.0](https://img.shields.io/badge/License-AGPL--3.0-blue.svg)](../../LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](../../requirements.txt)

> **EOS ist das agentische Nervensystem.**
> **Eine bahnbrechende plattformübergreifende Koordinationsschicht für KI-Agenten und Swarms.**

EOS ist die 100 % kostenlose, Git-native Steuerzentrale, die die KI-Coding-Agenten, für die du bereits bezahlst, über Chats, IDEs und Rechner hinweg in einfachen Git-Dateien verbindet — und isolierte Tools in einen gedächtnisbeständigen, kollisionsfreien, formal verifizierten Engineering-Swarm verwandelt, ganz ohne Cloud-Server, Datenbank oder API-Keys.

- **IDE-übergreifende Metaswarms:** Koordiniere separate Chats, Tools und Laptops (Claude Code, OpenAI Codex, Antigravity, Cursor, Gemini CLI, OpenClaw) im selben Repository über atomare Karten-Claims, deklarierte Dateisperren und ein Git-synchronisiertes Board — ohne Cloud-Server und ohne API-Keys.
- **Beweis statt Optimismus:** Aufgaben werden nur mit manipulationssicheren SHA-256-Verifikationsquittungen, optionalen blinden Holdout-Szenarien und mechanischer Cross-Model-Prüfung (`Writer != Auditor`) abgeschlossen, gestützt durch formale Lean-4- und TLA+-Invarianten.
- **Konstitutionelle Autonomie:** Bleibe beim Solo-Coding völlig zeremoniefrei oder aktiviere optional Autopilot v2 unter einer für Agenten unveränderlichen Standard-KI-Verfassung (`Layer 0.5`), deterministischen `$0`-Reflexen und einem globalen `<= 5s`-Kill-Switch.

> **Schlanker Kern als Standard — alle Personas, Teams, komponierbaren Workflows, Panels, Gates und Modell-Routing sind 100 % Opt-in.** Im täglichen Solo- oder Kleinswarm-Coding braucht es null Zusatzaufwand über einfache Git-Karten (`new` → `claim` → `verify` → `release`) hinaus.

[Schnellstart](QUICKSTART.de.md) · [Plattform-Architekturkarte](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [Vergleichsmatrix](../../docs/COMPARISON_MATRIX.md) · [**CLI-Spickzettel**](#cli-spickzettel) · [**FAQ (93 F&A)**](../../docs/FAQ.md) · [**Handbücher (45 Leitfäden)**](../../docs/handbooks/README.md) · [Agenten-Berechtigungen](../../docs/AGENT_PERMISSIONS.md) · [Vokabular](../../docs/VOCABULARY.md) · [Sicherheitsmodell](../../SECURITY.md) · [Verifikation](../../docs/VERIFICATION.md)

![EOS — Epic Operating System](../../docs/images/eos-cover.png)

### Funktioniert mit

- **IDEs & KI-Editoren:** Claude Code · OpenAI Codex · Gemini CLI (inkl. Google Workspace Gemini) · Grok Build (Cursor) · Antigravity · VS Code / GitHub Copilot · Windsurf · Zed · OpenCode · Cline · Roo Code · Goose · Amp
- **Autonome & Remote-Agenten:** OpenHands · Cognition Devin · OpenClaw · Nous Hermes · Headless-Cloud-Runner (`superplane`, GitHub Actions)
- **Offene Protokolle:** MCP (`69` Tools über `readonly`/`owner_readonly`/`inbox_only`/`cos`/`full` + Loopback-HTTP) · Agent Client Protocol (ACP) · OTLP FinOps

### Wie sich EOS mit Software-Fabriken, Agent-Harnesses & Frameworks vergleicht

Gehostete Software-Fabriken führen Agenten auf fremden Servern aus, Agent-Harnesses kapseln eine einzelne Coding-Schleife und SDK-Frameworks verlangen eine eigene Orchestrierungsschicht. **EOS ist die 100 % kostenlose, Local-First- und Git-native Kontrollinstanz, die *alle* KI-Coding-Agenten, die du bereits nutzt (`Claude Code`, `Codex`, `Antigravity`, `Cursor`, `Gemini CLI`, `OpenClaw` u. a.), in deinem eigenen Repository koordiniert, erinnert und verifiziert** — ohne Server, ohne Datenbank und ohne Datenabfluss.

Den vollständigen Vergleich mit gehosteten/selbstgehosteten Software-Fabriken, Agent-Harnesses und Multi-Agenten-Frameworks (plus gemeinsame Nutzung) findest du in der **[EOS Vergleichsmatrix (`docs/COMPARISON_MATRIX.md`)](../../docs/COMPARISON_MATRIX.md)**.

### Repository mit Stern markieren & Releases verfolgen

Wenn EOS deinem Multi-Agenten-Workflow hilft, hinterlasse einen **Stern**, aktiviere **Watch → Custom → Releases** (oder abonniere den [Releases-Atom-Feed](https://github.com/novaspivack/eos/releases.atom)) und tausch dich in den **[GitHub Discussions](https://github.com/novaspivack/eos/discussions)** aus.

> [!TIP]
> **🌐 Einstiegssprachen (8):** 🇺🇸 [English](../../README.md) · 🇨🇳 [简体中文](README.zh-CN.md) · 🇯🇵 [日本語](README.ja.md) · 🇰🇷 [한국어](README.ko.md) · 🇪🇸 [Español](README.es.md) · 🇧🇷 [Português](README.pt-BR.md) · 🇩🇪 **Deutsch** · 🇫🇷 [Français](README.fr.md)
>
> *Diese 8 Seiten sind das mehrsprachige Einstiegsportal für den schnellen Start — die interaktive **EOS-Dashboard-UI** selbst unterstützt **14 Sprachen** (einschließlich Arabisch & Hebräisch RTL) unter **Einstellungen → Sprache**.*
>
> Die [englische Version (`README.md`)](../../README.md) ist die maßgebliche Quelle; Verbesserungen per Pull Request durch Muttersprachler sind herzlich willkommen.

---

## Warum es EOS gibt

Wer echte Software- oder Forschungsprojekte mit KI-Coding-Agenten (**Antigravity, Claude Code, Codex, Grok Build (ehemals Cursor)** oder Multi-Agent-Swarms) entwickelt, stößt schnell auf dieselben Grenzen:

- **Context Rot & Session-Amnesie:** Lange Chats werden kompaktiert oder zurückgesetzt, und Agenten vergessen Architekturentscheidungen, offene Bugs oder warum gestern eine bestimmte Einschränkung galt.
- **Status-Drift:** Pläne liegen in einer Markdown-Datei, Checkboxen in einer anderen und Chat-Zusammenfassungen in einer dritten — bis niemand mehr weiß, was tatsächlich fertig, blockiert oder sicher als Nächstes bearbeitbar ist.
- **Ungeprüfte „Done“-Behauptungen:** Agenten markieren Aufgaben als erledigt, obwohl sich Code später geändert hat oder Tests nie erneut gelaufen sind.
- **Kollisionen zwischen Agenten und Menschen:** Ein Mensch priorisiert eine Aufgabe um oder bearbeitet sie, während ein Swarm-Worker sie aktiv ändert, oder parallele Agenten überschreiben dieselben Dateien.
- **Isolierte Chats & abgeschottete Swarms:** Selbst innerhalb einer einzigen Coding-App — oder über verschiedene Tools und Rechner von Teammitgliedern hinweg — haben getrennte Chats und Swarms keinen nativen Weg, miteinander zu kommunizieren, Dateibesitz auszuhandeln oder sauber zu pausieren, ohne sich gegenseitig in die Quere zu kommen.

EOS ist direkt aus der praktischen Arbeit an rund **15 Millionen Zeilen agentengestütztem Code** in Cursor, Claude Code, Codex und Antigravity entstanden ([Entstehungsgeschichte lesen](#wie-eos-entstanden-ist)). Deine Coding-Modelle und IDEs sind die **Gehirne**; EOS ist das **Git-native Nervensystem**, das sie verbindet — mit gemeinsamem Gedächtnis (`DECISIONS.md`, GraphRAG `eos recall`, `eos rewind` Negative Memory), lokalen `$0`-Reflexen vor dem Aufwecken eines LLMs, Koordination und Signalisierung (`.eos-board/`, atomare Sperren, Pfadreservierungen) sowie Sicherheits-Homöostase (Verfassungsleitplanken, Budget-Pacing, `<= 5s`-Kill-Switch, manipulationssichere Verifikationsquittungen).

### Warum EOS integrierte IDE-Swarms verstärkt

IDE-integrierte Swarms koordinieren bereits Subagenten innerhalb einer einzelnen Chat-Session. EOS ersetzt sie nicht — es liefert das **persistente Gedächtnis, die Sicherheitsleitplanken und die plattformübergreifende Brücke**, die jeder produktive Swarm benötigt:

- **Gedächtnis über Neustarts und Kompaktierung hinweg:** Kartenstatus, Entscheidungen (`DEC-*`), fehlgeschlagene Vorversuche (`eos rewind`) und hybrides Wissen (`eos recall`) überleben jeden Session-Reset.
- **Atomare Dateisperren & kollisionsfreie Worktrees:** Parallele Agenten beanspruchen explizite Dateiumfänge und isolierte Worktrees vor jeder Bearbeitung, sodass stille Überschreibungen verhindert werden.
- **Kryptografische Beweise statt bloßem Vertrauen:** Jede abgeschlossene Arbeit erfordert echte Tests, SHA-256-Befehlsquittungen, Cross-Model-Audits (`Writer != Auditor`) und Lean-4-geprüfte Regeln.
- **Metaswarm-Brücke zwischen verschiedenen IDEs:** Verbinde eine Claude-Code-Session, einen Antigravity-Swarm, die Codex-CLI und die Gemini-CLI im selben Repository über ein einziges geteiltes Board und Protokoll.

[↑ Nach oben](#inhaltsverzeichnis)

---

## Schnellstart (60 Sekunden)

```sh
# 1. In jedem bestehenden Git-Repository installieren (kein npm, kein Node, keine Datenbank nötig)
uvx epic-operating-system init

# 2. Oder direkt aus dem Quellcode installieren
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo

# 3. Lokales Loopback-Dashboard öffnen
python3 eos/epic.py site serve --writable --port 8765
```

> Du suchst die automatisierten 1-Zeilen-Prompts, offizielle IDE-Plugins und sichere Upgrades? Siehe **[Vollständige Einrichtung, Offizielle IDE-Plugins & Sichere Upgrades](#vollständige-einrichtung-offizielle-ide-plugins--sichere-upgrades)** unten oder lies **[QUICKSTART.de.md](QUICKSTART.de.md)**.

[↑ Nach oben](#inhaltsverzeichnis)

---


## Inhaltsverzeichnis

> **Vollständiger Plattform-Architekturbaum (`1.` – `11.3`):** Du suchst eine nummerierte Gesamtübersicht aller EOS-Subsysteme, Integrationen, Guardrails, optionalen Module, Methodiken und Handbücher? Springe direkt zur **[EOS Plattform-Architektur- & Fähigkeitskarte (`docs/PLATFORM_ARCHITECTURE_MAP.md`)](../../docs/PLATFORM_ARCHITECTURE_MAP.md)**.

1. [Einsatzmöglichkeiten von EOS](#einsatzmöglichkeiten-von-eos)
   - [1. Tägliches Coding in einer einzelnen IDE](#1-tägliches-coding-in-einer-einzelnen-ide)
   - [2. Tägliches Coding über mehrere IDEs gleichzeitig](#2-tägliches-coding-über-mehrere-ides-gleichzeitig)
   - [3. Metaswarms (Swarms aus Swarms über Chats, IDEs & Rechner hinweg)](#3-metaswarms-swarms-aus-swarms-über-chats-ides--rechner-hinweg)
   - [4. Optionaler intelligenter konstitutioneller Autopilot](#4-optionaler-intelligenter-konstitutioneller-autopilot)
   - [5. Domänen-Fabriken & spezialisierte Anwendungsfälle](#5-domänen-fabriken--spezialisierte-anwendungsfälle)
2. [Neu in `v1.10.0`](#neu-in-v1100)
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
14. [Wie EOS entstanden ist](#wie-eos-entstanden-ist)
15. [Mitwirken, Sicherheit & Multi-Agent-Credits](#mitwirken-sicherheit--multi-agent-credits)
16. [Lizenz](#lizenz)

---

## Einsatzmöglichkeiten von EOS

Starte auf der Stufe, die zu deiner heutigen Arbeit passt — jede Stufe nutzt darunter denselben einfachen Git-Dateizustand, ganz ohne Zusatzaufwand beim Solo-Arbeiten.

### 1. Tägliches Coding in einer einzelnen IDE

Selbst mit einer einzelnen Entwicklerin oder einem Entwickler und einer einzigen IDE (**Antigravity, Claude Code, Codex oder Cursor**) ersetzt EOS fragiles Chat-Gedächtnis durch spezifikationsgetriebene Karten, atomare Claims, verknüpfte Git-Worktrees und `eos rewind` Negative Memory. Wenn deine Codebasis wächst, sammeln sich Architekturentscheidungen, frühere Fixes (`eos recall`) und Verifikationsquittungen in Git an, statt bei Chat-Kompaktierung zu verdampfen — und wenn du zwei oder drei parallele Chats in derselben IDE öffnest, sperrt EOS deklarierte `owns_paths`, sodass parallele Sessions niemals gegenseitig Dateien überschreiben ([Benutzerhandbuch](../../docs/USER_GUIDE.md) · [Handbuch für Worktrees & `eos rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md)).

### 2. Tägliches Coding über mehrere IDEs gleichzeitig

Betreibe **Antigravity, Claude Code, Codex und Cursor** Seite an Seite im selben Repository auf einem einzigen Rechner — ohne Einladungen und ohne Server. Jede Session übernimmt ihre eigene Karte mit `owns_paths`-Sperren, koordiniert Verträge über das lokale Cross-Session-Board (`.eos-board/`), bleibt vor Fork-Kollisionen geschützt (`ForkedSessionError`) und zeigt Live-Fortschritt im lokalen Loopback-Dashboard ([Handbuch für lokale Metaswarms](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).

### 3. Metaswarms (Swarms aus Swarms über Chats, IDEs & Rechner hinweg)

Ein **Metaswarm** koordiniert mehrere unabhängige Swarms über getrennte IDE-Chats, CLI-Sessions, Laptops von Teammitgliedern oder Cloud-Worker-Container hinweg als ein stimmiges Team. Integrierte **Swarm-Chaining-Sentinels** lassen mehrwellige Nachtläufe sauber warten, bis vorgelagerte Commits CI bestehen, während der optionale **Program Orchestrator** (`--role program-lead`) und der **Master Orchestrator** Multi-Worktree-Ausführung überwachen. Für externe Beitragende und Multi-Device-Sync erzwingt EOS Out-of-Repo-Supply-Chain-Prüfung (`~/.eos/bin/eos verify-repo`), gehärtete OCI-Sandboxes und Zero-PII-Portale (**Community Team Swarm**).

Zwei unabhängige Antigravity-`/swarm`-Sessions (`S4-01` und `S4-02`) wurden ohne jede Erwähnung des Message-Boards in ihren Prompts gestartet — beide entdeckten sich über `AGENTS.md`, sperrten ihre Dateibereiche, handelten ihren gemeinsamen Vertrag über 5 verschachtelte Nachrichten aus, bestanden 107/107 kombinierte Tests und landeten saubere sequenzielle Commits:

![Live-Metaswarm-Aushandlung im EOS-Dashboard](../../docs/images/metaswarm-live-negotiation.jpg)

### 4. Optionaler intelligenter konstitutioneller Autopilot

Einfache Headless-Schleifen verbrennen blind Token und vertrauen auf Exit-Code `0`. Der optionale **Autopilot v2** (`--with-module autopilot`) kombiniert begrenzte `eos dispatch`-Ausführung mit einer für Agenten unveränderlichen **Standard-EOS-KI-Verfassung (`Layer 0.5`)**, **8 feinjustierbaren Autonomie-Reglern** im **3-Optionen-Policy-Studio** (von streng eingeschränkt bis kreativ zielsuchend), **deterministischen `$0`-Reflexen**, einem **globalen `<= 5s`-Kill-Switch** und **Causal Decision Rollback**, das bei menschlichen Commits stoppt und Diamant-Abhängigkeiten bewahrt ([Handbuch zum autonomen Projektlebenszyklus](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md) · [Handbuch für Autopilot, Reflexe, Skills & ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)).

> [!TIP]
> **Intelligentes 3-Stufen-Modell-Routing (Dauerläufe schnell & bezahlbar halten):** Immer deine Wahl — um unbeaufsichtigte Autopilot-Läufe schnell und kosteneffizient zu halten, ohne auf Architektur- oder Review-Qualität zu verzichten:
> 1. **Deterministische `$0`-Schicht:** Nutze `eos reflex` und `wake_on:`-Trigger für Polling, Posteingangsfilterung und Ereignis-Triage (`$0` LLM-Token).
> 2. **Lokale oder kostenoptimierte gehostete Modelle für Dauerläufe:** Erwäge, lange unbeaufsichtigte Autopilot-Schleifen auf lokal gehostete Modelle (**Ollama**, **LM Studio**, **vLLM**) oder kostenoptimierte gehostete Modelle (**DeepSeek**, **OpenRouter** Flash/mini) statt teurer Frontier-Modelle zu routen.
> 3. **Frontier-Modelle für wirkungsvolle Entscheidungen:** Reserviere Frontier-Modelle für Architektur (`/eos-design`), komplexes dateiübergreifendes Debugging und unabhängige Cross-Model-`@verifier`-Audits (`Writer != Auditor`).

### 5. Domänen-Fabriken & spezialisierte Anwendungsfälle

Da der EOS-Kern aus einfachen Git-nativen Karten, Streams und mechanischen Prüftoren besteht, betreibt dieselbe Engine über optionale Zero-Dependency-Module und Blueprints spezialisierte Workflows:

- **Software-Fabrik:** Verwandle quarantänisierte `#1 Inbox`-Eingänge (`eos intake`, E-Mail-Bridges, Turnstile-Formulare, Jira/Linear/GitHub-Sync) in geprüfte, getestete PRs mit `Verified by EOS`-Proof-Packets und Merge Confidence ([Handbuch für Inbox & E-Mail-Bridge](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) · [Handbuch für PR Proof Packets](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md)).
- **Knowledge Factory:** Verwandle verteiltes Team-Know-how in Git-versionierte `KFL`/`DEC`-Wissenskarten (*Skills*, *Domain Knowledge*, *Data Access*), verknüpft mit dem Code und den Entscheidungen, die sie regeln, durchsuchbar per `O(N)`-GraphRAG `eos recall`. **EOS löscht, bereinigt oder lässt Wissen niemals stillschweigend ablaufen** — Ablaufdaten (`valid_until`, `ttl_days`) sind rein zerstörungsfreie Erinnerungen zur Überprüfung veralteter Dokumentation ([Handbuch für Git-native Knowledge Factory](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md)).
- **Theoretische Forschung:** Verfolge Hypothesen, Herleitungen, Widerlegungen und `stale_premise`-Hinweise über Mathematik-, Physik- und Forschungsprogramme hinweg ([Handbuch für Forschung & Theorie](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md)).
- **Lean-4-Beweis-Swarm:** Koordiniere 5–100+ parallele Agenten beim Beweisen von Lean-4-Theoremen gegen eingefrorene Definitionen und disjunkte Blatt-Beweisdateien mit automatischer `#print axioms`-Prüfung ([Handbuch für Lean-4-Beweis-Swarms](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)).
- **CRM & Business Operations:** Verwalte Partner-/Investoren-Pipelines, Outreach-Kadenzen und Watchlists in per `.gitignore` ausgeschlossenen privaten Streams mit harten PII-Commit-Sperren — klar getrennt von DevOps/SRE ([Handbuch für CRM & Business Operations](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md)).
- **AutoResearch / Eval-Ratchet:** Führe mechanisch-orakelbasierte Optimierungsschleifen im Karpathy-Stil (`greedy` oder Top-$k$-`beam`) mit gesperrten Evaluationsskripten und Append-only-Leaderboards aus ([Handbuch für Experimente & AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).
- **Master Orchestrator / Chief of Staff & Autonome Bot-Flotte:** Verbinde OpenClaw, Claude Desktop/Cowork, Antigravity, Cursor oder Gemini CLI über Least-Privilege-MCP (`69` Tools, `5` Profile) zur Überwachung von Multi-Repo-Engineering und Unternehmens-Bot-Flotten ([Chief-of-Staff-MCP-Handbuch](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Handbuch für autonome Bot-Flotten](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)).
- **SRE & Incident Operations:** Führe strikt schreibgeschützte Multi-Plane-Health-Sweeps aus, isoliere Anomalien in `INC-*`/`BUG-*`-Karten und schließe schuldfreie Postmortem-Schleifen ([Handbuch für SRE & Incident Operations](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md)).
- **Demo-Projekt & Collision Lab:** Erkunde die gebündelte 16-Epic-Demo oder teste lokale Multi-IDE-Koordination in 30 Sekunden unter Last ([Handbuch für Demo-Projekt & Collision Lab](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)).

[↑ Nach oben](#inhaltsverzeichnis)

---

## Neu in `v1.10.0`

**`v1.10.0`: Benannte Agenten-Teams & `12` Spezialisten-Personas, komponierbare & beschränkt-rekursive Workflows (`/eos-flow`), hybride dialektische Panels (`/eos-panel`), Autopilot-Routing & Consult, Offline-Backlog-Hygiene & Batch-Ops, Breakthrough Discovery, Modell-Routing (`eos models`), Stream-Governance, Remote-CAS-Leases & Opt-in-Plan-/QA-Gates** *(aus `v1.9.4` befördert; [`CHANGELOG.md#1100--2026-12-11`](../../CHANGELOG.md#1100--2026-12-11) · [Workflows, Teams, Personas & Panels](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md) · [Quality Gates, Remote-Leases & Fork-Modus](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md) · [Breakthrough Discovery](../../docs/handbooks/BREAKTHROUGH_DISCOVERY_HANDBOOK.md) · [Modell-Routing](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md) · [Handbuch-Index](../../docs/handbooks/README.md))*:

> **Schlanker Kern als Standard — alle Personas, Teams, komponierbaren Workflows, Panels, Gates und Modell-Routing sind 100 % Opt-in.**

- **Benannte Agenten-Teams (`4` Teams), `12` Spezialisten-Personas & Produkt-On-Ramp:** Aktiviere optional `12` Spezialisten-Personas (`epic.py personas catalog|enable`, neu dabei `domain_expert`, `program_manager`, `scientist`, komponierbarer `researcher` mit `research_access` sowie `breakthrough_strategist`) mit gehärteter Nur-Lese-Eindämmung, plus `4` wiederverwendbare **benannte Agenten-Teams** (`core_delivery`, `product_discovery`, `program_governance`, `research_lab` über `epic.py teams list|show|enable`) mit erstklassiger Unterstützung für `human` / `human:<handle>` als Mitglieder oder Leads, den bedingten Workflow `product-onramp` mit begrenzten automatischen `docs/REPO_MAP.md`-Briefs, Autopilot-Routing für Personas/Modelle/kognitive Methodiken (`autopilot.cognitive_methodologies`) + `awaiting:`-Human-Gate-Sicherheit, schleifensicheres Consult-Before-Reject (`--kind consult`), optionale Gherkin-Akzeptanzkriterien (`Given/When/Then`) und Opt-in-`docs_sync`-Prüfungen für lebendige Dokumentation ([Handbuch für Workflows, Teams, Personas & Panels](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)).
- **Komponierbare & beschränkt-rekursive Workflows (`3` Starter-Workflows, `epic.py workflow`, `/eos-flow`), `epic.py methodology` & `epic.py loop evaluate`:** Verkette Ziele, benannte Teams, Panels, Blueprints und begrenzte `loop:`-Blöcke (`max_depth <= 6`, `<= 40` Karten, `max_iterations <= 10`) über `3` Starter-Workflows (`research-to-spec`, `full-sdlc-delivery`, `iterative-refinement-loop`) neben `18` Schleifen-Blueprints, `25` Kartenvorlagen, `9` Mandatsvorlagen und `$0` `epic.py methodology list|recommend`.
- **Hybride dialektische Panels (`epic.py panel`, `/eos-panel`), `PreToolUse`-Karten-Guard, Stream-Anreicherung, Backlog-Hygiene & Batch-Ops:** Berufe `3–10` moderierte Runden mit `>= 3` Mitgliedern (`Standard 5`) samt Katalog-Personas, Ad-hoc-Perspektiven und **aktiven menschlichen Teilnehmerplätzen** (`human_role`, `turn_mode`) über `epic.py panel formats|plan|apply` oder `/eos-panel` neben `breakthrough-discovery` (`8` komplementäre Strategien in [Breakthrough Discovery](../../docs/handbooks/BREAKTHROUGH_DISCOVERY_HANDBOOK.md)); kombiniere einen reinen Stdlib-`PreToolUse`-Guard für Kartenerstellung mit idempotenter Stream-Anreicherung (`stream_settings.<stream>.enrichment`) + `$0` `--auto-link`, `$0` `backlog hygiene` (`PRIV-06`-sicher) und standardmäßig per Dry-Run ausgeführten `bulk`-Kartenaktualisierungen.
- **Optionaler Pro-Aufgabe-Modell-Router & OpenRouter (`eos models`):** Belässt den EOS-Kern standardmäßig bei `$0` offline und ermöglicht zugleich die Bindung von `7` Aufgabenbereichen über `12` Provider-Presets (Ollama, LM Studio, OpenRouter, OpenAI, Anthropic, Gemini, DeepSeek, xAI, Groq, Mistral, benutzerdefinierte OpenAI-kompatible Endpunkte) ausschließlich per Umgebungsvariablennamen (`0o600` `.eos-local/models.json`), geordnete Fallback-Ketten mit Anti-Eskalations-Kostenbremse, OpenRouter-bewusste Cross-Model-Vendor-Verifikation sowie harte tägliche USD-Obergrenzen mit sauberem Rückfall in den `$0`-Lokalmodus ([Modell-Routing & API-Keys](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md)).
- **Stream-bezogener Skeptic, eigene Karten-ID-Präfixe & umkehrbares Schnelllöschen:** Ergänzt `card_id_prefix` und Qualitätsprüfungs-Einstellungen pro Stream (**Einstellungen → Streams**), hält code-besitzende Karten unüberschreibbar und beseitigt Fehlalarme auf laufenden Nicht-Code-Streams, erzwingt dreistufige `--override-skeptic`-Gates (Worker/MCP bedingungslos abgelehnt) und ergänzt ein 10-Sekunden-**Rückgängig** für Papierkorb/Archiv samt Schutz vor Agenten-Löschung.
- **Opt-in-Kataloge für externe Skills, `.claude/agents`-Importer & `$0`-Wake-on-Release:** Führt menschlich freigegebene, SHA-gepinnte `skills.trusted_catalogs` mit verpflichtender OSI-Lizenzprüfung und `EXTPROP-*`-Prüfung unter **Prüfung → Governance**, Zero-Trust-`eos personas import` für `.claude/agents/*.md`, `evaluator-optimizer` (`18` Blueprints, `25` Vorlagen), `$0`-Wakeups über `eos wait-card` / `--wake-on-release` sowie standardisierte dreistufige `push_policy` (Standard `no_push` + Linter `RL-10`) ein.
- **MCP `2025-06-18` (`69` Tools), `16` Slash-Befehle / `17` Skills, `63` Lean-4-Module (`550` öffentliche Theoreme), `10` TLA+-Modelle & `2,379` UI-Schlüssel × `14` Sprachen:** Erweitert MCP um `eos_models_status`, `eos_skills_catalog_search`, `eos_skills_propose_external`, `eos_backlog_hygiene`, `eos_bulk_preview`, `eos_bulk_apply`, `eos_personas_catalog`, `eos_teams_list`, `eos_workflows_list`, `eos_workflow_plan` und `eos_workflow_apply` (`33/33/1/67/69` über `5` Profile + `8` `eos://`-Ressourcen), vollständige `openWorldHint`-/`structuredContent`-Metadaten, Multi-MCP-Kompositionswarnungen, `16` Slash-Befehle / `17` AGPL-3.0-Skills (inkl. `/eos-panel` und `/eos-flow`), `63` Lean-4-Module (`#59`–`#63`) sowie `10` TLA+-Modelle (`20` Configs).
- **Remote-Git-CAS-Leases, Approved-Base-PR-Proofs, signierte Build-Provenance & Contributor-Fork-Modus:** Ergänzt optionale rechnerübergreifende Git-CAS-Leases (`eos lease`), monotone Approved-Base-PR-Proof-Prüfung (sodass Branch-Änderungen keine Basis-Gates abschwächen können), SLSA-Build-Provenance-Attestierungen (`gh attestation verify`) bei PyPI-Releases, schlüsselfertiges `epic.py gh work-issue` und sichere Koordination externer Contributor-Forks (`examples/ci/eos-fork-coordinator.yml`) ([Handbuch für Quality Gates, Remote-Leases & Fork-Modus](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md)).
- **Opt-in-Plan-/QA-/Compliance-/Human-Review-Gates, Reviewer-Sandbox, `$0`-Digest & Dependency-Hygiene:** Belässt `plan_gate` und `qa_gate` global standardmäßig zu `100%` AUS und ermöglicht zugleich monotones Opt-in pro Spec/Karte (`eos plan-gate`, `eos qa-gate`), gebunden an Spec-, Playbook-, Harness-, Methodik- und `HEAD`-Digests mit rein menschlicher Standard-Freigabe `human_review` (`mandated_agent` opt-in), ergänzt eine schreibgeschützte Reviewer-Sandbox ohne Netzwerkzugriff (`eos sandbox reviewer`), standardisierte Gate-Exit-Codes (`3/4/5`), wöchentliche `$0`-Offline-Maintainer-Digests (`eos digest`), schreibgeschützte `related_repos`-Kataloge sowie Offline-first-Abhängigkeits- und Opt-in-OSV-Supply-Chain-Prüfungen (`eos deps check`).

### Aktuelle Releases (`v1.9.1`–`v1.9.3`)

- **`v1.9.3`:** Haltungsbewusster defensiver Datenschutz (`public`/`private_may_publish`/`private_team`/`local_only`), Offline-5-Ebenen-`eos audit-public`, `< 3s`-Fast-Path-Carding + reines Stdlib-`eos_yaml_fallback.py`, Context-Budget-CI-Ratchet und 14-sprachige Datenschutz-Einstellungs-UI ([`CHANGELOG.md#193--2026-12-10`](../../CHANGELOG.md#193--2026-12-10)).
- **`v1.9.2`:** Feinschliff an Release-Notes/CI, Härtung von Datenschutz-Schnittstellen, Durchbruch-Positionierungs-Überarbeitung, standardisierte 5-Teile-Handbucharchitektur und Leitfaden für intelligentes 3-Stufen-Modell-Routing ([`CHANGELOG.md#192--2026-12-10`](../../CHANGELOG.md#192--2026-12-10)).
- **`v1.9.1`:** `eos guard` + `/freeze`, Always-On-Auto-Sentinels, plattformübergreifendes `eos service`, Cloudflare-Turnstile-Web-Aufnahme, `4` neue LLM-Presets, `2×+`-Speedup in `streams.py` und erweitertes `12`-Szenarien-Sim-Lab ([`CHANGELOG.md#191--2026-12-10`](../../CHANGELOG.md#191--2026-12-10)).

<details>
<summary><b>Neu in `v1.9.3`, `v1.9.2`, `v1.9.1`, `v1.9.0` und früheren Releases</b></summary>

- **`v1.9.3` — Haltungsbewusster Datenschutz, 5-Ebenen-Audit `eos audit-public`, `< 3s`-Fast-Path-Carding & Context-Budget-CI-Ratchet ([`CHANGELOG.md#193--2026-12-10`](../../CHANGELOG.md#193--2026-12-10) · [Sicherheitsmodell](../../SECURITY.md)):** Vier Repository-Haltungen (`public`, `private_may_publish`, `private_team`, `local_only`), Out-of-Band-Human-Pins, rein menschliche TOCTOU-Ausnahmen (`VisibilityExceptionGateMatrix.lean`), einseitige `PRIV-06`-Aufteilungen (`Private -> Public`), Offline-5-Ebenen-`eos audit-public`, `< 3s` `eos new --private --auto-id` mit reinem Stdlib-YAML-Fallback, Always-on-Context-Budget-CI-Ratchets und `58` Lean-4-Module / `480` öffentliche Theoreme.

- **`v1.9.2` — Redaktionelle & Positionierungs-Überarbeitung, Standard-5-Teile-Handbucharchitektur für alle 41 Leitfäden & Leitfaden für intelligentes Modell-Routing ([`CHANGELOG.md#192--2026-12-10`](../../CHANGELOG.md#192--2026-12-10) · [Dokumentations-Styleguide](../../docs/DOCS_STYLE_GUIDE.md)):** Durchbruch-Positionierung als **agentisches Nervensystem** & **„Supercharger, nicht redundant“**, Inhaltsverzeichnis nach oben gerückt, 5 verständliche *Einsatzmöglichkeiten von EOS*, Live-Beweis mit 2 Swarms, einheitliche 5-Teile-Architektur über alle `41` Handbücher, Klarheit zu zerstörungsfreien Knowledge-Factory-TTLs, Abgrenzung von `CRM & Business Operations`, Empfehlung für intelligentes 3-Stufen-Modell-Routing und 14-Dateien-SHA-256-Sync in `docs/i18n/`.

- **Sicherheits- & Kontroll-Härtung (`v1.9.1`, [`v1.9.1`](../../CHANGELOG.md#191--2026-12-10)):** Destructive-Command-Guard (`eos guard`), `/freeze`, Lean-4-Modul #57 (`DestructiveGuardGateMatrix.lean`), `garrytan/gstack`-Interop, Always-On-Auto-Sentinels, plattformübergreifendes `eos service` (`launchd`/`systemd --user`/Task Scheduler), Cloudflare-Turnstile-Kontaktformular für `#1 Inbox`, DeepSeek/xAI/Groq/Mistral-Presets (`local` + `11` Presets) und `60` MCP-Tools.
- **Autonomer Projektlebenszyklus, Standard-KI-Verfassung (`Layer 0.5`), 2-Stufen-Support (`support@epicos.dev`) & Git-native Knowledge Factory (`v1.9.0`, [`v1.9.0`](../../CHANGELOG.md#190--2026-12-09)):** Non-Autopilot-Zero-Tax-Standard, agenten-unveränderliche 5-Artikel-KI-Verfassung (`Layer 0.5`), 3-Optionen-Policy-Studio (`9` Vorlagen, `8` Regler, Shadow Mode), Autopilot v2 (`3A–3D`), kausales Entscheidungs-Rollback, 2-Stufen-Support (`support@epicos.dev`) + Loopback-HTTP-MCP (`owner_readonly`), Git-native Knowledge Factory (`KFL`/`DEC`), `O(N)`-GraphRAG `eos recall`, Cross-Repo-Links, `wait-human`, reversibles Archiv/Papierkorb, `DOC-19` und `/eos-govern` ([Handbuch zum autonomen Projektlebenszyklus](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md) · [Handbuch für Community & Support](../../docs/handbooks/COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md) · [Knowledge-Factory-Handbuch](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md)).
- **Inbox-to-Ship KI-Fabrik, Dual-E-Mail-Bridge, `/eos-design`, Merge Confidence & `DOC-18` (`v1.8.0`, [`v1.8.0`](../../CHANGELOG.md#180--2026-12-09)):** Quarantäne-Spur (`eos intake`) + blindes `inbox_only`-MCP + Dual-E-Mail-Bridge, `eos doctor --fix-stale-locks` (`DOC-18` + `EOSStaleLockRace.tla`), `rel init-playbook`/`gate-check`, `/eos-design`, `eos_factory.yaml` und `gemini-cli`-Preset.
- **Autonomous Factory Layer `v1.7.0` (`eos dispatch`, `eos reflex`, `eos kill-switch`, `eos acp serve`, `eos skills`) ([`v1.7.0`](../../CHANGELOG.md#170--2026-12-09) · [Handbuch für Autopilot, Reflexe & ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)):** Optionales Modul `autopilot` mit Budget-Caps und `<= 5s`-Kill-Switch, `$0.00`-Reflexbaum, Stdio-ACP-Interoperabilität, SHA-256-Skills, `DOC-17`, `$0`-Sim-Lab `6/6` und SuperPlane-Rezept.
- **Hybride Memory-Abfrage (`eos recall`), `wake_on:`-Trigger + `DOC-16`, `eos bakeoff`, Live-`#epic`-Räume, OTLP-FinOps & `$0` Sim-Lab ([`v1.6.0`](../../CHANGELOG.md#160--2026-12-09)):** Reine Stdlib-Hybridsuche (BM25 + Symbole + Aktualität + semantische Embeddings) und MCP-Tool `eos_recall_related`; deklarative Zero-Polling-`wake_on:`-Trigger; Rollen-Stack-Benchmarks (`eos bakeoff compare`) + Holdout-Verifikation (`verify --holdout`) + typisierte Personas; Live-`#epic`-Factory-Räume + `eos top --portfolio` + lokaler OTLP-Listener (`usage otlp-listen`) + Devin-ACUs; `$0`-Sim-Lab `eos sim-lab` und `--client`-Presets für Zed, Goose & Amp ([Handbuch für Recall, Trigger & Bake-offs](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md)).
- **Vollständiges Sicherheitsaudit, Cross-Seam-Datenschutz-Härtung & Korrektheit ([`v1.5.2`](../../CHANGELOG.md#152--2026-12-09)):** Schließt über 35 Cross-Seam-Befunde, verifiziert auf `0 P0, 0 P1, 0 P2` über 8 unabhängige Kaltprüfungen — vereinheitlicht `exclude_private`-Parität über MCP-Tools/Ressourcen, Dashboard-HTTP/Chronologie/Archive und Bridges, härtet Multi-User-Peer-Fencing, schreibgeschützte `.eos-local`-DevContainer-Mounts, groß-/kleinschreibungsunabhängige/Wildcard-Schutzpfade, 1-Commit-`Owned Files SHA-256`-Ausnahmen, Multi-Epic-Skeptic-Orchestrierung, nicht-mutierende Board-Reader, `doctor --no-global --strict`, Dashboard-Cache/RTL-Verhalten und FinOps-Cache-Write-Preise ([Sicherheitsmodell](../../SECURITY.md) · [Verifikation](../../docs/VERIFICATION.md)).
- **Universelle `Verified by EOS`-Badges für direkte Pushes, GitHub-Releases & `README.md` ([`v1.5.1`](../../CHANGELOG.md#151--2026-12-09)):** Das 5-zeilige Proof Gate prüft jetzt neben Pull Requests auch direkte Pushes auf `main` (veröffentlicht vollständige Proof Packets in der Actions-Job-Zusammenfassung und schlägt bei Drift oder nicht verknüpften Commits fail-closed fehl), versieht jedes automatisierte GitHub-Release mit einem `Verified by EOS`-Badge und gibt bei `eos init` offline ein kopierfertiges Live-`README.md`-Badge aus ([PR Proof Packets & Vertrauens-Handbuch](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md)).
- **Native Git-Worktrees & IDE-Auto-Erkennung ([`v1.5.0`](../../CHANGELOG.md#150--2026-12-09)):** Übernimm Karten in isolierte Geschwister-Worktrees (`epic.py claim --worktree`, `epic.py worktree`), erkenne von **Antigravity, Claude Code, Cursor und Devin** erstellte Worktrees automatisch, halte `_eos/` im primären Checkout vereint (`--git-common-dir`), verifiziere Squash-Merges sicher und führe zerstörungsfreies `worktree gc` aus ([Handbuch für Worktrees & `eos rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md)).
- **Time-Travel-Rollback & Negative Memory (`eos rewind`) ([`v1.5.0`](../../CHANGELOG.md#150--2026-12-09)):** Archiviere Dirty-Patches und fehlgeschlagene Testquittungen, bevor fehlgeschlagene Versuche auf ihren Pre-Claim-Snapshot zurückgesetzt werden — dabei bleiben zuvor vorhandene ungetrackte Dateien erhalten und ein geheimnissicherer Eintrag `## Prior Attempt Summary (Do Not Repeat)` wird angehängt, damit der nächste Agent denselben Fehler nie wiederholt.
- **Live-Terminal-Control-Room (`eos top`) & empirisches FinOps ([`v1.5.0`](../../CHANGELOG.md#150--2026-12-09)):** Überwache aktive Swarms und Worktrees in einem reinen Stdlib-Terminal-Cockpit (`eos top`), importiere optional lokale Claude-Code-/Codex-Logs (`eos usage ingest`), überschreibe Preise oder Abo-/Lokalmodi und vergleiche Modelle nach **Kosten pro verifizierter Karte** und **Nacharbeits-Verschwendung** ([Handbuch für Terminal Control Room & FinOps](../../docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md)).
- **12 native `/eos*`-Slash-Befehle, Opt-in-Signaturprüfung für Commits, Dashboard-Power-Fleet-UX & frühere Handbücher ([`v1.5.0`](../../CHANGELOG.md#150--2026-12-09)):** Ergänzt ein **natives `/eos*`-Slash-Befehlspaket mit 12 Befehlen** (`/eos`, `/eos-status`, `/eos-next`, `/eos-card`, `/eos-bug`, `/eos-ship`, `/eos-rewind`, `/eos-top`, `/eos-plan`, `/eos-crucible`, `/eos-audit`, `/eos-harden`) für Antigravity, Claude Code, Cursor und OpenCode, optionale GPG-/SSH-Commit-Verifikation (`require_signed_commits`), reine Zähl-Diffstats, Dashboard-Ansichten für Worktree-Gesundheit, Rewind-Zeitleiste und FinOps-Leaderboard, Upgrade-/Reload-Banner, automatisierte GitHub Releases + schwebendes `@v1`-Tag und die Power-/Trust-Handbücher ([Power-Workflows-Handbuch](../../docs/handbooks/POWER_WORKFLOWS_HANDBOOK.md) · [Handbuch für PR Proof Packets & Trust](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md) · [Handbuch für Cross-Model-Verifikation & Skeptic](../../docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md)).
- **PR Proof Packets, `eos init`, `eos replay`, Cross-Model-Gate & Welle-1-Clients ([`v1.4.0`](../../CHANGELOG.md#140--2026-12-09)):** Verifiziere PRs lokal oder mit einer 5-zeiligen GitHub Action (`actions/eos-proof-check`), starte in 10 Sekunden (`uvx epic-operating-system init`), exportiere Build-Filme ohne CDN (`eos replay`), aktiviere optional `Writer != Auditor`-Verifikation und verbinde OpenCode, Cline, Roo Code, OpenHands sowie Sentry-/Datadog-/CI-Log-Aufnahme ([Handbuch für PR Proof Packets & Trust](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md) · [Handbuch für Cross-Model-Verifikation & Skeptic](../../docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md)).
- **Datenschutz-Leitplanken, Dirty-Worktree-Diffs, Cognition Devin & Karten-Hochstufung ([`v1.3.2`](../../CHANGELOG.md#132--2026-12-08)):** Erzwinge per `.gitignore` ausgeschlossene private Streams und Pre-Commit-Hooks (`epic.py check-privacy`), prüfe um Secrets bereinigte Diffs zurückgeholter Worktrees lokal (`epic.py diff`), verbinde Cognition Devin (`--client devin`) und stufe zurückgestellte Ideen atomar hoch (`epic.py promote`).
- **Offizielles PyPI-Paket & Multi-Marketplace-Bereitschaft ([`v1.3.1`](../../CHANGELOG.md#131--2026-12-08)):** Installiere die eigenständigen CLIs `eos` und `eos-mcp` überall mit `pip install epic-operating-system`, dazu geprüfte Manifeste für die **Offizielle MCP Registry** (`registryType: "pypi"`), **Portable Agent Plugins v1.0.0** (`plugins/agent-plugin/` für **Nous Research Hermes Agent**) und strikte **Antigravity Marketplace**-Konformität ([Handbuch für IDE-Plugins & GitHub-Bridge](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)).
- **Tracker-/CRM-Bridge, Fork-Sicherheit & Retry-Loop-Stall-Erkennung ([`v1.3.0`](../../CHANGELOG.md#130--2026-12-08)):** Synchronisiere gefilterte aktive Ausschnitte aus Jira, Linear, Trello, Notion, Salesforce/HubSpot und benutzerdefinierten JSON-Trackern (`epic.py sync`), zäune geforkte `/fork`-Sessions ein (`ForkedSessionError`), fange hängende Tool-Retry-Schleifen ab (`reclaim.retry_loop_threshold`) und pushe Live-Direktiven des Antigravity-Boards automatisch ([Tracker- & CRM-Bridge-Handbuch](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md) · [Handbuch für lokale Metaswarms](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
- **8-Sprachen-Einstiegsdokumentation, 14-Sprachen-RTL-Dashboard & Ökosystem-Bridges ([`v1.0.0`](../../CHANGELOG.md#100--2026-12-06)–[`v1.2.1`](../../CHANGELOG.md#121--2026-12-08)):** Lies `README.md` und `QUICKSTART.md` in **8 Sprachen**, schalte das Dashboard zwischen **14 Sprachen** um (mit Arabisch/Hebräisch-RTL und Multi-Monitor-Pop-out-Tabs), konfiguriere signierte Webhooks (`epic.py notify`) sowie `--with-module github_bridge` und verlasse dich auf SHA-256-Nachweisfixierung + `epic.py verify`-Quittungen.

Vollständige technische Details, CLI-Flags und Release-Historie: **[CHANGELOG.md](../../CHANGELOG.md)** · **[Aktuelles Release](https://github.com/novaspivack/eos/releases/latest)**

</details>

[↑ Nach oben](#inhaltsverzeichnis)

---

## Vollständige Einrichtung, Offizielle IDE-Plugins & Sichere Upgrades

> Du möchtest die vollständige Schritt-für-Schritt-Anleitung? Siehe **[QUICKSTART.de.md](QUICKSTART.de.md)** oder den **[Installationsleitfaden](../../docs/INSTALLATION.md)**.

### Voraussetzungen

- **Git (erforderlich):** EOS wurde speziell für Git-Repositories entwickelt — Git liefert den unveränderlichen Prüfpfad für Entscheidungen, Rollback-Sicherheit, `.gitignore`-Isolation für lokale/private Zustände sowie geräteübergreifende Koordination.
- **Python 3.10+** und `PyYAML` unter macOS oder Linux.

### Option A: Automatisierte Einrichtung mit deinem Coding-Agenten (Empfohlen — 1 Prompt)

Wähle dein Komfortniveau — vom **risikofreien Probelauf** auf einer isolierten Kopie deines Repos bis hin zur vollständigen Einrichtung in einem **neuen** oder **bestehenden** Repository. Öffne **einen beliebigen** Coding-Agenten (**Antigravity, Claude Code, Codex, Grok Build (ehemals Cursor), Windsurf oder Gemini CLI**) in deinem Git-Repository und füge eine Zeile ein:

- **Du möchtest EOS zuerst an deinem eigenen Repo ausprobieren? (100 % reversibler Probelauf)** — Klont dein Repo in einen isolierten Geschwisterordner (`../<repo>-eos-trial`), bindet die vollständige `eos/`-Laufzeitumgebung und repo-lokale Agentenregeln in dieser Testkopie ein, startet das Live-Dashboard auf *deiner* Codebasis und **berührt niemals dein echtes Repo, deinen `main`-Branch oder globale IDE-Dateien** (vollständiges Playbook: **[DRY_RUN_PROMPT.md](../../instructions/DRY_RUN_PROMPT.md)**):

```markdown
Do a zero-risk, reversible EOS dry run on this repo by reading and following https://raw.githubusercontent.com/novaspivack/eos/main/instructions/DRY_RUN_PROMPT.md (or `instructions/DRY_RUN_PROMPT.md` in my local EOS checkout).
```

- **Bereit für die Installation in deinem Repo (neues oder bestehendes Repo oder Upgrade)?** — Liest die EOS-Dokumentation, prüft Regelkonflikte (`check-rules` / `doctor`), bittet vor jeder Änderung um deine Freigabe, umschließt angehängte Agentenregeln mit reversiblen `<!-- eos:start --> ... <!-- eos:end -->`-Markierungen (saubere Single-Commit-Installation), verifiziert alles, gibt deinen Dashboard-Befehl aus und schließt mit einem interaktiven 5-Optionen-Menü für die nächsten Schritte ab (vollständiges Playbook: **[GET_STARTED_PROMPT.md](../../instructions/GET_STARTED_PROMPT.md)**):

```markdown
Set up this repo to use EOS by reading and following https://raw.githubusercontent.com/novaspivack/eos/main/instructions/GET_STARTED_PROMPT.md (or `instructions/GET_STARTED_PROMPT.md` in my local EOS checkout).
```

> Du möchtest einfach nur einen kurzen Blick auf EOS werfen, ohne dein eigenes Repo anzufassen? Springe unten direkt zu **[EOS direkt in diesem Checkout testen (Demo Project)](#eos-direkt-in-diesem-checkout-testen-demo-project)**.

### Option B: Manuelle Einrichtung (Schritt-für-Schritt-CLI)

#### 1. EOS in deinem Projekt installieren (10-Sekunden-`eos init` oder PyPI / `install.py`)

Richte jedes Git-Repo in 10 Sekunden mit `uvx epic-operating-system init` ein (`eos init` — sicheres schreibgeschütztes Repo-X-Ray, reversible `<!-- eos:start -->`-Markierungen über 13 native Clients inkl. `gemini-cli` hinweg und `--uninstall`), installiere `eos` und `eos-mcp` global über PyPI (`pip install epic-operating-system`), oder kopiere die vollständige, eigenständige EOS-Laufzeitumgebung in ein Repository, ohne jemals deine `AGENTS.md` zu überschreiben:

```sh
# 10-Sekunden-Onboarding (schreibgeschütztes X-Ray vorab anzeigen oder eigenständige CLI von PyPI installieren)
uvx epic-operating-system init --dry-run
pip install epic-operating-system
```

```sh
# Einfache Installation — vollständige EOS-Laufzeit, keine Beispielkarten (empfohlen für bestehende Repos)
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo

# Starter-Installation — fügt ein 4-Karten-Onboarding-Beispiel-Epic hinzu (specs/EPIC_000_EOS + specs/EOS_HOME.md)
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --with-starter

# Optionale Domain-Module (wiederholbar: autopilot, experiments, github_bridge, lean, ops, releases, theory, trackers)
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --with-module experiments --with-module releases

# Optionale globale vertrauenswürdige CLI (~/.eos/bin/eos) & IDE-Plugin-Bundle (antigravity | claude | cursor | codex | opencode | cline | roo)
python3 /path/to/eos/scripts/install_global.py
python3 /path/to/eos/scripts/install_plugin.py --target antigravity
```

Füge die lokal von EOS erzeugten Dateien zu deiner `.gitignore` hinzu (oder führe `python3 eos/epic.py doctor --fix-gitignore` aus):

```gitignore
.eos-site/
.eos-chat/
.eos-board/
.eos-local/
**/.eos.lock
eos/eos_local_streams.yaml
```

#### 2. Grundlegender Tag-1-Workflow (nach der Installation)

Du verwaltest EOS nicht, indem du Low-Level-Kartenbefehle von Hand eintippst — deine Coding-Agenten führen `claim`, `release`, `comment` und `validate` automatisch aus, sobald `eos/EOS_AGENT_RULES.md` in dein Tool (`AGENTS.md`, `CLAUDE.md` oder `.cursor/rules/eos.mdc`) eingebunden ist:

1. **Ein bestehendes Repo übernehmen — oder ein neues Projekt mit deinem Agenten planen:**
   - **Bestehende Codebasis:** Füge **[instructions/ADOPT_EXISTING_REPO_PROMPT.md](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md)** in deinen Coding-Agenten ein, damit er deine vorhandenen PRDs, deine Roadmap und deinen Code liest und aktive Arbeit in EOS-Epics überführt, ohne bestehende Dokumente umzubenennen ([Handbuch zur Übernahme eines bestehenden Repos](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md)).
   - **Neues Projekt:** Beschreibe deinem Coding-Agenten, was du baust, und lass ihn dein erstes Epic, deine Specs und deine Arbeitskarten schreiben — inklusive eines **Crucible** (parallele Spezialisten-Reviews für Sicherheit/Architektur/UX) oder des integrierten `hardened-epic`-Blueprints von EOS, wann immer ein Design hohe Anforderungen mit sich bringt ([Handbuch für Best Practices & Crucibles](../../docs/handbooks/EOS_BEST_PRACTICES_HANDBOOK.md)).
2. **Das Live-Dashboard öffnen:** Starte das lokale beschreibbare Dashboard (oder den Multi-Repo-Portfolio-Modus über `~/.eos/bin/eos` nach Ausführung von `scripts/install_global.py`), um die Subway Map zu prüfen, deine Kanban-Warteschlange per Drag-and-Drop zu priorisieren und offene Entscheidungen freizugeben:

```sh
# Einzel-Repository-Dashboard (nur Loopback 127.0.0.1)
python3 eos/epic.py site serve --writable --port 8765

# Multi-Repo-Portfolio-Dashboard (erfordert scripts/install_global.py)
~/.eos/bin/eos site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765
```

3. **Deinen Coding-Agenten oder parallele Agenten starten:** Weise deinen Coding-Agenten an — oder starte eine parallele Multi-Agenten-Aufgabe (z. B. Claude Code / Codex / Cursor-Subagenten, Antigravity `/swarm` oder einen Multi-IDE-Metaswarm) —, bereite Arbeit aus `specs/EOS_HOME.md` aufzunehmen. EOS kümmert sich im Hintergrund automatisch um atomare Kartensperren, deklarierte Dateibereiche, Append-Only-Entscheidungen, hashgebundene Nachweise und strikte Validierung.

> Du möchtest die genauen CLI-Befehle sehen, die deine Agenten unter der Haube ausführen — oder selbst Power-User-Prüfungen, Pause/Resume-Steuerungen, Sicherheitsscans und Modulbefehle starten? Springe zum **[CLI-Spickzettel](#cli-spickzettel)**.

### EOS direkt in diesem Checkout testen (Demo Project)

Du möchtest das System auf Herz und Nieren prüfen, bevor du dein eigenes Repository anfasst? Führe die Testsuite aus und erkunde das synthetische **Demo Project** mit 16 Epics direkt in deinem EOS-Checkout:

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

EOS bewahrt deine Repo-Konfiguration, benutzerdefinierte Footer und `AGENTS.md`, blockiert unsichere Upgrades bei aktiven Übernahmen und führt automatisch den schreibgeschützten **Post-Upgrade Doctor** aus, um jede Abweichung zu melden ([Installationsleitfaden](../../docs/INSTALLATION.md)):

```sh
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --upgrade
python3 /path/to/eos/scripts/install_global.py --upgrade --upgrade-plugins
```

### Offizielle IDE-Plugins vs. Repo-Installation (Kein Konflikt)

EOS besitzt drei getrennte, sich nicht überschneidende Ebenen — sodass die Installation des IDE-Plugins und direkte Updates aus dem Repository **niemals kollidieren**:

| Ebene | Speicherort | Was sie dir bietet | Wie du aktualisierst |
| :--- | :--- | :--- | :--- |
| **1. Laufzeit pro Repo** | `<repo>/eos/` | Repo-lokale CLI, Regeln (`eos/EOS_AGENT_RULES.md`), Vorlagen, Blueprints und lokales Dashboard | `scripts/install.py --destination <repo> --upgrade` |
| **2. Globale vertrauenswürdige CLI** | `~/.eos/trusted/` & `~/.eos/bin/eos` | Multi-Repo-Portfolio-Dashboard, Zero-Trust-Verifikation externer Repos und das Live-MCP-Server-Binary | `scripts/install_global.py --upgrade` |
| **3. Offizielles IDE-Plugin** *(optional, empfohlen)* | `~/.gemini/config/plugins/eos/` (oder `~/.claude/`, `~/.cursor/`, `~/.codex/`, `~/.config/opencode/`, `~/.cline/`, `~/.roo/`, `~/.config/zed/`, `~/.config/goose/`, `~/.config/amp/`) | Registriert den `67`-Tool-**Chief-of-Staff-MCP**-Server (`cos`) automatisch über jeden Workspace hinweg, installiert die **16 nativen `/eos*`-Slash-Befehle** (inkl. `/eos-panel`, `/eos-flow`, `/eos-design` & `/eos-govern`) + **`17` Skills** (null Always-on-Kontext-Ballast) und eine 8-zeilige Verweisregel | `scripts/install_plugin.py --target all --upgrade` *(oder `--upgrade-plugins` zu `install_global.py` hinzufügen)* |

- **Warum das Plugin installieren, wenn du EOS bereits pro Repo installierst?** Repo-Installationen stellen Agenten die lokalen `eos/`-Dateien innerhalb des jeweiligen Projekts bereit; das Plugin bindet `~/.eos/bin/eos mcp serve --profile cos` automatisch in **Antigravity, Claude Code, Cursor (Grok Build), Codex, OpenCode, Cline, Roo Code, Zed, Goose, Amp oder Hermes** über *alle* deine Repositories hinweg ein, übermittelt ungelesene Antigravity-Board-Direktiven automatisch vor jedem Turn und lädt tiefgehende EOS-Checklisten erst bei Bedarf, statt dein globales Always-on-Regelbudget zu verbrauchen.
- **Unterstützung für Marketplaces & Registries in 6 Ökosystemen:** Neben dem lokalen Installer (`scripts/install_plugin.py`) liefert EOS native Manifeste für **Antigravity**, **Claude Code** (`/plugin marketplace add novaspivack/eos`), **Cursor / Grok Build** ([.cursor-plugin/plugin.json](../../.cursor-plugin/plugin.json)), **OpenAI Codex / `skills.sh`** (`npx skills add novaspivack/eos`), **Nous Research Hermes** ([plugins/hermes-eos/README.md](../../plugins/hermes-eos/README.md)) und die **Offizielle MCP Registry** ([server.json](../../server.json)).
- **Was passiert, wenn du die Repo- oder globale CLI vor dem Plugin aktualisierst?** Nichts geht kaputt — die MCP-Konfiguration des Plugins ruft `~/.eos/bin/eos` direkt live auf und seine 8-zeilige Verweisregel delegiert unmittelbar an die jeweilige `eos/EOS_AGENT_RULES.md` des Repositories. Nur die optionale `eos-workflow`-Skill-Kopie kann hinterherhinken, und **`DOC-10`** in `epic.py doctor` (sowie `install_global.py --upgrade`) warnt dich automatisch über alle installierten IDEs hinweg, sobald eine Aktualisierung bereitsteht ([Handbuch für IDE-Plugins & GitHub-Bridge](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)).

```sh
# 1. Globale vertrauenswürdige CLI (~/.eos/bin/eos) einmalig installieren
python3 /path/to/eos/scripts/install_global.py

# 2. IDE-Plugin für dein Tool installieren (antigravity | claude | cursor | codex)
python3 /path/to/eos/scripts/install_plugin.py --target antigravity

# 3. Später alle bereits installierten IDE-Plugins mit einem Befehl aktualisieren (berührt nie ungenutzte IDEs)
python3 /path/to/eos/scripts/install_plugin.py --target all --upgrade
```

### Wähle deinen Workflow (7 Schnellstart-Runbooks)

Vollständige Copy-and-Paste-Befehle findest du in **[QUICKSTART.de.md](QUICKSTART.de.md)** und den **[45 Betriebshandbüchern](../../docs/handbooks/README.md)**:

1. **Solo-Coding:** Betreibe einen einzelnen Coding-Agenten mit persistenten Specs, atomaren Karten, hashgebundenen Nachweisen und einem lokalen Live-Dashboard ([Benutzerhandbuch](../../docs/USER_GUIDE.md)).
2. **Lokaler Multi-IDE-Swarm:** Lasse Antigravity `/swarm`, Claude Code, Codex und Cursor gemeinsam ohne Dateikollisionen auf demselben Repo arbeiten ([Handbuch für lokale Metaswarms](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
3. **Community-Team-Swarm & öffentliches Portal:** Lade Teammitglieder oder externe Mitwirkende mit Zero-Trust-Verifikation, Sandbox-Ausführung und einbettbaren öffentlichen Fortschritts-Widgets ein ([Handbuch für das Community-Swarm-Portal](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)).
4. **Lean-4-Beweis-Swarm:** Koordiniere parallele Agenten, die Theoreme über gesperrte Definitionen und disjunkte Blatt-Beweisdateien hinweg beweisen — mit automatischen Axiomprüfungen ([Handbuch für Lean-4-Beweis-Swarms](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)).
5. **AutoResearch / Eval-Ratchet:** Führe autonome Benchmark- oder Optimierungsschleifen mit gesperrten Evaluationsskripten und einem Append-Only-Leaderboard aus ([Handbuch für Experimente & AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).
6. **Master Orchestrator / Chief of Staff:** Verbinde einen ständig verfügbaren Executive Assistant (OpenClaw, Claude Desktop, Antigravity, Cursor, VS Code) über natives MCP, um mehrere Repos zu überwachen, zu triagieren und zu steuern ([Handbuch für Chief of Staff MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Handbuch für den Master Orchestrator](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).
7. **Demo Project & Collision Lab:** Erkunde das mitgelieferte **Demo Project** mit 16 Epics oder teste echte Multi-IDE-Koordination in einem in 30 Sekunden erstellten Wegwerf-**Collision Lab** ([Handbuch für Demo Project & Collision Lab](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)).

[↑ Nach oben](#inhaltsverzeichnis)

---

## Kernvokabular & Betriebsmodell

EOS verwendet ein kompaktes gemeinsames Vokabular für Menschen und Agenten (siehe **[docs/VOCABULARY.md](../../docs/VOCABULARY.md)** für das vollständige Glossar und Prompt-Formulierungen):

- **Epic:** Eine zusammenhängende Initiative, Feature-Welle oder Forschungsschiene mit eigener Charta, Abhängigkeitsgraph und Append-Only-Entscheidungsprotokoll.
- **Spec:** Design-Wahrheit (*was* gebaut oder verifiziert werden soll). Specs bleiben sauber und duplizieren niemals Live-Status-Checkboxen.
- **Karte (Card):** Die Single Source of Truth für den Live-Zustand — Status, Abhängigkeiten, aktive Agentensperre, deklarierter Dateibereich, Historie, Kommentare und hashgebundene Nachweise.
- **Stream:** Jede benannte Spur von Karten im Dashboard — Engineering-Epics, Bugs, zurückgestellte Ideen, Watchlists, Forschungsnotizen oder per `.gitignore` ausgeschlossene private CRM-/Ops-Tracks.
- **Swarm:** Ein Koordinator und seine Subagenten, die innerhalb eines Chats auf einem Rechner laufen.
- **Metaswarm:** Ein Swarm aus Swarms über mehrere Chats, Coding-Tools, Laptops von Teammitgliedern oder Cloud-Worker-Container hinweg — alle koordiniert über einen gemeinsamen EOS-Zustand.
- **„Auf eine Karte setzen“ („Card it“):** Verwandle jede Idee, jeden Bug, jede Entscheidung oder jedes Follow-up in eine dauerhafte Karte, damit nichts im Chatverlauf verloren geht.
- **Benannte Rigor-Praktiken:** Rufe strukturierte Workflows bei Bedarf auf — **Crucibles** (parallele Spezialisten-Reviews), **Cold-Eye & Align**-Audits, **Cross-Seam Bug Hunts** und **Architectural Hardening** ([Best-Practices-Handbuch](../../docs/handbooks/EOS_BEST_PRACTICES_HANDBOOK.md)).

### Was EOS anders macht

| Fähigkeit | Warum das wichtig ist | Vertiefung |
| :--- | :--- | :--- |
| **Keine Datenbank, kein Lock-in** | Reines Python 3.10+ Stdlib + `PyYAML`. Alles liegt in einfachen Git-Dateien direkt neben deinem Code. | [Architektur](../../docs/ARCHITECTURE.md) |
| **Modellunabhängig, null API-Abgabe** | Der EOS-Kern ruft niemals selbst ein LLM auf und braucht keine API-Keys — deine vorhandenen Coding-Agenten arbeiten direkt auf EOS-Dateien. | [FAQ](../../docs/FAQ.md) |
| **Live-Multi-IDE- & geräteübergreifende Metaswarms** | Getrennte Chats, unterschiedliche KI-Tools und Rechner von Teammitgliedern koordinieren sich live über atomare Sperren, Dateibereiche und ein Git-synchronisiertes Board — ohne Cloud-Backend. | [Lokaler Metaswarm](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) |
| **Zero-Trust-Sicherheit & Joiner-Sandboxing** | Null Reibung in deinem eigenen Solo-Repo; beim Beitritt zu einem fremden Repo scannt EOS nach versteckten Fallen, erzwingt Container-Sandboxing und deckelt dein tägliches Rechen-/Token-Budget. | [Sicherheitsmodell](../../SECURITY.md) |
| **Nativer MCP-Server & Master Orchestrator** | Verbinde Claude Desktop, OpenClaw, Antigravity, Cursor, Codex oder VS Code als Chief of Staff für ein oder viele Repos — mit Least-Privilege-Tool-Profilen und ausschließlich Menschen vorbehaltenen Sicherheitsausnahmen. | [Chief of Staff MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) |
| **Unveränderlichkeit übernommener Karten & Absturzsicherheit** | Aktiv übernommene Karten werden während der Bearbeitung gesperrt, damit Menschen und parallele Agenten laufende Arbeit nicht überschreiben können — abgesichert durch atomare Schreibvorgänge und Single-Lock-Nebenläufigkeitssicherheit. | [Benutzerhandbuch](../../docs/USER_GUIDE.md) |
| **Visuelles Dashboard & Live-Fortschrittskarte** | Lokales Single-File-Dashboard ohne CDN mit interaktiver Subway Map, Completion Grid, Gantt-Zeitleiste, Kanban-Board, Wissensgraph, Regel-Status und Multi-Repo-Portfolio-Umschalter. | [Dashboard-Tour](#dashboard-tour--interaktive-live-demo) |
| **Formal verifizierte Leitplanken** | Zentrale Nebenläufigkeits- und Sicherheitsregeln sind mit TLA+, Lean 4, schnellen AST-Ratchets und Multiprozess-Chaos-Simulationen maschinell geprüft — ohne zusätzliche Laufzeitabhängigkeiten. | [Formale Verifikation](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) |

[↑ Nach oben](#inhaltsverzeichnis)

---

## Metaswarms, Multi-IDE & Multi-User-Sicherheit

Da EOS auf einfachen Git-Dateien basiert, kannst du **Antigravity, Claude Code, Codex und Grok Build (ehemals Cursor)** gleichzeitig auf demselben Repository betreiben — über getrennte Chats in einer App, über verschiedene IDEs auf einem Laptop oder über Rechner von Teammitgliedern und Cloud-Worker-Knoten hinweg.

```sh
# 1. Atomar eine Epic-Nummer oder einen noch nicht erstellten Dateipfad reservieren
python eos/epic.py board reserve epic --agent antigravity-1 --role coordinator --note "Next telemetry epic"
python eos/epic.py board reserve path src/telemetry/ring_buffer.py --agent antigravity-1 --note "Ring buffer"

# 2. Karten atomar mit deklarierten Dateibereichen übernehmen
python eos/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_001_APP --owns-paths src/a.py --branch feat/s1-01
python eos/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP --owns-paths src/b.py --branch feat/s1-02

# 3. Über Chats oder IDEs hinweg mit Thread-Nachrichten koordinieren
python eos/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-01 --message "Freeze OTLP v2.1 payload?"
python eos/epic.py board post --from claude-code-1 --to @antigravity-1 --kind answer --reply-to MSG-... --message "Yes — frozen on feat/s1-02."
python eos/epic.py board read --for antigravity-1 --unread --kind answer

# 4. Präsenz und Nachrichten zwischen Laptops synchronisieren, ohne main anzufassen
python eos/epic.py board sync

# 5. Nach Abschluss sauber freigeben
python eos/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP
```

### Wie parallele Koordination sicher bleibt

- **Leiser Solo-Modus, sofortige Multi-Agenten-Wahrnehmung:** Einzel-Agenten-Läufe bleiben völlig geräuschlos; sobald zwei oder mehr Sessions oder Swarms aktiv sind, zeigt EOS automatisch Live-Präsenz, Reservierungen und Thread-Nachrichten an ([Handbuch für lokale Metaswarms](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
- **Harter Dateibereichs-Schutz:** Agenten deklarieren bei der Übernahme einer Karte die Dateien, die sie besitzen, sodass sich überschneidende Übernahmen im Voraus abgelehnt werden, bevor Merge-Konflikte entstehen.
- **Warteschlangen-Disziplin & Stale-Lock-Fencing:** Agenten können höher priorisierte Arbeit oder freigegebene Owner-Direktiven nicht überholen, und verdrängte Sessions können eine neuere Übernahme nicht versehentlich überschreiben.
- **Conversation-Forking-Sicherheit & Absturzwiederherstellung:** Mechanisches Session-Fencing (`ForkedSessionError`) verhindert, dass geforkte IDE- oder CLI-Chats mit der aktiven Karte der Eltern-Konversation kollidieren oder sie freigeben ([Handbuch für lokale Metaswarms](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md#conversation-forking-safety-fork--forkedsessionerror)). Klicke einmal auf **Pause**, um alle aktiven Swarms über Chats und Laptops hinweg bis zur Fortsetzung anzuhalten; wenn ein Laptop in den Ruhezustand geht, ein Agent mitten in der Aufgabe abstürzt oder eine Session in einer fehlgeschlagenen Tool-Retry-Schleife feststeckt (`reclaim.retry_loop_threshold`), prüft EOS 4 Liveness-Signale einschließlich begrenzter lokaler JSONL-Transkript-Tails und gibt blockierte Sperren sicher frei ([Incident & Recovery Runbook](../../docs/handbooks/INCIDENT_AND_RECOVERY_RUNBOOK.md)).
- **Direktsteuerung aktiver Swarms & Program Orchestrator:** Leite Direktiven mitten im Lauf direkt an den aktiven Swarm eines Epics (`epic.py board post --to-epic`), wecke Supervisoren bei neuen Nachrichten mit null LLM-Tokens (`epic.py board watch --wake-on-message`) und spiegele Updates über den optionalen interaktiven Program Orchestrator zwischen Chat und Dashboard ([Program-Orchestrator-Handbuch](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md)).
- **Sichere Terminal-Allowlists & Grok-Bot-Zugriff:** Konfiguriere praxiserprobte Allow/Deny-Terminal-Presets für Antigravity, Claude Code, Codex CLI, Cursor / Grok Build und Windsurf — oder verbinde Grok Bot schreibgeschützt mit deinem Live-EOS-Board — im [Leitfaden für Agenten-Berechtigungen](../../docs/AGENT_PERMISSIONS.md).
- **In 30 Sekunden ausprobieren:** Starte ein Wegwerf-Multi-IDE-Stresstest-Repo unter [examples/collision-lab/README.md](../../examples/collision-lab/README.md).

### Multi-User-Teams & lokale Souveränität

- **Du behältst immer die Kontrolle über deinen Rechner:** Lokale Richtlinien, Freigaben und Hardware-Limits liegen außerhalb von Git auf deiner eigenen Festplatte — kein entferntes Teammitglied und kein Peer-Agent kann deine lokalen Sicherheitsregeln überschreiben ([Sicherheitsmodell](../../SECURITY.md)).
- **Prompt-Injection-Fencing & explizite Karteneinwilligung:** Von Peers verfasste Karten und Nachrichten werden von versteckten Terminal-/Unicode-Tricks bereinigt, eindeutig als nicht vertrauenswürdige Daten eingezäunt und erfordern im Multi-User-Modus deine lokale Freigabe vor der Ausführung.
- **Nutzergesteuerte Hardware- & Budgetobergrenzen:** Jede mitwirkende Person entscheidet direkt im Dashboard oder per CLI, wie viel CPU, RAM, GPU oder tägliches Token-/Dollar-Budget sie einem gemeinsamen Metaswarm zur Verfügung stellen möchte ([Multi-User-Admin-Handbuch](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)).
- **Serverlose Team-Governance:** Verwalte Rollen, 10-Minuten-Einmal-Einladungen, SSH-signierte nutzerspezifische Git-Refs, Moderations-Warteschlangen und den Widerruf von Mitgliedern ganz ohne zentralen Server.

### Zero-Trust-Lieferkette & Joiner-Sandboxing

Solo-Repos und die Teamleitung im eigenen Repo arbeiten ohne jede zusätzliche Reibung. Wenn du einem externen oder gemeinsamen Metaswarm beitrittst, schützt EOS automatisch deinen Host-Rechner, deine Secrets und dein Token-Budget:

```sh
# 1. Die globale vertrauenswürdige CLI außerhalb des Repos einmalig aus dem offiziellen novaspivack/eos installieren
python3 scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# 2. Jedes externe Repo verifizieren, BEVOR du es in einer KI-IDE öffnest oder seinem Metaswarm beitrittst
~/.eos/bin/eos verify-repo --strict --repo /path/to/external-repo

# 3. Über Einladung der Teamleitung beitreten (setzt konservative Limits + Container-Sandbox) und sicher darin arbeiten
~/.eos/bin/eos team join "eos-invite://v1/..." --repo /path/to/external-repo
~/.eos/bin/eos sandbox init-devcontainer --repo /path/to/external-repo
~/.eos/bin/eos sandbox shell --repo /path/to/external-repo

# 4. Rollierende 24h-Beitragsnutzung & Budgets prüfen
~/.eos/bin/eos usage show --repo /path/to/external-repo
```

- **Niemals Code aus einem nicht vertrauenswürdigen Repo ausführen:** Starte `~/.eos/bin/eos` aus deiner schreibgeschützten globalen Installation, sodass EOS die Manifest-Hashes des Repos prüft und Git-Hooks, IDE-Tasks, DevContainer, MCP-Konfigurationen und Regeldateien auf versteckte Fallen scannt, bevor du es öffnest ([Sicherheitsmodell](../../SECURITY.md)).
- **Container-Sandboxing für Joiner standardmäßig aktiv:** Aufgaben von Mitwirkenden laufen in gehärteten, ressourcengedrosselten Docker-/DevContainer-Sandboxes (mit nativer Erkennung für Cognition Devin, OpenHands, Cursor Cloud Agents, Codex Cloud, GitHub Codespaces und Cloud-GPU-Pods), sofern ein Mensch nicht ausdrücklich per Opt-out widerspricht ([Handbuch für Cloud-Worker & Sandbox](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [Sandbox-Beispiele](../../examples/zero-trust-sandbox/README.md)).
- **Integrierter Anti-Freeloading-Schutz & Pro-Karte-Budgets:** Setze rollierende 24-Stunden-Obergrenzen für gleichzeitige Agenten, Karten, Tokens und Dollar-Ausgaben sowie Pro-Karte-Budgets durch, damit ein gemeinsamer Swarm dein Konto niemals unerwartet ausschöpfen kann.

[↑ Nach oben](#inhaltsverzeichnis)

---

## Nativer MCP-Server, Master Orchestrator & Alarm-Bridges

EOS liefert einen **abhängigkeitsfreien Model-Context-Protocol-(MCP)-Server** (`eos mcp serve`) zusammen mit einem optionalen **Metaswarm Master Orchestrator**. Verbinde jeden MCP-fähigen Assistenten oder Agenten-Hub — **OpenClaw**, **Claude Desktop / Cowork**, **Antigravity**, **Claude Code**, **OpenAI Codex**, **Gemini CLI** (inkl. Google Workspace Gemini via E-Mail), **Grok Build (Cursor)**, **OpenCode**, **Cline**, **Roo Code**, **VS Code / GitHub Copilot**, **Windsurf**, **Zed**, **Goose**, **Amp** oder eigene Frameworks & Orchestratoren (**LangGraph**, **CrewAI**, **PydanticAI**, **Repomix**, **DeepWiki**, **Agent Beacon**, **Factory**, **Jules**, **Alook/Discord**, **The Harness / Ghost Bot**) — als deinen **Chief of Staff (CoS)** über ein oder viele Repos hinweg, ganz ohne Node oder Drittanbieter-SDK. Alle `69` Tools deklarieren typisierte `effect_class`- und 5-stufige `outcome_state`-Verträge (Protokoll `2025-06-18`).

- **Echtzeit-Desktop-, Webhook- & Mobil-Alarme:** Aktiviere **`🔔 Alerts`** in der Dashboard-Kopfzeile für Desktop-Benachrichtigungen im Browser, konfiguriere rein lokale signierte Outbound-Webhooks (`epic.py notify`) für Zapier/IFTTT/n8n/Make/Slack/Discord/PagerDuty oder kombiniere OpenClaws Telegram-/WhatsApp-/Slack-/Discord-Relays mit EOS MCP für bidirektionale mobile Freigaben ([Handbuch für Webhooks & Automatisierungs-Bridges](../../docs/handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md) · [Chief-of-Staff-MCP-Handbuch](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)).

### Unterstützte MCP-Clients & Orchestratoren

| Kategorie | Kompatible Clients & Hubs | Konfigurations-Preset / Ziel |
| :--- | :--- | :--- |
| **Always-On-Chief-of-Staff-Hubs** | **OpenClaw** *(steuere EOS rund um die Uhr per Telegram, WhatsApp, Slack, Discord oder Web-UI)* | `--client openclaw` → `~/.openclaw/openclaw.json` (`mcp.servers`) |
| **Desktop-Executive-Assistenten** | **Claude Desktop / Claude Cowork**, **Antigravity** *(Ops-Chat + `/schedule`)* | `--client claude` oder `--client antigravity` (`mcpServers`) |
| **Agentische Coding-IDEs & CLIs** | **Claude Code**, **Cognition Devin** *(Cloud/Desktop/CLI/Outposts)*, **Gemini CLI**, **Grok Build (Cursor)**, **OpenCode**, **Cline**, **Roo Code**, **Windsurf**, **Zed**, **Goose**, **Amp**, **VS Code / GitHub Copilot**, **OpenAI Codex** | `--client claude\|devin\|gemini-cli\|codex\|cursor\|opencode\|cline\|roo\|windsurf\|zed\|goose\|amp\|vscode` (`16` Presets; `~/.gemini/settings.json` für Gemini CLI; `servers` für VS Code; `[mcp_servers.eos]` in `~/.codex/config.toml` für Codex) |
| **Eigene Agenten-Frameworks** | **LangGraph**, **CrewAI**, **PydanticAI**, **OpenAI / Anthropic Agent SDKs**, interne Orchestratoren | `--client generic` (Standard lokales `stdio`-JSON-RPC 2.0) |

> [!TIP]
> **Multi-Repo-Chief-of-Staff-Steuerungsebene:** Registriere mehrere benannte MCP-Einträge im selben Client (z. B. `eos-app`, `eos-api`, `eos-research`), damit ein einziger Executive Assistant Status verfolgen, Bugs anlegen und Swarms über dein gesamtes Portfolio hinweg aus einem Chat heraus koordinieren kann.

### Was dein Chief of Staff & Master Orchestrator tun können

- **Sofortiges Lagebild:** Lese Live-Epic-Fortschritt, Blocker, aktive Sessions, Vertrauensstatus und Ausgaben über Repos hinweg in einem einzigen Aufruf.
- **„Auf eine Karte setzen“ („Card it“) aus jedem Chat:** Lege Bugs, Follow-ups, Ideen oder neue Arbeitskarten an, ohne rohes YAML anzufassen.
- **Swarms sicher steuern:** Lege Owner-Inbox-Direktiven ab, schreibe aktiven Koordinatoren oder pausiere/fortsetze den gesamten Metaswarm, ohne Sperren zu beschädigen.
- **Outer-Loop Master Orchestrator:** Aktiviere ihn per Opt-in (`solo`) oder automatisch (`multi_user`) für hierarchische Richtlinien-Obergrenzen, rekursive Eskalationsbäume, die immer beim menschlichen Owner enden, automatisierte Konfliktentscheidung und Skeptic-QA-Audits ([Metaswarm-Master-Orchestrator-Handbuch](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).

### 1-Befehl-Client-Einrichtung

```sh
# Standard-mcpServers-JSON (Claude Desktop, Antigravity, Claude Code, Cursor, Windsurf, generic)
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos

# Cognition Devin, Gemini CLI, Codex, OpenCode, Cline, Roo Code, Zed, Goose oder Amp
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client devin
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client gemini-cli
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client codex
~/.eos/bin/eos mcp config --repo /path/to/repo --profile inbox_only --client gemini-cli
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client opencode
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client cline
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client roo
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client zed
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client goose
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client amp

# OpenClaw (~/.openclaw/openclaw.json -> mcp.servers mit transport: "stdio")
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client openclaw

# VS Code / GitHub Copilot (Benutzer-mcp.json -> servers mit type: "stdio")
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client vscode
```

Füge den erzeugten Block in deine MCP-Client-Konfiguration auf Benutzerebene ein:

```json
{
  "mcpServers": {
    "eos": {
      "command": "~/.eos/bin/eos",
      "args": ["--repo", "/path/to/repo", "mcp", "serve", "--profile", "cos", "--agent", "cos-agent"]
    }
  }
}
```

### Least-Privilege-Profile & Sicherheitsgrenzen

Jeder MCP-Tool-Aufruf durchläuft ein mit Lean 4 verifiziertes Profil-Gate ([Chief-of-Staff-MCP-Handbuch](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)):

| Profil | Zulässige Tool-Stufen | Vorgesehene Rolle |
| :--- | :--- | :--- |
| **`readonly`** | `read` (`eos_overview`, `eos_ready`, `eos_card_read`, `eos_search`, `eos_recall_related`, `eos_autopilot_status`, `eos_backlog_hygiene`, `eos_bulk_preview`, `eos_reflex_status`, `eos_models_status`, `eos_personas_catalog`, `eos_teams_list`, `eos_workflows_list`, `eos_workflow_plan`, `eos_skills_status`, `eos_skills_catalog_search`, `eos_cross_repo_status`, `eos_mandate_check_change`, `eos_board_snapshot`, `eos_verify_repo`, `eos_trust_status`, `eos_usage_show`, `eos_validate`, `eos_check_rules`, `eos_sentinel_check`, `eos_orchestrator_tick`, `eos_ops_due`, `eos_notify_status`, `eos_get_card_dirty_diff`, `eos_check_pr_proof`, `eos_list_worktrees`, `eos_worktree_status`, `eos_finops_leaderboard`) plus `8` datenschutzgefilterte `eos://`-Ressourcen | Status-Dashboards, `O(N)`-GraphRAG-Abfrage (`eos_recall_related`), Backlog-Hygiene & Batch-Vorschauen (`eos_backlog_hygiene`, `eos_bulk_preview`), Personas-/Teams-/Workflow-Inspektion (`eos_personas_catalog`, `eos_teams_list`, `eos_workflows_list`, `eos_workflow_plan`), Modell-Router-Inspektion (`eos_models_status`), Cross-Repo-Status (`eos_cross_repo_status`), `L0..L4`-Prüfung (`eos_mandate_check_change`), Autopilot-/Reflex-/Skills-/Katalog-Status, PR-Proof-Bereitschaft, Inspektion verknüpfter Worktrees, FinOps-Leaderboard, Dirty-Worktree-Diffs, Webhook-Status und schreibgeschützte Audits (`33` Tools) |
| **`owner_readonly`** | `read` (dieselben `33` Nur-Lese-Tools) plus vom Owner autorisierter Privatstream-Lesezugriff & `8` `eos://`-Ressourcen | Persönliche Remote-Assistenten über gehärtetes Loopback-HTTP-MCP (`eos mcp serve --transport http`) + Zero-Open-Port Cloudflare Tunnel (`33` Tools; null Schreibvorgänge) |
| **`inbox_only`** | `inbox_write` (`eos_intake_add` ausschließlich; null `eos://`-Ressourcen) | Blinde Nur-Schreiben-Aufnahme (Cloudflare Email Worker, privates Backoffice `support@epicos.dev`, Google Workspace Gemini, Webhook-Relays) — null Repo-Lesezugriff (`1` Tool) |
| **`cos`** *(Standard)* | `read` + `cos_write` + `inbox_write` (`eos_intake_add`, `eos_new_card`, `eos_bug`, `eos_comment`, `eos_inbox_add`, `eos_inbox_ack`, `eos_board_post`, `eos_pause`, `eos_resume`, `eos_checkpoint`, `eos_usage_record`, `eos_sentinel_set`, `eos_adjudicate_conflict`, `eos_skeptic_audit`, `eos_promote_card`, `eos_worktree_gc`, `eos_rewind_card`, `eos_kill_switch_trigger`, `eos_reflex_tick`, `eos_knowledge_flag`, `eos_mandate_propose_amendment`, `eos_mandate_decide`, `eos_mandate_cosign`, `eos_decision_resolve`, `eos_request_human_permission`, `eos_intake_reply_draft`, `eos_card_archive`, `eos_card_unarchive`, `eos_card_trash`, `eos_card_restore`, `eos_email_draft_outbound`, `eos_email_send_outbound`, `eos_email_process_owner`, `eos_skills_propose_external`) | Chief-of-Staff-Orchestrierung — blinde Aufnahme, unter Quarantäne stehende Vorschläge für externe Skills (`EXTPROP-*`), Karten anlegen, atomare Hochstufung, Worktree-GC, Rewind, reversibles Archivieren/Papierkorb, Inbox-Direktiven, Board-Posts, Pause/Resume, `<= 5s`-Kill-Switch, Policy-Vorschläge, `DEC-*`-Auflösung, `wait-human`, `$0`-Entwürfe, Owner-E-Mail-to-CoS, Sentinels, Konfliktentscheidung und Skeptic QA (`67` Tools) |
| **`full`** | `read` + `cos_write` + `inbox_write` + `execution_claim` (`eos_claim`, `eos_release`) | Ausführungsagenten in einem autorisierten Workspace (`69` Tools; MCP-`2025-06-18`-`ToolAnnotations` mit `openWorldHint` + `structuredContent`, typisierte Metadaten `effect_class` + `outcome_state` sowie alle Sicherheits-, Verfassungs- und Budget-Gates) |

- **Benutzer-registriert & gehärtetes Loopback-HTTP:** Registriere EOS MCP immer in deiner persönlichen Client-Konfiguration mit Verweis auf `~/.eos/bin/eos` — führe niemals automatisch eine `.mcp.json` aus einem nicht vertrauenswürdigen Repository aus (`eos doctor` / `eos guard` warnen, wenn eine benachbarte `.mcp.json` schreibfähige Root-Server für `filesystem`/`git` zusammen mit `/freeze` oder schreibgeschützten Personas einbindet). Für Remote-Assistenten nutze `eos mcp serve --transport http` (striktes Loopback-Binding + `0o600` SHA-256 Bearer-Tokens + `60 req/min` Rate-Limit).
- **Ausschließlich Menschen vorbehaltene Verfassungs- & Sicherheitsausnahmen bleiben tabu (`HUMAN_ONLY_ESCAPE_TOOLS`):** `eos_trash_purge`, `eos_policy_activate`, `eos_mandate_steer`, `eos_decision_resolve_human`, `eos_decision_rollback`, `eos_override_skeptic`, `eos_skip_skeptic`, `eos_skill_admit_external`, Live-Versand (`eos_intake_reply_send`, `eos_github_reply_send`, `eos_email_send`), Sandbox-Opt-outs, Budget-Überschreibungen, gefährliche Karten und Team-Ausschlüsse werden aus `tools/list` entfernt und in allen `5` Profilen abgelehnt (`eos_release` akzeptiert niemals Override-Argumente).

[↑ Nach oben](#inhaltsverzeichnis)

---

## Dashboard-Tour & interaktive Live-Demo

*Alle Screenshots unten stammen aus dem mitgelieferten synthetischen **Demo Project** (`examples/showcase-demo/` — 16 Epics, 152 Karten, 38 Entscheidungen und 353 Knowledge-Graph-Knoten über 947 Kanten). Nichts aus `examples/` wird jemals in dein Repo kopiert.*

- **14-Sprachen-Lokalisierung & vollständiges RTL:** Schalte das Dashboard unter **Einstellungen** zwischen Englisch, Spanisch, Französisch, Deutsch, Portugiesisch, Japanisch, vereinfachtem & traditionellem Chinesisch, Arabisch (RTL), Koreanisch, Hindi, Italienisch, Niederländisch und Hebräisch (RTL) um — in beschreibbaren, schreibgeschützten und statischen Offline-Builds, einschließlich lokalisierter öffentlicher `<eos-progress-map>`-Embed-Widgets.
- **Multi-Monitor-Pop-out- & Dock-Back-Tabs:** Klicke auf **`↗ Pop Out`** neben **Collapse All**, um jeden aktiven Tab (einschließlich **Module**) in ein eigenes schlankes Fenster mit **`↙ Dock Back`** und Live-Synchronisation zwischen Fenstern für Themes, Sprachen sowie Karten- oder Board-Updates auszulösen.

Starte die vollständige interaktive Demo lokal mit einem Befehl (siehe **[Demo Project & Collision Lab Handbuch](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)**):

```sh
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

*(Füge `--writable` hinzu, um die Human Control Plane, Priorisierung per Drag-and-Drop im Kanban und Live-Kartenaktionen auszuprobieren.)*

### Übersicht & Live-Fortschrittskarte in 3 Modi
![EOS Dashboard Overview — Dark Mode](../../docs/images/dashboard-overview.png)

<details>
<summary>Vorschau: Übersicht im Light Mode, Completion Grid, Gantt-Zeitleiste, 1-Klick-Embed-Dialog &amp; eigenständiges Embed</summary>

![EOS Dashboard Overview — Light Mode](../../docs/images/dashboard-overview-light.png)
![EOS Dashboard Progress Map — Completion Grid](../../docs/images/dashboard-progress-grid.png)
![EOS Dashboard Progress Map — Gantt Timeline](../../docs/images/dashboard-progress-gantt.png)
![EOS Dashboard 1-Click Embed Dialog](../../docs/images/dashboard-embed-dialog.png)
![EOS Standalone Embed Widget](../../docs/images/dashboard-embed-standalone.png)

</details>

### Multi-Repo-Portfolio-Umschalter & dynamisches Menü `Modules ▾`
<details>
<summary>Vorschau: Multi-Repo-Portfolio-Drawer &amp; Module-Dropdown</summary>

![EOS Dashboard Multi-Repo Portfolio](../../docs/images/dashboard-portfolio.png)
![EOS Dashboard Modules Dropdown](../../docs/images/dashboard-modules-dropdown.png)

</details>

### Kanban-Board & universelle Kartenaktionen
![EOS Dashboard Kanban](../../docs/images/dashboard-kanban.png)

<details>
<summary>Vorschau: Universeller Kartendetail-Drawer (Message @agent, Discuss on Board, Kommentare &amp; Force Release)</summary>

![EOS Dashboard Card Detail Drawer](../../docs/images/dashboard-card-actions.png)

</details>

### Epics- & Specs-Reader
![EOS Dashboard Epics and Specs](../../docs/images/dashboard-epics.png)

### Graphen — Abhängigkeits-DAG
![EOS Dashboard Dependency Graph — Latest Epic](../../docs/images/dashboard-dag-latest.png)

![EOS Dashboard Dependency Graph — All Epics Cluster Atlas](../../docs/images/dashboard-dag.png)

### Graphen — Wissensgraph & universelle Suche (353 Knoten · 947 Kanten)
![EOS Dashboard Knowledge Graph](../../docs/images/dashboard-knowledge.png)

### Prüfung & Regeln — Entscheidungen, Nachweis-Prüfung & 4-Ebenen-Regel-Status
![EOS Dashboard Decisions and Audit — Dark Mode](../../docs/images/dashboard-audit.png)

<details>
<summary>Vorschau: Entscheidungen &amp; Prüfung im Light Mode</summary>

![EOS Dashboard Decisions and Audit — Light Mode](../../docs/images/dashboard-audit-light.png)

</details>

### Chronologie-Zeitleiste
![EOS Dashboard Chronology Timeline](../../docs/images/dashboard-chronology.png)

### Board & Swarms — Live-Präsenz, Sentinels, Master Orchestrator & Postfach
![EOS Dashboard Board and Swarms](../../docs/images/dashboard-board.png)

### Human-Inbox & Nachrichten-Lese-Tray
![EOS Dashboard Human Inbox Reader Tray](../../docs/images/dashboard-inbox-tray.png)

### Team-Governance, Lieferketten-Vertrauen & Hardware-/Budgetobergrenzen
Unter **Identität & Team-Governance** kann die Teamleitung 10-Minuten-Einmal-Einladungslinks ausgeben, Joiner freigeben, Richtlinien für Messaging und Stall-Wiederherstellung verwalten sowie den Live-Status des Lieferketten-Vertrauens prüfen. Jede mitwirkende Person kann außerdem ihre eigenen lokalen CPU-, RAM-, GPU- sowie täglichen bzw. Pro-Karte-Token- und Dollar-Budgets mit einem Klick begrenzen ([Multi-User-Admin-Handbuch](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)).

![EOS Dashboard Identity and Team Governance](../../docs/images/dashboard-governance.png)

<details>
<summary>Vorschau: Lokale Gerätekapazitätsgrenzen &amp; Beitragskontingente</summary>

![EOS Dashboard Local Device Capacity](../../docs/images/dashboard-device-capacity.png)

</details>

### Einstellungen, Stream-Governance & optionales Modell-Routing (`eos models`)
Nutze den integrierten `$0`-Offline-Lokalmodus von EOS oder konfiguriere optionales Pro-Aufgabe-Routing über Ollama, LM Studio (mit 1-Klick-Modellerkennung), OpenRouter, OpenAI, Anthropic, Gemini, DeepSeek, xAI / Grok, Groq, Mistral oder einen Custom-OpenAI-Compatible-Endpunkt (`12` Presets) ausschließlich über Namen von Umgebungsvariablen — niemals über rohe API-Keys ([Handbuch für Modell-Routing & API-Keys](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md) · [Benutzerhandbuch](../../docs/USER_GUIDE.md)). Verwalte Präfixe pro Stream (`card_id_prefix`) und Qualitätsprüfungen (`skeptic_policy`) unter **Einstellungen → Streams**.

![EOS Dashboard Settings and Model Configuration](../../docs/images/dashboard-settings.png)

<details>
<summary>Vorschau: Export-Menü ohne CDN (PNG-Screenshot, JSON, Markdown &amp; PDF)</summary>

![EOS Dashboard Export Menu](../../docs/images/dashboard-export-menu.png)

</details>

### Sofortige Befehlspalette `⌘K` / `Ctrl+K`
![EOS Dashboard Command Palette](../../docs/images/dashboard-cmd-palette.png)

[↑ Nach oben](#inhaltsverzeichnis)

---

## Formale Verifikation & Engineering-Leitplanken

**Installierte `eos/`-Kopien in Projekten bleiben strikt abhängigkeitsfrei (nur Python 3.10+ Stdlib + `PyYAML`).** Im EOS-Quell-Repository wird jede kritische Sperre, jedes Nebenläufigkeitsprotokoll und jedes Sicherheits-Gate über vier Ebenen in der CI maschinell verifiziert ([.github/workflows/formal.yml](../../.github/workflows/formal.yml) · [Handbuch für formale Verifikation](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md)):

- **TLA+-Nebenläufigkeitsmodelle (`formal/tla/`):** Zehn erschöpfende TLC-Modelle (`20` Fixed+Buggy-Configs, `2,992,338` Fixed-Zustände / `2,994,940` Zustände insgesamt) verifizieren verklemmungsfreie Sperren, Kartenunveränderlichkeit, kausale Dominanz bei Pause/Resume, Einladungswiderruf, Cross-Repo-CSRF-Isolation, Pre-Claim-Epoch-Sicherheit für Worktrees/Rewind, begrenzten Autopilot-Abbruch & Selbstheilung (`EOSAutopilotSelfHealLoop.tla`), Stale-Lock-Bereinigung (`EOSStaleLockRace.tla`), Policy-Epoch-/Entscheidungsblockaden (`EOSPolicyEpochDecisionBlock.tla`) und Remote-Git-CAS-Lease-Fencing (`EOSRemoteCasLease.tla`) — jeweils gepaart mit einem absichtlich fehlerhaften `_Buggy`-Gegenbeispiel als Nachweis, dass die Prüfungen echte Fehler erkennen.
- **Lean-4-Beweise für Entscheidungsmatrizen (`formal/lean/`):** Live-Python-Sicherheits-, Governance- und Autorisierungstabellen werden automatisch direkt in **63 Lean-4-Module mit `550` öffentlichen Theoremen** (`462` `decide`, `164` private, `714` Theoreme gesamt, `0 sorry`, `0 axiom`, null Mathlib) exportiert und bei jedem PR auf Drift geprüft.
- **Schnelle statische AST- & Hygiene-Ratchets (`scripts/check_eos_invariants.py`):** Prüfungen im Subsekundenbereich erzwingen Stdlib+PyYAML-Reinheit, strikte Modulisolation, `spec_from_file_location`-Allowlists, Verbote gefährlicher APIs, null verschachtelte `epic_lock`+`board_lock`, verpflichtende HTTP-`POST`-Sicherheits-Gates, SSRF-sicheren Remote-Transport & Loopback-Gates (OTLP/Embedding/HTTP-MCP), Verfassungs-Unveränderlichkeit (`Layer 0.5`) & `HUMAN_ONLY_ESCAPE_TOOLS`, AST ohne `eval`/Regex, `PRIV-05`- & `PRIV-06`-Datenschutzprüfungen, Byte-Obergrenzen für Always-on-Regel-Kontextbudgets, null `git clean` / `git worktree remove --force`, `sanitize_terminal_text()` in `eos_top.py`, `DOC-13` & CI-40-Zeichen-SHA-Pinning (`check_ci_supply_chain_ratchet`), dynamische UI-Lokalisierungsparität über `locales.json` (`2,379` Schlüssel/Sprache) und `KNOWN_MODULES`, Zero-CDN/XSS-Asset-Hygiene und kanonischen `eos_secret_patterns.py`-PII-/Secret-Schutz.
- **Chaos-Fuzzing & 6-Prozess-Metaswarm-Simulator:** Deterministische Trace-Fuzzer, `v1.9.4`-Chaos-Fuzzer für Modell-Router/externe Skills/Stream-Skeptic/Push-Policy (`tests/test_v194_formal_and_chaos.py`, `tests/test_v194_router_skills_formal_chaos.py`), `v1.9.3`-Chaos-Fuzzer für Datenschutz-Haltung/TOCTOU-Ausnahmen/Seams (`tests/test_v193_privacy_chaos.py`), Hostile-Chaos-Fuzz & Eval-Regression-Gates (`v1.9.1`), `v1.9.0`-Chaos-Fuzzer (Mandate/Verfassung/Rollback/Autopilot v2/Support-Transport/Knowledge-Factory), `v1.8.0`-Chaos-Fuzzer (`tests/test_v18_chaos_fuzz.py`), Autopilot-/Recall-/Worktree-/PR-Proof-Fuzzer, Browser-XSS/Reducer-Fuzzing, ein 6-Prozess-Live-OS-Race-Simulator (`623` Ops, `0` Verstöße) und ein 50-Epics-/1.500-Karten-Skalierungsbenchmark.

<details>
<summary>Detailliertes Inventar formaler Beweise &amp; Benchmarks anzeigen (TLA+-Zustände, alle 63 Lean-4-Module &amp; Skalierungsergebnisse)</summary>

| Ebene | Umfang & Nachweisartefakt | Verifiziertes Ergebnis |
| :--- | :--- | :--- |
| **TLA+ / TLC-Nebenläufigkeitsmodelle** | [`formal/tla/`](../../formal/tla/) + [`scripts/run_tlc.py`](../../scripts/run_tlc.py) (`EOSClaimReorder.tla`, `EOSControlSync.tla`, `EOSCommunityApplicationFlow.tla`, `EOSPortfolioCsrfIsolation.tla`, `EOSWorktreeRewind.tla`, `EOSAutopilotKillSwitch.tla`, `EOSStaleLockRace.tla`, `EOSAutopilotSelfHealLoop.tla`, `EOSPolicyEpochDecisionBlock.tla`, `EOSRemoteCasLease.tla`) | **`EOSClaimReorder_Fixed.cfg`:** `11,448` Zustände **PASS**; `_Buggy` erkennt `NoNestedLockDeadlock` in `22` Zuständen.<br>**`EOSControlSync_Fixed.cfg`:** `2,922,408` Zustände **PASS**; `_Buggy` erkennt `PauseBeatsConcurrentResume` in `1,824` Zuständen.<br>**`EOSCommunityApplicationFlow_Fixed.cfg`:** `401` Zustände **PASS**; `_Buggy` erkennt `RevokedNeverReplaysInvite` in `192` Zuständen.<br>**`EOSPortfolioCsrfIsolation_Fixed.cfg`:** `270` Zustände **PASS**; `_Buggy` erkennt `NoCrossRepoCsrfMutation` in `39` Zuständen.<br>**`EOSRemoteCasLease_Fixed.cfg`:** `4,568` Zustände **PASS**; `_Buggy` verletzt `InvSingleActiveFencedWriter` in `24` Zuständen.<br>**`EOSWorktreeRewind_Fixed.cfg`**, **`EOSAutopilotKillSwitch_Fixed.cfg`**, **`EOSStaleLockRace_Fixed.cfg`**, **`EOSAutopilotSelfHealLoop_Fixed.cfg`** & **`EOSPolicyEpochDecisionBlock_Fixed.cfg`:** **PASS** mit fehlschlagenden `_Buggy`-Gegenbeispielen (**`10` Modelle / `20` Configs, `2,992,338` Fixed-Zustände / `2,994,940` Zustände insgesamt**). |
| **Lean-4-Beweise endlicher Entscheidungsmatrizen** | [`formal/lean/`](../../formal/lean/) + [`scripts/export_eos_tables_to_lean.py`](../../scripts/export_eos_tables_to_lean.py) (`63` Module, `lake build`) | Automatisch aus Live-Python-Tabellen exportiert (`0` Drift) mit **`550` öffentlichen Theoremen** (`462` `decide`, `164` private, `714` Theoreme gesamt, `0 sorry`, `0 axiom`, null Mathlib): umfasst alle 41 Basismodule (`McpProfileMatrix.lean` erweitert auf `25` Zustände inkl. `owner_readonly` und `PublicExportFilterMatrix.lean` erweitert auf `288` Zustände mit Beweis für `repo_private_streams_always_stripped`), die 15 `v1.9.0`-Module, `DestructiveGuardGateMatrix.lean` (`v1.9.1`, `9` `decide`-Theoreme), `VisibilityExceptionGateMatrix.lean` (`v1.9.3`, `384` Zustände), `ModelRoutingBudgetGateMatrix.lean` (`256` Zustände), `ExternalSkillAdmissionGateMatrix.lean` (`192` Zustände), `RemoteCasLeaseGateMatrix.lean` (`256` Zustände), `ForkContributorClaimGateMatrix.lean` (`128` Zustände) sowie `PlanAndQaGateMatrix.lean` (`256` Zustände). |
| **Statische AST- & Hygiene-Ratchets** | [`scripts/check_eos_invariants.py`](../../scripts/check_eos_invariants.py) | `<1s`-Prüfungen für Stdlib+PyYAML-Reinheit, strikte Modulisolation, `spec_from_file_location`-Allowlist, Verbote gefährlicher APIs, null verschachtelte `epic_lock`+`board_lock`, verpflichtende HTTP-`POST`-Sicherheits-Gates, SSRF-sicheren Remote-Transport & Loopback-OTLP/Embedding/HTTP-MCP-Gates, Verfassungsschutz `Layer 0.5` & `HUMAN_ONLY_ESCAPE_TOOLS`, AST ohne `eval`/Regex, null `git clean` / `git worktree remove --force`, ANSI-Bereinigung in `eos_top.py`, CI-40-Zeichen-SHA-Pinning (`check_ci_supply_chain_ratchet`), `check_dashboard_i18n_parity()` (`2,379` Schlüssel/Sprache + `KNOWN_MODULES`), Byte-Obergrenzen für Always-on-Kontextbudgets, null getrackte `.eos-local/`-Secrets/-Ledger, Zero-CDN/XSS-Hygiene, `PRIV-05`/`PRIV-06`- & `ops`-PII-Schutz sowie TLA+/Lean-Sync. |
| **Chaos-Fuzzing & 6-Prozess-Sim** | [`tests/test_chaos_and_sim.py`](../../tests/test_chaos_and_sim.py) + [`tests/test_v120_formal_and_fuzz.py`](../../tests/test_v120_formal_and_fuzz.py) + [`tests/test_v130_formal_and_chaos.py`](../../tests/test_v130_formal_and_chaos.py) + [`tests/test_v140_chaos_fuzz.py`](../../tests/test_v140_chaos_fuzz.py) + [`tests/test_worktree_rewind_chaos.py`](../../tests/test_worktree_rewind_chaos.py) + [`tests/test_top_finops_chaos.py`](../../tests/test_top_finops_chaos.py) + [`tests/test_v160_formal_and_chaos.py`](../../tests/test_v160_formal_and_chaos.py) + [`tests/test_v170_formal_and_chaos.py`](../../tests/test_v170_formal_and_chaos.py) + [`tests/test_v18_chaos_fuzz.py`](../../tests/test_v18_chaos_fuzz.py) + [`examples/collision-lab/metaswarm_sim.py`](../../examples/collision-lab/metaswarm_sim.py) | Deterministischer `256`-Op-Trace-Fuzzer + `1,670+` SSRF/HMAC- & Fencing-Durchläufe + `v1.9.0`-Fuzzer (Mandate/Verfassung/Rollback/Selbstheilung/Support/Knowledge) + `v1.8.0`-Fuzzer + Autopilot-/Recall-/Worktree-/PR-Proof-Fuzzer + Node-UI-XSS/Reducer-Fuzzer (`120` XSS-Payloads) + **6 OS-Worker-Prozesse** (`623` Ops, `0` Verstöße) + **50-Epics-/1.500-Karten-`--scale-bench`**. |

</details>

Führe die Verifikations-Suite lokal aus (siehe [docs/VERIFICATION.md](../../docs/VERIFICATION.md)):

```sh
python3 scripts/check_eos_invariants.py
python3 scripts/export_eos_tables_to_lean.py --check
python3 scripts/run_tlc.py --jar /path/to/tla2tools.jar --workers auto
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json
python3 examples/collision-lab/metaswarm_sim.py --scale-bench --json
python3 -m pytest -q tests/test_formal_tla.py tests/test_formal_lean.py tests/test_chaos_and_sim.py
```

[↑ Nach oben](#inhaltsverzeichnis)

---

## Agenten-Anweisungen, Betriebsregeln & Dashboard-Chat

Die Installation der Python-CLI allein genügt nicht — EOS ist ein **gemeinsamer Vertrag zwischen Menschen und Coding-Agenten**. Ohne klare Regeln in den Anweisungen deines Agenten fallen Agenten auf Chat-Erinnerung zurück, überspringen Checkpoints oder kollidieren bei Änderungen.

EOS liefert vier saubere, repo-unabhängige Anweisungsdateien unter [`instructions/`](../../instructions/) aus:

| Datei | Rolle | Verwendung |
| :--- | :--- | :--- |
| **[`instructions/EOS_AGENT_RULES.md`](../../instructions/EOS_AGENT_RULES.md)** | **Erforderlicher** EOS-Kernvertrag | In jedes EOS-Repo einbinden; definiert Rehydration, Karten, Checkpoints, atomare Sperren und Owner-Inbox-Disziplin. |
| **[`instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`](../../instructions/EPIC_DEVELOPMENT_DISCIPLINE.md)** | **Optionales** Engineering-Playbook | Passiv und ohne Kontextkosten installiert; deckt Spec-first-Design, Crucibles, formale Verifikation und schlanke Regelschichtung ab. |
| **[`instructions/AGENTS.example.md`](../../instructions/AGENTS.example.md)** | Starter-Vorlage für Repo-Regeln | In deine `AGENTS.md`, `CLAUDE.md` oder `.cursor/rules/eos.mdc` integrieren. |
| **[`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md)** | Onboarding-Prompt für bestehende Repos | In deinen Coding-Agenten einfügen, um EOS sauber einzuführen, ohne vorhandene Dokumente zu verschieben. |

### Regelvorrang & Konflikt-Linter (`epic.py check-rules`)

EOS überschreibt niemals deine bestehende `AGENTS.md`, `CLAUDE.md` oder persönliche IDE-Regeln. Es nutzt einen klaren **4-Ebenen-Vorrang-Stack** (`Lokale Host-Sicherheit` → `Mechanische EOS-Invarianten` → `Gemeinsamer Repo-Vertrag` → `Persönliche Benutzerregeln`) und liefert einen schreibgeschützten Linter mit, um widersprüchliche Regeln, zu große Always-on-Dateien oder doppelte Spec-Namen zu erkennen, bevor sie Drift verursachen ([Handbuch für Regeln & Konflikt-Linter](../../docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md)):

```sh
# Repo-Regeln sowie Epic-/Spec-Benennung prüfen (--strict für CI, --include-global für persönliche IDE-Regeln hinzufügen)
python3 eos/epic.py check-rules
~/.eos/bin/eos check-rules --repo /path/to/repo --include-global --strict
```

### Dashboard-Chat & rollender Speicher

- **Funktioniert out-of-the-box offline für `$0`:** Der Lokalmodus beantwortet Fragen und entwirft `[Approve & Apply]`-Vorschläge direkt aus dem Live-EOS-Zustand ohne API-Keys.
- **Eigenes Modell einbinden (`eos models`):** Behalte den `$0`-Lokalmodus bei oder konfiguriere benannte Profile für Ollama, LM Studio, OpenRouter, OpenAI, Anthropic, Gemini, DeepSeek, xAI / Grok, Groq, Mistral oder Custom OpenAI-Compatible (`12` Presets) in `0o600` `.eos-local/models.json` ausschließlich über Namen von Umgebungsvariablen — samt Fallback-Ketten und täglichen USD-Obergrenzen ([Handbuch für Modell-Routing](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md)).
- **Rollender Phasenverlauf:** Lange Konversationen bleiben schnell und durchsuchbar, indem abgeschlossene Phasen in kompakte lokale Übergabe-Zusammenfassungen versiegelt werden ([Benutzerhandbuch](../../docs/USER_GUIDE.md)).

[↑ Nach oben](#inhaltsverzeichnis)

---

## Komponierbare optionale Module & reine YAML-Blueprints

EOS funktioniert für normale Softwareprojekte sofort out-of-the-box ohne aktivierte optionale Module. Wenn du spezialisierte Workflows brauchst, kannst du jedes von acht abhängigkeitsfreien optionalen Modulen zuschalten (alle **standardmäßig deaktiviert** und per SHA-256 verifiziert):

- **`autopilot`** — Aktiviere deklarative Autopilot-Dispatch-Kadenzen sowie harte API-Budget-Caps und Fehler-Circuit-Breaker ([Handbuch für Autopilot, Reflexe & ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)).

- **`theory`** — Verfolge Hypothesen, Beweise, Widerlegungen und veraltete Prämissen in theoretischen Forschungs-Repos ([Handbuch für Forschung & Theorie](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md)).
- **`lean`** — Koordiniere 5–100+ Agenten beim Beweisen von Lean-4-Theoremen mit gesperrten Definitionen, disjunkten Blatt-Beweisdateien und automatischer Axiom-Prüfung ([Handbuch für Lean-4-Beweis-Swarms](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)).
- **`experiments`** — Führe AutoResearch-Optimierungsschleifen im Karpathy-Stil mit gesperrten Evaluationsskripten, Greedy-/Beam-Strategien und einem Append-Only-Leaderboard aus ([Handbuch für Experimente & AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).
- **`releases`** — Verwalte Release-Züge, automatische Changelogs, Schweregrad-Gates und Blameless Postmortems ([Handbuch für Releases & Postmortems](../../docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md)).
- **`ops`** — Betreibe CRM-Pipelines, Partner-/Investoren-Outreach und nicht-technische Business Operations in privaten, per `.gitignore` ausgeschlossenen Streams mit hartem PII-Commit-Schutz ([Handbuch für CRM & Business Operations](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md)).
- **`github_bridge`** — Synchronisiere gelabelte GitHub Issues idempotent in EOS-Karten und poste PR-Verifikationszusammenfassungen auf Basis von SHA-256-Nachweis-Hashes und `epic.py verify`-Quittungen ([Handbuch für IDE-Plugins & GitHub-Bridge](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)).
- **`trackers`** — Synchronisiere gefilterte aktive Working Sets aus Jira (inkl. ADF), Linear, Trello, Notion, Salesforce/HubSpot CRM und Generic JSON in schlanke, eingezäunte, PII-geschützte EOS-Karten und exportiere kompakte Verifikationsquittungen ([Tracker- & CRM-Bridge-Handbuch](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md)).

EOS enthält außerdem **25 wiederverwendbare Kartenvorlagen**, **9 Governance-Mandatsvorlagen**, **18 Multi-Karten-Schleifen-Blueprints**, **3 komponierbare & beschränkt-rekursive Starter-Workflows** (`research-to-spec`, `full-sdlc-delivery`, `iterative-refinement-loop`), **4 benannte Agenten-Teams** (`core_delivery`, `product_discovery`, `program_governance`, `research_lab`) und **12 optionale Spezialisten-Personas** (alles zu 100 % Opt-in über die CLI und das Dashboard-Menü **`+ Quick Add`**) sowie einen optionalen **UI-Highlight-Deck**-Builder ohne CDN ([Handbuch für Templates, Blueprints & Decks](../../docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) · [modules/README.md](../../modules/README.md)).

```sh
# Mit optionalen Modulen installieren oder aktualisieren
python /path/to/eos/scripts/install.py --destination /path/to/your-repo --with-module theory --with-module lean
python /path/to/eos/scripts/install.py --destination /path/to/your-repo --upgrade --with-module experiments

# Multi-Karten-Schleifen-Blueprint anwenden oder Theorie-Relationen abfragen
python eos/epic.py blueprint apply autoresearch --epic specs/EPIC_001_EXP --var metric_name=val_loss
REL="python eos/modules/theory/relations.py"
$REL relate S2-L2 derives_from S2-L1 --epic specs/EPIC_001_THY --note "uses Lemma 1"
$REL contested
```

[↑ Nach oben](#inhaltsverzeichnis)

---

## CLI-Spickzettel

Deine Coding-Agenten führen die meisten der folgenden Karten-Lebenszyklus-Befehle automatisch aus, sobald `eos/EOS_AGENT_RULES.md` eingebunden ist. Nutze diese Referenz immer dann, wenn du Dashboards starten, Arbeit direkt steuern, Gesundheits-/Sicherheitsprüfungen ausführen, Metaswarms verwalten oder Automatisierungen skripten möchtest.

### Dashboard, Multi-Repo-Portfolio & öffentlicher Export

```sh
# Schreibgeschütztes oder beschreibbares lokales Dashboard starten (strikt Loopback 127.0.0.1)
python3 eos/epic.py site serve --port 8765
python3 eos/epic.py site serve --writable --port 8765

# Mehrere Repositories in einem Multi-Repo-Portfolio-Umschalter bereitstellen
~/.eos/bin/eos site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765

# Statischen Single-File-HTML-Snapshot, Zero-CDN-Build-Replay + SVG-Karte oder öffentliches Fortschrittsportal nur mit Allowlist bauen
python3 eos/epic.py site build --out .eos-site/index.html
python3 eos/epic.py replay --out .eos-site/build-replay.html --svg-out .eos-site/build-replay.svg
python3 eos/epic.py site export-public --out ./public-status --with-embed
```

### Epic- & Karten-Lebenszyklus (was Agenten automatisch ausführen)

```sh
# Neues Epic initialisieren oder prüfen, was gerade bereit ist
python3 eos/epic.py init --epic specs/EPIC_001_APP --id EPIC_001_APP --title "Core App Launch"
python3 eos/epic.py ready --epic specs/EPIC_001_APP
python3 eos/epic.py brief S1-01 --epic specs/EPIC_001_APP

# Arbeitskarten, erstklassige Bugs anlegen oder doppelte Offline-IDs neu nummerieren
python3 eos/epic.py new S1-02 --epic specs/EPIC_001_APP --title "Implement auth middleware" --depends-on S1-01
python3 eos/epic.py bug --epic specs/EPIC_001_APP --title "Token refresh race" --severity P1
python3 eos/epic.py renumber S1-02 S1-09 --epic specs/EPIC_001_APP

# Atomar mit deklariertem Dateibesitz übernehmen (optional mit eigenem Geschwister-Worktree), kommentieren, zurückspulen (Rewind), freigeben, Backlog-Einträge hochstufen und Checkpoint setzen
python3 eos/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_001_APP --owns-paths src/app.py
python3 eos/epic.py claim S1-02 --agent antigravity-2 --epic specs/EPIC_001_APP --worktree auto
python3 eos/epic.py worktree list
python3 eos/epic.py rewind S1-02 --epic specs/EPIC_001_APP --reason "Retry cleanly with Negative Memory"
python3 eos/epic.py comment S1-01 --epic specs/EPIC_001_APP --by antigravity-1 --message "API contract verified"
python3 eos/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP
python3 eos/epic.py promote IDE-01 --from-epic specs/EPIC_001_IDE --to-epic specs/EPIC_001_APP
python3 eos/epic.py checkpoint --epic specs/EPIC_001_APP
python3 eos/epic.py recall "auth timeout"
python3 eos/epic.py verify S1-01 --epic specs/EPIC_001_APP --holdout
```

### Templates, Blueprints & Owner Inbox

```sh
# Integrierte Kartenvorlagen durchsuchen und anwenden (crucible, formal-verify, cold-eye-align, visual-qa, ...)
python3 eos/epic.py template list
python3 eos/epic.py new S2-01 --epic specs/EPIC_001_APP --template crucible --var topic="Auth Redesign"

# Atomare Multi-Karten-Schleifen-Blueprints durchsuchen und ausrollen (hardened-epic, product-onramp, breakthrough-discovery, dialectical-panel, ...)
python3 eos/epic.py blueprint list
python3 eos/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP --var feature="Billing API"
python3 eos/epic.py blueprint apply product-onramp --epic specs/EPIC_001_APP --var product="Billing API"
python3 eos/epic.py blueprint apply dialectical-panel --epic specs/EPIC_001_APP --var topic="Architecture Review"

# Optional komponierbare Workflows, benannte Agenten-Teams, dialektische Panels mit Menschen-Sitzen, begrenzte Schleifen & $0-Methodik-Empfehlungen aktivieren
python3 eos/epic.py teams list
python3 eos/epic.py workflow list
python3 eos/epic.py workflow plan research-to-spec --var topic="Architecture Review"
python3 eos/epic.py panel formats --json
python3 eos/epic.py methodology list --json
python3 eos/epic.py methodology recommend "stalled after 2 rewinds" --json
python3 eos/epic.py loop evaluate S1-03 --epic specs/EPIC_001_APP --passed --reason "Rubric >= 0.85"

# Menschliche Direktiven in _eos/OWNER_INBOX.md einreihen oder bestätigen
python3 eos/epic.py inbox list --epic specs/EPIC_001_APP
python3 eos/epic.py inbox add --epic specs/EPIC_001_APP --author owner --message "Ship billing migration before dark mode"
python3 eos/epic.py inbox ack INBOX-001 --epic specs/EPIC_001_APP --by antigravity-1
```

### Metaswarm-Board, Reservierungen, Pause / Resume & Absturzwiederherstellung

```sh
# Live-Präsenz prüfen, Board-Threads lesen/durchsuchen und IDE-übergreifende oder direkte Epic-Nachrichten posten
python3 eos/epic.py board status
python3 eos/epic.py board presence
python3 eos/epic.py board read --limit 20
python3 eos/epic.py board search "schema"
python3 eos/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-02 --message "Ready for S2?"
python3 eos/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_APP --kind directive --priority high --message "Prioritize auth fix"
python3 eos/epic.py board watch --agent program-lead --wake-on-message --timeout 300
python3 eos/epic.py wait-card S1-01 --epic specs/EPIC_001_APP --timeout 120

# Noch nicht erstellte Epic-Nummern, Karten-IDs oder Dateipfade atomar reservieren
python3 eos/epic.py board reserve epic --agent antigravity-coord
python3 eos/epic.py board reserve path src/api/auth.py --agent antigravity-coord
python3 eos/epic.py board reservations
python3 eos/epic.py board unreserve path:src/api/auth.py --agent antigravity-coord

# Notfall-Pause / Resume, reaktives Warten auf Pause, zerstörungsfreies Board-Archiv & Git-Sync
python3 eos/epic.py board pause --message "Hold for schema review"
python3 eos/epic.py board watch --agent antigravity-1 --timeout 60
python3 eos/epic.py board resume --message "Schema approved"
python3 eos/epic.py board archive --confirm --reason "End of Wave 1"
python3 eos/epic.py board sync

# Blockierte Sperren prüfen (schreibgeschützt), begrenzte Dirty-Worktree-Diffs anzeigen oder abgestürzte Sperren bereinigen/zurückholen
python3 eos/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP
python3 eos/epic.py diff S1-01 --epic specs/EPIC_001_APP
python3 eos/epic.py reclaim --sweep --epic specs/EPIC_001_APP
python3 eos/epic.py sentinel set wave-1 --status READY --ci-green
python3 eos/epic.py sentinel check wave-1
```

### Gesundheitsprüfungen, Validierung, Regel-Linting & Upgrades

```sh
# Post-Upgrade Doctor (standardmäßig schreibgeschützt; Opt-in --fix-gitignore / --clean-junk / --ack)
python3 eos/epic.py doctor
python3 eos/epic.py doctor --fix-gitignore --clean-junk
python3 eos/epic.py doctor --ack

# Policy Studio, KI-Verfassung Schicht 0.5, Blockierende Entscheidungen, Knowledge Factory, Wait-Human & Reversibles Archiv
python3 eos/epic.py mandate templates --json
python3 eos/epic.py mandate constitution --json
python3 eos/epic.py decide list --status pending --json
python3 eos/epic.py knowledge check --epic specs/EPIC_001_APP --json
python3 eos/epic.py wait-human S1-01 --epic specs/EPIC_001_APP --kind external_access --reason "Need staging API key"
python3 eos/epic.py archive S1-05 --epic specs/EPIC_001_APP --actor owner --reason "Deferred"
python3 eos/epic.py guard check-cmd "pytest -q" --json
python3 eos/epic.py guard freeze src/ --reason "Focused fix"
python3 eos/epic.py skills context-bill --json
python3 eos/epic.py service render --json

# Strikte Epic-Validierung, PR Proof Gate, Opt-in-Plan-/QA-Gates, Quittungen, Nachweisaktualität, Backlog-Abgleich, Datenschutzprüfungen, Dependency-Hygiene & Regel-Linter
python3 eos/epic.py validate --strict --epic specs/EPIC_001_APP
python3 eos/epic.py check-pr --strict
python3 eos/epic.py plan-gate status S1-01 --epic specs/EPIC_001_APP
python3 eos/epic.py qa-gate status S1-01 --epic specs/EPIC_001_APP
python3 eos/epic.py deps list
python3 eos/epic.py deps check --scan-imports
python3 eos/epic.py digest --weekly --days 7
python3 eos/epic.py verify S1-01 --epic specs/EPIC_001_APP -- pytest -q
python3 eos/epic.py stale --strict --check-backlog
python3 eos/epic.py stale --backfill
python3 eos/epic.py check-privacy --strict
python3 eos/epic.py privacy posture --json
python3 eos/epic.py audit-public --strict --json
python3 eos/epic.py privacy install-hook --pre-commit --pre-push
python3 eos/epic.py new --private --auto-id --title "Capture note" --scope "Draft" --acceptance "Reviewed" --json
python3 eos/epic.py backlog hygiene --json
python3 eos/epic.py bulk --all-epics --json
python3 eos/epic.py personas catalog --json
python3 eos/epic.py snapshot api-rates --epic specs/EPIC_001_APP --from-file /tmp/rates.json --format json --card S1-01
python3 eos/epic.py check-rules --strict
python3 eos/epic.py sim-lab --json
python3 eos/eos_sim.py --suite extended --json

# 10-Sekunden-Repo-Onboarding, sicher installieren/aktualisieren oder globale vertrauenswürdige CLI (~/.eos/trusted/) auffrischen
python3 eos/epic.py init --dry-run
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --upgrade
python3 /path/to/eos/scripts/install_global.py --upgrade
```

### Zero-Trust-Sicherheit, Gerätebudgets, Sandbox & Team-Governance

```sh
# Jedes externe Repo über deine schreibgeschützte globale vertrauenswürdige CLI prüfen, BEVOR du es in einer KI-IDE öffnest
~/.eos/bin/eos verify-repo --strict --repo /path/to/external-repo

# Trust-Policy, Geräte-Hardwareprofil, Live-Terminal-Control-Room, FinOps-Leaderboard & -Ingestion sowie Docker-Sandbox prüfen
~/.eos/bin/eos trust status --repo /path/to/external-repo
~/.eos/bin/eos device detect
python3 eos/epic.py top --once --json
python3 eos/epic.py top --portfolio
~/.eos/bin/eos usage show --repo /path/to/your-repo
~/.eos/bin/eos usage show --card S1-01 --repo /path/to/your-repo
python3 eos/epic.py usage ingest --tool all --since 48 --dry-run
python3 eos/epic.py usage otlp-listen --host 127.0.0.1 --port 4318 --json-status
python3 eos/epic.py usage leaderboard --share-card
python3 eos/epic.py bakeoff compare ../wt-a ../wt-b --card S1-01 --epic specs/EPIC_001_APP
~/.eos/bin/eos sandbox status --repo /path/to/external-repo
~/.eos/bin/eos sandbox reviewer --dry-run --repo /path/to/external-repo

# Optionale Remote-Git-CAS-Leases (standardmäßig deaktiviert; aktivieren über leases.remote_enabled: true)
python3 eos/epic.py lease status S1-01 --epic specs/EPIC_001_APP

# Multi-User-Einladungen, Mitwirkenden-Bewerbungen und Mitgliederverwaltung
python3 eos/epic.py team invite --github bob --handle bob --role member
python3 eos/epic.py team applications
python3 eos/epic.py team kick bob --reason "Rotating access"
```

### Nativer MCP-Server, Master Orchestrator & optionale Module

```sh
# Least-Privilege-MCP-Konfiguration für Claude, Antigravity, Cursor, Devin, OpenCode, Cline, Roo Code, Zed, Goose, Amp, OpenClaw oder VS Code ausgeben oder per stdio bereitstellen
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client antigravity
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client devin
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client opencode
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client zed
~/.eos/bin/eos mcp serve --repo /path/to/your-repo --profile cos
~/.eos/bin/eos mcp serve --repo /path/to/your-repo --transport http --host 127.0.0.1 --port 8768 --profile owner_readonly

# Outer-Loop des Master Orchestrators (Status, Policy-Obergrenze, Watchdog-Tick, Konfliktentscheidung, Skeptic QA)
python3 eos/epic.py orchestrator status
python3 eos/epic.py orchestrator policy
python3 eos/epic.py orchestrator tick --json
python3 eos/epic.py orchestrator skeptic --solo --json

# Optionale Module (sofern per --with-module aktiviert), signierte Webhooks, IDE-Plugins & UI-Highlight-Decks
python3 eos/epic.py autopilot status --json
python3 eos/epic.py autopilot budget --json
python3 eos/epic.py reflex eval --dry-run --json
python3 eos/epic.py skills list --json
python3 eos/epic.py skills catalog list --json
python3 eos/epic.py models status --json
python3 eos/epic.py personas list --json
python3 eos/epic.py kill-switch status --json
python3 eos/epic.py acp serve --mode readonly --exclude-private
python3 eos/epic.py dispatch --epic specs/EPIC_001_APP --dry-run --json
python3 eos/epic.py notify status
python3 eos/epic.py notify test --dry-run
python3 eos/epic.py gh format-pr-comment --epic specs/EPIC_001_APP --cards S1-01
python3 eos/epic.py gh work-issue 42 --epic specs/EPIC_001_APP --issue-json issue.json --fork --dry-run
python3 eos/epic.py gh check-pr --strict
python3 eos/epic.py sync plan --provider jira --epic specs/EPIC_001_APP --from-file jira-working-set.json
python3 eos/epic.py sync plan --provider sentry --epic specs/EPIC_001_APP --from-file sentry-events.json
python3 eos/epic.py sync export-status --provider jira --epic specs/EPIC_001_APP
python3 /path/to/eos/scripts/install_plugin.py --target antigravity --dry-run
python3 eos/epic.py lean status --epic specs/EPIC_001_LEN
python3 eos/epic.py exp leaderboard --epic specs/EPIC_001_EXP
python3 eos/epic.py rel gate-check REL-01 --epic specs/EPIC_001_REL
python3 eos/epic.py ops due --days 14
python3 eos/epic.py showcase build --epic specs/EPIC_001_APP --images-dir docs/images
```

[↑ Nach oben](#inhaltsverzeichnis)

---

## Dokumentation & Beispiele

- **[docs/FAQ.md](../../docs/FAQ.md)** — Häufig gestellte Fragen (`93` F&A) zu `v1.9.4` (optionales Modell-Routing `eos models` + OpenRouter, Opt-in-Kataloge für externe Skills & `.claude/agents`-Importer, Stream-bezogener Skeptic & `--override-skeptic`, eigenes `card_id_prefix`, `$0` `wait-card`, standardisierte 3-stufige `push_policy` mit Standard `no_push` + `RL-10`, umkehrbarer Papierkorb mit `Undo`), `v1.9.3` (haltungsbewusster Datenschutz `repo_posture`, `PRIV-06`, `eos audit-public` & `< 3s`-Fast-Path-Carding), `v1.9.1` (`eos guard`, `eos service`, Auto-Sentinels, Turnstile-Formular, `gstack`), Zero-Tax-Governance `v1.9.0`, Standard-KI-Verfassung (`Layer 0.5`), Policy Studio & kausalem Rollback, Autopilot v2 (`3A–3D`), `support@epicos.dev`-Support-Control-Plane & Loopback-HTTP-MCP, Git-nativer Knowledge Factory & `O(N)`-GraphRAG, Posteingang & Dual-E-Mail-Bridge, `/eos-design` & `/eos-govern`, Kollisionen, Abstürzen, Sicherheit, MCP/ACP, Budgets, Tracker-Sync, Conversation-Forking, Kosten und Lizenzierung
- **[docs/handbooks/README.md](../../docs/handbooks/README.md)** — **45 Schritt-für-Schritt-Betriebshandbücher:**
  - *Koordination, Lebenszyklus, Support, Worktrees & Swarms:* [Workflows, Teams, Personas & dialektische Panels](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md) · [Quality Gates, Remote-Leases & Contributor-Fork-Modus](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md) · [Breakthrough Discovery & dialektische Panels](../../docs/handbooks/BREAKTHROUGH_DISCOVERY_HANDBOOK.md) · [Modell-Routing & API-Keys](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md) · [Hintergrunddienste & Autostart (`eos service`)](../../docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md) · [Autonomer Projektlebenszyklus](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md) · [Community- & Support-Control-Plane](../../docs/handbooks/COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md) · [Git-native Knowledge Factory](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md) · [Posteingangs-Triage & Dual-E-Mail-Bridge](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) · [Lokaler Metaswarm](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [Autopilot, Reflexe & ACP (`v1.7.0`)](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md) · [Worktree & `eos rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md) · [Terminal Control Room & FinOps](../../docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md) · [Recall, Trigger & Bake-offs (`v1.6.0`)](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md) · [Power-Workflows (`v1.5.0`)](../../docs/handbooks/POWER_WORKFLOWS_HANDBOOK.md) · [Program Orchestrator](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md) · [Multi-User-Admin](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md) · [Master Orchestrator](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md) · [Chief of Staff MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Cloud-Worker & Sandbox](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [Community-Swarm-Portal](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)
  - *Ökosystem-Bridges, Tracker & Plugins:* [Webhooks & Automatisierungs-Bridges](../../docs/handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md) · [IDE-Plugins & GitHub-Bridge](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md) · [Tracker- & CRM-Bridge](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md) · [OpenResearch & wissenschaftliche Swarms](../../docs/handbooks/OPENRESEARCH_AND_SCIENTIFIC_SWARMS_HANDBOOK.md)
  - *Engineering, Design, SRE & Qualität:* [PR Proof Packets & Trust](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md) · [Cross-Model-Verifikation & Skeptic](../../docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md) · [Rigorose Designmethodik (`/eos-design`)](../../docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md) · [Hot-Path-Profiling & Speedup](../../docs/handbooks/HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md) · [SRE & Incident Ops](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md) · [Best Practices & Crucibles](../../docs/handbooks/EOS_BEST_PRACTICES_HANDBOOK.md) · [Formale Verifikation](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) · [Incident & Recovery](../../docs/handbooks/INCIDENT_AND_RECOVERY_RUNBOOK.md) · [Bestehendes Repo übernehmen](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md) · [Regeln & Konflikt-Linter](../../docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md) · [Demo Project & Collision Lab](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)
  - *Templates, Module & Domains:* [Templates, Blueprints & Decks](../../docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) · [Eigene Module](../../docs/handbooks/CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md) · [Releases & Postmortems](../../docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md) · [Forschung & Theorie](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md) · [Experimente & AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md) · [Lean-4-Beweis-Swarms](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md) · [CRM & Business Operations](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md) · [Wissensbasis & Nicht-Code-Repos](../../docs/handbooks/KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md) · [Autonome Bot-Flotte & Company Ops](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)
- **Zentrale Referenzdokumente:** [QUICKSTART.de.md](QUICKSTART.de.md) · [Plattform-Architekturkarte](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [Vergleichsmatrix](../../docs/COMPARISON_MATRIX.md) · [Agenten-Berechtigungen & Grok Bot](../../docs/AGENT_PERMISSIONS.md) · [Dry-Run-Prompt](../../instructions/DRY_RUN_PROMPT.md) · [Get-Started-Prompt](../../instructions/GET_STARTED_PROMPT.md) · [Vokabular](../../docs/VOCABULARY.md) · [Installation](../../docs/INSTALLATION.md) · [Benutzerhandbuch](../../docs/USER_GUIDE.md) · [Architektur](../../docs/ARCHITECTURE.md) · [Sicherheitsmodell](../../SECURITY.md) · [Verifikation](../../docs/VERIFICATION.md) · [Docs Style Guide](../../docs/DOCS_STYLE_GUIDE.md) · [CLA](../../CLA.md) · [CHANGELOG.md](../../CHANGELOG.md) (`v0.1.0` → `v1.10.0`)
- **Beispiele & Spielwiesen:** [Demo Project](../../examples/showcase-demo/README.md) · [Collision Lab](../../examples/collision-lab/README.md) · [Cloudflare-Turnstile-Kontaktformular](../../examples/integrations/cloudflare-turnstile-contact-form/README.md) · [SuperPlane × Verified by EOS](../../examples/integrations/superplane-verified-by-eos.md) · [Devin-Integrationsleitfaden](../../examples/integrations/devin-eos-integration.md) · [OpenCode](../../examples/integrations/opencode-eos-integration.md) · [OpenHands](../../examples/integrations/openhands-eos-integration.md) · [Cline & Roo Code](../../examples/integrations/cline-roo-eos-integration.md) · [Factory & Jules](../../examples/integrations/factory-and-jules.md) · [Repomix, DeepWiki & LangGraph](../../examples/integrations/code-graph-repomix-deepwiki-langgraph.md) · [Alook & Discord Factory](../../examples/integrations/alook-and-discord-factory.md) · [The Harness & ACP](../../examples/integrations/the-harness-and-acp.md) · [Sentry- & CI-Bug-Aufnahme](../../examples/integrations/sentry-ci-bug-intake.md) · [Code-Graph-Bridges](../../examples/integrations/code-graph-eos-bridges.md) · [Weitere Clients (Welle-2-Rezepte)](../../examples/integrations/wave2-clients-eos-setup.md) · [Zero-Trust-Sandbox](../../examples/zero-trust-sandbox/README.md) · [GitHub-Actions-CI-Vorlagen](../../examples/ci/README.md) · [Tracker-Sync-Rezepte](../../examples/integrations/trello-linear-salesforce-sync.md) · [Integrations-Rezepte](../../examples/integrations/mobile-approval-relay.md) · [Worktrees](../../examples/worktrees/README.md) · [Module](../../modules/README.md) · [Formaler CI-Workflow](../../.github/workflows/formal.yml)

[↑ Nach oben](#inhaltsverzeichnis)

---

## Betriebsgrenzen

EOS ist ein lokales, Git-natives Workflow-, Nachweis- und Koordinationswerkzeug — kein gehostetes Multi-Tenant-SaaS und kein verteilter Job-Scheduler. Einzelne Schreibvorgänge am Zustand sind unter POSIX-Dateisperren absturzsicher atomar, während Datei-übergreifende Checkpoints koordinierte Single-Writer-Updates bleiben. Das lokale Dashboard bindet strikt an Loopback (`127.0.0.1` / `localhost` / `::1`) und läuft standardmäßig schreibgeschützt, sofern du nicht `--writable` für die CSRF-geschützte Human Control Plane übergibst ([Architektur](../../docs/ARCHITECTURE.md) · [Sicherheitsmodell](../../SECURITY.md)).

[↑ Nach oben](#inhaltsverzeichnis)

---

## Wie EOS entstanden ist

EOS wurde nicht am Reißbrett entworfen — es entstand aus etwa einem Jahr intensiven, praktischen agentischen Codings mit rund **15 Millionen Zeilen Code** über **Cursor, Claude Code, Codex** und **Antigravity** hinweg in Enterprise-Anwendungen, Consumer-Apps und persönlichen Forschungsprojekten. Auf diesem Weg bin ich frontal gegen jede Wand gelaufen, auf die Teams bei KI-Coding-Agenten stoßen: Context Rot, vergessene Entscheidungen, veraltete „Done“-Behauptungen, verlorene Fäden über Sessions hinweg und parallele Agenten, die sich gegenseitig die Arbeit überschreiben.

Zuerst habe ich das EOS-Kartensystem gebaut, um Spec-driven Development über lange Agenten-Sessions hinweg diszipliniert zu halten, und diese Muster anschließend in diesem eigenständigen EOS-Repository formalisiert. Sobald das Kern-Repo stand, begann ich, **EOS zu nutzen, um EOS selbst weiterzuentwickeln und zu verbessern**. Aus genau dieser Dogfooding-Schleife sind die Git-gesteuerten Metaswarm-Fähigkeiten von EOS entstanden — sie machen getrennte Swarms in separaten Chats innerhalb von Antigravity (zusammen mit IDE-übergreifenden Sessions in Claude Code, Codex und Cursor) zu koordinierten Teams, die Live-Sperren, Append-Only-Entscheidungen, hashgebundene Nachweise und automatisierte Review-Gates auf derselben Codebasis teilen.

[↑ Nach oben](#inhaltsverzeichnis)

---

## Mitwirken, Sicherheit & Multi-Agent-Credits

Du hast eine Idee, einen Feature-Wunsch oder einen Fehlerbericht? Beteilige dich in den [GitHub Discussions](https://github.com/novaspivack/eos/discussions), eröffne einen Bericht in den [GitHub Issues](https://github.com/novaspivack/eos/issues) oder sende private Support- und Sicherheitsanfragen an **[support@epicos.dev](mailto:support@epicos.dev)** (geleitet ins private `support_public_quarantined`-Backoffice von EOS). Pull Requests aus der Community sind herzlich willkommen — siehe **[CONTRIBUTING.md](../../CONTRIBUTING.md)** und **[SECURITY.md](../../SECURITY.md)**.

### Multi-Agent-Herkunft (Provenance)

EOS wird von **Nova Spivack** entwickelt und gepflegt und aktiv mittels EOS selbst in Multi-Agenten- und IDE-übergreifenden Workflows **gedogfooded**. Neben menschlicher Architektur, Design und Review durch Nova Spivack wurde EOS kollaborativ über mehrere KI-Coding-Agenten und IDEs hinweg entwickelt:

1. **Antigravity** — Primärer Builder & Multi-Agenten-Metaswarm-Orchestrator über EOS `v0.1` → `v1.10.0` (Kern-Engine, `12` optionale Spezialisten-Personas + `4` benannte Agenten-Teams + `3` komponierbare & beschränkt-rekursive Starter-Workflows + `epic.py workflow`/`teams`/`panel`/`loop evaluate`/`methodology` + `/eos-panel` & `/eos-flow` [`16` Slash-Befehle / `17` Skills] + `product-onramp` + automatisches `docs/REPO_MAP.md`-Briefing, Autopilot-Routing für Personas/Modelle/kognitive Methodiken + `awaiting:`-Human-Gate-Sicherheit + `--kind consult` + Gherkin-AC + `docs_sync`, `PreToolUse`-Karten-Guard + `--auto-link` + Stream-Anreicherung, `$0` `backlog hygiene` + standardmäßig per Dry-Run ausgeführte `bulk`-Karten-Ops, `breakthrough-discovery` + `dialectical-panel`, optionaler Pro-Aufgabe-Modell-Router & OpenRouter + Opt-in-Kataloge für externe Skills + Stream-bezogener Skeptic & eigene Präfixe + `$0` `wait-card` + dreistufige `push_policy` + optionale Remote-Git-CAS-Leases + Approved-Base-PR-Proof + signierte Build-Provenance + schlüsselfertiger `gh work-issue`/Fork-Koordinator + Opt-in-Plan-/QA-/Compliance-/Human-Review-Gates + Reviewer-Sandbox + wöchentlicher `$0`-Digest + `related_repos` & Offline-first-`deps check`, haltungsbewusster Datenschutz & `eos audit-public` + `< 3s`-Fast-Path-Carding, `v1.9.1` Roto-Rooter-Härtung, `eos guard` + `/freeze`, Auto-Sentinels, `eos service`, Turnstile-Formular, `garrytan/gstack` MIT-Interop, `63` Lean-4-Module / `550` öffentliche Theoreme, `10` TLA+, `69` MCP-Tools über `5` Profile, `16` `--client`-Presets, `12` LLM-Presets, `19` Doctor-Checks, `45` Handbücher, `93` F&A, `2,379` UI-Schlüssel, `25` Kartenvorlagen / `9` Mandatsvorlagen / `18` Blueprints & `12`-Szenarien-Sim-Lab; sowie `v1.9.0` KI-Verfassung `Layer 0.5`, Policy Studio, Autopilot v2 `3A–3D` & Kausales Rollback, `support@epicos.dev`, Knowledge Factory `KFL`/`DEC`, `v1.8.0` `eos intake`, `eos_factory.yaml`, `/eos-design`, `DOC-18`, `v1.7.0` `autopilot`, `eos dispatch`, Kill-Switch `<= 5s`, `eos reflex`, `eos skills`, `eos acp serve`, `eos recall`, `wake_on:`, `eos bakeoff`, `Verified by EOS` und `eos rewind`).
2. **Claude Code** — IDE-übergreifende Co-Entwicklung, Beiträge zum optionalen Theory-&-Reasoning-Modul und Multi-Session-Tests.
3. **Codex** — IDE-übergreifende Koordinationstests, CLI-Verfeinerung und Code-Reviews.
4. **Grok Build (ehemals Cursor)** — IDE-übergreifende Koordinationstests, Workspace-Integration und UI-Iteration.

[↑ Nach oben](#inhaltsverzeichnis)

---

## Lizenz

EOS ist **dual-lizenziert** (`Copyright (c) 2026 Nova Spivack`): Open Source unter der **[GNU Affero General Public License v3.0 (AGPL-3.0)](../../LICENSE)**, mit verfügbaren **kommerziellen Lizenzen** für Organisationen, die nicht-AGPL-, OEM- oder Enterprise-Bedingungen benötigen.

- **Kostenlos für persönliche und kommerzielle Projekte:** Einzelpersonen, Forschende, Startups und Unternehmen können EOS frei als Entwicklungs-/Workflow-Werkzeug in persönlichen oder kommerziellen Repositories installieren und nutzen — das Ausführen von `eos/epic.py` zur Verwaltung deines Repos macht deinen eigenen Anwendungscode **nicht** zu AGPL.
- **Copyleft-Schutz gegen geschlossene Forks & gehostetes SaaS:** Jeder, der eine modifizierte Version von EOS verbreitet oder eine modifizierte Netzwerk-/SaaS-Version von EOS unter der Open-Source-Lizenz betreibt, muss den vollständigen Quellcode seiner Änderungen unter AGPL-3.0 veröffentlichen.
- **Kommerzielle Lizenzen:** Separate kommerzielle Lizenzen (für nicht-AGPL-Enterprise-Bedingungen, OEM-Einbettung, proprietäre Derivate oder gehostete kommerzielle Angebote) sind über Nova Spivack erhältlich.
- **Externe Beiträge (`CLA.md`):** Externe Pull Requests erfordern die Zustimmung zum verständlich formulierten **[Contributor License Agreement (`CLA.md`)](../../CLA.md)** (du behältst das Urheberrecht an deinem Beitrag und gewährst Urheber- und Patentrechte unter `AGPL-3.0`, jeder anderen Open-Source-, Source-Available- oder Fair-Source-Lizenz sowie unter kommerziellen oder proprietären Lizenzbedingungen). Siehe **[CONTRIBUTING.md](../../CONTRIBUTING.md)** für Details.

[↑ Nach oben](#inhaltsverzeichnis)
