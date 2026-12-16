<!-- cns-i18n-source: QUICKSTART.md -->
<!-- cns-i18n-source-sha256: 549c69a0ff0016010762f986ef9b18b9c3e3a433cf9b41373068d8c45816981d -->

# SwarmCNS™-Schnellstart (2 Minuten — `v2.5.0`)

> [!TIP]
> **🌐 Einstiegssprachen (8):** 🇺🇸 [English](../../QUICKSTART.md) · 🇨🇳 [简体中文](QUICKSTART.zh-CN.md) · 🇯🇵 [日本語](QUICKSTART.ja.md) · 🇰🇷 [한국어](QUICKSTART.ko.md) · 🇪🇸 [Español](QUICKSTART.es.md) · 🇧🇷 [Português](QUICKSTART.pt-BR.md) · 🇩🇪 **Deutsch** · 🇫🇷 [Français](QUICKSTART.fr.md)
>
> *Diese 8 Seiten sind das mehrsprachige Einstiegsportal für den schnellen Start — die interaktive **SwarmCNS-Dashboard-UI** selbst unterstützt **14 Sprachen** (einschließlich Arabisch & Hebräisch RTL) unter **Einstellungen → Sprache**.*

> **SwarmCNS ist das agentische Nervensystem.**
> **Eine bahnbrechende plattformübergreifende Koordinationsschicht für KI-Agenten und Swarms.**

**Bringe die KI-Coding-Agenten, für die du bereits bezahlst, in unter zwei Minuten auf ein neues Niveau — ohne Cloud-Server, ohne Datenbank und ohne verpflichtende API-Keys.** Deine Coding-Modelle und IDEs sind die **Gehirne**; **SwarmCNS (CNS)** (`pip install swarmcns`, CLI: `cns` / `scns` / `swarmcns`) verbindet sie in einfachen Git-Dateien direkt in deinem Repository und gibt isolierten Agenten über Chats, IDEs und Rechner hinweg ein gemeinsames Gedächtnis, lokale `$0`-Reflexe, kollisionsfreie Koordination und Sicherheits-Homöostase. **Schlanker Kern als Standard — starte mit `cns init --profile light` oder `full` und ergänze Cross-Model-Verifikation (`Writer != Auditor`), Personas, Teams, komponierbare Workflows, Panels, Gates und Modell-Routing nur per Opt-in.** Dieser Leitfaden richtet sich sowohl an Erstnutzer, die das mitgelieferte Showcase ausprobieren möchten, als auch an Entwicklerinnen und Entwickler, die einen der SwarmCNS-Workflows einrichten (siehe [CHANGELOG.md](../../CHANGELOG.md#250--2026-12-16) für die Release Notes zu `v2.5.0`).

> [!NOTE]
> Die [englische Version (`QUICKSTART.md`)](../../QUICKSTART.md) ist die maßgebliche Quelle; Verbesserungen per Pull Request durch Muttersprachler sind herzlich willkommen.

> **Voraussetzung:** Dein Projekt muss ein **Git-Repository** (`git init`) mit **Python 3.10+** und `PyYAML` unter macOS oder Linux sein.
>
> **Auf dem Laufenden bleiben (optional, keine Telemetrie):** [Installation registrieren & Mailingliste beitreten](https://updates.swarmcns.ai) (oder den [Ankündigungs-Atom-Feed](https://updates.swarmcns.ai/feed.atom) abonnieren). Die Registrierung ist auch jederzeit im Dashboard unter **Einstellungen → Allgemein** verfügbar.

## Inhaltsverzeichnis

1. [Option A: Automatisierte Einrichtung mit deinem Coding-Agenten (Empfohlen)](#1-option-a-automatisierte-einrichtung-mit-deinem-coding-agenten-empfohlen)
2. [Option B: Manuelle Einrichtung & Installationsoptionen](#2-option-b-manuelle-einrichtung--installationsoptionen)
3. [Grundlegender Tag-1-Workflow](#3-grundlegender-tag-1-workflow)
4. [Mitgelieferte Demo testen & sichere Upgrades](#4-mitgelieferte-demo-testen--sichere-upgrades)
5. [Schnellstart-Runbooks (alle 8 Haupt-Workflows)](#5-schnellstart-runbooks-alle-8-haupt-workflows)
6. [CLI-Spickzettel](#6-cli-spickzettel)

---

## 1. Option A: Automatisierte Einrichtung mit deinem Coding-Agenten (Empfohlen)

Wähle dein Komfortniveau — vom **100 % reversiblen Probelauf** auf einer isolierten Kopie deines Repos bis zur vollständigen Einrichtung in einem **neuen** oder **bestehenden** Repository. Öffne **einen beliebigen** KI-Coding-Agenten (**Antigravity, Claude Code, Codex, Grok Build (ehemals Cursor), Windsurf oder Gemini CLI**) in deinem Git-Repository und füge eine Zeile ein:

### Risikofreier Probelauf an deinem eigenen Repo *(100 % reversibel)*

Klont dein Repo in einen isolierten Geschwisterordner (`../<repo>-eos-trial`), richtet die vollständige `cns/`-Laufzeitumgebung und repo-lokale Agentenregeln in dieser Testkopie ein, startet das Live-Dashboard auf *deiner* echten Codebasis und **verändert niemals dein ursprüngliches Repo, den `main`-Branch oder globale IDE-Dateien** (vollständiges Playbook: **[instructions/DRY_RUN_PROMPT.md](../../instructions/DRY_RUN_PROMPT.md)**):

```markdown
Do a zero-risk, reversible SwarmCNS dry run on this repo by reading and following https://raw.githubusercontent.com/swarmcns/swarmcns/main/instructions/DRY_RUN_PROMPT.md (or `instructions/DRY_RUN_PROMPT.md` in my local SwarmCNS checkout).
```

Wenn du mit dem Ausprobieren fertig bist, kannst du die Testumgebung in einem Schritt in dein echtes Repo übernehmen oder `../<repo>-eos-trial` spurlos löschen.

### In deinem Repo installieren *(neues Repo, bestehendes Repo oder Upgrade)*

Liest **[instructions/GET_STARTED_PROMPT.md](../../instructions/GET_STARTED_PROMPT.md)**, prüft Regelkonflikte (`check-rules` / `doctor`), bevor auch nur eine einzige Datei geändert wird, bittet um deine Freigabe für den zugeschnittenen Einrichtungsplan, umschließt angehängte Regeln mit reversiblen `<!-- cns:start --> ... <!-- cns:end -->`-Markierungen (saubere Single-Commit-Installation), verifiziert alles, erinnert dich daran, deinen Dashboard-Server zu starten bzw. neu zu starten, und endet mit einem interaktiven 5-Optionen-Menü für die nächsten Schritte:

```markdown
Set up this repo to use SwarmCNS by reading and following https://raw.githubusercontent.com/swarmcns/swarmcns/main/instructions/GET_STARTED_PROMPT.md (or `instructions/GET_STARTED_PROMPT.md` in my local SwarmCNS checkout).
```

[↑ Nach oben](#inhaltsverzeichnis)

---

## 2. Option B: Manuelle Einrichtung & Installationsoptionen

Jede Installation kopiert die **vollständige SwarmCNS-Laufzeitumgebung** (`cns/`), Agentenregeln (`CNS_AGENT_RULES.md`, `EPIC_DEVELOPMENT_DISCIPLINE.md`), Vorlagen, Blueprints und Dashboard-Assets, ohne jemals deine bestehende `AGENTS.md` zu überschreiben oder die eigenen `specs/` oder `examples/` von SwarmCNS mitzukopieren:

| Installationsbefehl | Was installiert wird | Am besten geeignet für |
| :--- | :--- | :--- |
| Einfache Installation (`--destination <repo>`) | Vollständige SwarmCNS-Laufzeit, Regeln, Vorlagen, Blueprints und Dashboard (keine Beispielkarten) | Bestehende Repos oder Teams, die direkt echte Epics anlegen wollen |
| 10-Sekunden-`cns init` (`uvx swarmcns init [--profile light\|full]`) | Sicheres schreibgeschütztes Repo-X-Ray (`--scan-todos` opt-in, mehrsprachige Profiler-Hinweise), `--profile light` (minimaler Kern; reversibles `cns upgrade-profile`) oder `--profile full`, reversible `<!-- cns:start -->`-Markierungen für 13 Clients (inkl. Gemini CLI), strikte `[y/N]`-Opt-in-Zustimmung für Hintergrunddienste, `--trial`, `--uninstall` | Schnellstes Zero-Config-Onboarding über PyPI / `uvx` |
| Starter-Installation (`--with-starter`) | Vollständige SwarmCNS-Laufzeit + ein 4-Karten-Beispiel-Epic zum Einstieg (`specs/EPIC_000_CNS`) und Starter-`specs/CNS_HOME.md` | Erstes Kennenlernen oder brandneue Sandbox-Repos |
| Domain-Module (`--with-module <name>`) | Wiederholbare Opt-in-Module: `autopilot`, `experiments`, `github_bridge`, `lean`, `ops`, `releases`, `theory`, `trackers` | Spezialisierte Forschungs-, GitHub-Issues/PR-Sync-, Jira/Linear/Trello/Notion/CRM/Sentry/CI-Working-Set-, Beweis-, Release- oder Ops-Workflows |
| Globale vertrauenswürdige CLI (`scripts/install_global.py`) | Schreibgeschütztes `~/.cns/trusted/` + `~/.cns/bin/cns`-Launcher | Multi-Repo-Portfolio-Modus & Zero-Trust-Verifikation externer Repos |
| PyPI-CLI-Paket (`pip install swarmcns`) | Eigenständige Befehle `cns` und `cns-mcp` (standardmäßig mit dem kompakten 20-Tool-Profil `core`; übergebe `--profile cos` oder `full`) im `PATH` mit Zero-Trust-Importisolation | Sofortige CLI, MCP-Server (`uvx` / `cns-mcp`), `$0` `cns sim-lab` sowie Hermes- / MCP-Registry-Clients |
| IDE-Plugin-Bundle (`scripts/install_plugin.py`) | Antigravity-Plugin (`~/.gemini/config/plugins/cns/`) oder Claude-/Cursor-/Codex-/OpenCode-/Cline-/Roo-/Zed-/Goose-/Amp-Snippets (`--target all --upgrade` aktualisiert installierte IDEs) | 1-Befehl-MCP (`cos` `84` Tools / `core` `20` Tools), `17` native `/cns*`-Slash-Befehle (inkl. `/cns-autopilot`, `/cns-panel`, `/cns-flow`, `/cns-govern`) + `18` Skills & schlanke Verweisregel |

```sh
# 10-Sekunden-Onboarding via uvx (schreibgeschütztes X-Ray vorab mit --dry-run prüfen; --profile light für minimalen Kern)
uvx swarmcns init --dry-run
uvx swarmcns init --profile light

# Ein light-Profil später auf full upgraden (standardmäßig Dry-Run; --apply sichert ein 0o600-Backup)
cns upgrade-profile full --apply

# Einfache Installation — vollständige SwarmCNS-Laufzeit, kein Beispiel-Epic (empfohlen für bestehende Repos)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo

# Starter-Installation — vollständige SwarmCNS-Laufzeit + 4-Karten-Onboarding-Beispiel-Epic (specs/EPIC_000_CNS)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# Optionale Domain-Module (wiederholbar)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-module experiments --with-module releases

# Optionale globale vertrauenswürdige CLI (~/.cns/bin/cns) für Portfolio-Modus & Verifikation externer Repos
python3 /path/to/swarmcns/scripts/install_global.py
```

Füge die lokal von SwarmCNS erzeugten Verzeichnisse und Lock-Dateien zur `.gitignore` deines Repositories hinzu (oder führe `python3 cns/epic.py doctor --fix-gitignore` aus), damit flüchtiger Board-Zustand niemals Commits verschmutzt:

```gitignore
.cns-site/
.cns-chat/
.cns-board/
.cns-local/
**/.cns.lock
cns/cns_local_streams.yaml
```

Folge anschließend **Section 1 (Localization Checklist)** in `cns/CNS_AGENT_RULES.md` und integriere `AGENTS.cns.example.md` in die Anweisungsdatei deines Tools (`AGENTS.md`, `CLAUDE.md` oder `.cursor/rules/cns.mdc`), und führe dann `python3 cns/epic.py check-rules --strict` aus, um sicherzustellen, dass keine Regelkonflikte bestehen. Konfiguriere reibungslose Allow/Deny-Terminal-Presets (und optional lokalen Grok-Bot-Zugriff) über [Agenten-Berechtigungen](../../docs/AGENT_PERMISSIONS.md) und lies den [Installationsleitfaden](../../docs/INSTALLATION.md) für alle Konfigurationsdetails.

[↑ Nach oben](#inhaltsverzeichnis)

---

## 3. Grundlegender Tag-1-Workflow

Du musst Low-Level-Befehle wie `claim`, `comment` oder `release` nicht von Hand eingeben — deine Coding-Agenten führen sie automatisch aus, sobald `CNS_AGENT_RULES.md` in dein Tool eingebunden ist. Für Menschen besteht der echte Tag-1-Ablauf aus nur vier Schritten:

1. **SwarmCNS installieren & Agentenregeln einbinden:** Nutze **Option A (1 Prompt)** oben oder führe den manuellen Installer aus Abschnitt 2 aus, füge die `.gitignore`-Zeilen hinzu, verweise in der Anweisungsdatei deines Tools (`AGENTS.md`, `CLAUDE.md` oder `.cursor/rules/cns.mdc`) auf `cns/CNS_AGENT_RULES.md` und konfiguriere optional Terminal-Allowlists über den [Leitfaden für Agenten-Berechtigungen](../../docs/AGENT_PERMISSIONS.md). *(Überschneidungssperren: Überlappende `owns_paths` im selben Arbeitsbaum werden **standardmäßig hart blockiert**; über getrennte `git worktree`s hinweg geben sie eine Warnung in CLI-`stderr`/`--json` und im MCP-`cns_claim`-JSON aus — setze `strict_path_locks: true` in `cns/cns_repo_config.yaml` oder nutze `--strict-paths`, um Überschneidungen auch über getrennte Worktrees hart zu blockieren.)*
2. **Ein bestehendes Repo übernehmen — oder ein neues Projekt mit deinem Agenten planen:**
   - **Bestehendes Repository:** Füge [instructions/ADOPT_EXISTING_REPO_PROMPT.md](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md) in deinen Coding-Agenten ein, damit er deine vorhandenen PRDs, deine Roadmap und deinen Code einliest und aktive Arbeit sauber in SwarmCNS-Epics strukturiert, ohne vorhandene Dokumente umzubenennen ([Handbuch zur Übernahme eines bestehenden Repos](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md)).
   - **Neues Projekt:** Beschreibe, was du baust, und lass deinen Coding-Agenten dein erstes Epic, deine Specs und deine Arbeitskarten erstellen — inklusive eines **Crucible** (parallele Spezialisten-Architektur-/Sicherheits-Review) oder des integrierten `hardened-epic`-Blueprints von SwarmCNS, wann immer ein Design hohe Anforderungen hat ([Handbuch für Best Practices & Crucibles](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md)).
3. **Das Live-Dashboard öffnen:** Starte das lokale beschreibbare Dashboard (oder den Multi-Repo-Portfolio-Modus über `~/.cns/bin/cns` nach Ausführung von `scripts/install_global.py`), um deinen Plan zu prüfen, die Kanban-Warteschlange per Drag-and-Drop zu priorisieren, in den **Einstellungen** zwischen **14 Sprachen (einschließlich vollständigem RTL für Arabisch und Hebräisch)** zu wechseln, jeden Tab mit **`↗ Pop Out`** in ein Multi-Monitor-Fenster auszulagern und offene Entscheidungen freizugeben:

```sh
# Einzel-Repository-Dashboard (nur Loopback 127.0.0.1)
python3 cns/epic.py site serve --writable --port 8765

# Multi-Repo-Portfolio-Dashboard (erfordert scripts/install_global.py)
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765
```

4. **Deinen Coding-Agenten oder parallele Agenten starten:** Weise deinen Coding-Agenten an — oder starte eine parallele Multi-Agenten-Aufgabe (etwa Claude Code / Codex / Cursor-Subagenten, Antigravity `/swarm` oder einen Multi-IDE-Metaswarm) —, bereite Arbeit aus `specs/CNS_HOME.md` auszuführen. Deine Agenten übernehmen im Hintergrund automatisch Karten, deklarieren Dateibereiche, posten Board-Updates, hashen Nachweise und führen strikte Validierungen aus.

Du möchtest die genauen CLI-Befehle prüfen, die deine Agenten ausführen — oder Power-User-Steuerungen direkt aufrufen? Springe weiter zu **[6. CLI-Spickzettel](#6-cli-spickzettel)** oder lies das [Benutzerhandbuch](../../docs/USER_GUIDE.md) und das [SwarmCNS-Vokabular](../../docs/VOCABULARY.md).

[↑ Nach oben](#inhaltsverzeichnis)

---

## 4. Mitgelieferte Demo testen & sichere Upgrades

Bevor du dein eigenes Repository veränderst, kannst du die Testsuite von SwarmCNS ausführen und das synthetische **Demo Project** mit 16 Epics direkt in deinem SwarmCNS-Checkout erkunden. Das lokale Dashboard bindet strikt an Loopback (`127.0.0.1`) und bleibt standardmäßig schreibgeschützt:

```sh
# 1. Virtuelle Umgebung erstellen und die Offline-Testsuite ausführen
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q

# 2. Aktualität der Nachweise im Demo Project prüfen und schreibgeschütztes Dashboard starten
python3 framework/epic.py stale --strict --repo examples/showcase-demo
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766

# Optional: Mit aktivierter beschreibbarer Human Control Plane starten
python3 framework/epic.py site serve --writable --repo examples/showcase-demo --port 8766
```

Das Hinzufügen von `--writable` schaltet Drag-to-Prioritize-Kanban-Sortierung, universelle Kartenaktionen und Sperren zur Unveränderlichkeit übernommener Karten (`HTTP 409`) frei. Für eine Klick-für-Klick-Tour sowie das 30-Sekunden-Multi-IDE-Collision-Lab siehe das [Handbuch für Demo Project & Collision Lab](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md).

Um eine bestehende Installation in einem ruhigen Zeitfenster zu aktualisieren (wenn kein Agent aktiv `_cns/` verändert), hol dir das neueste SwarmCNS und führe den schnellen Ein-Befehl-Upgrader aus:

```sh
# 1. Hol dir das neueste SwarmCNS-Release (oder `pip install -U swarmcns`, falls per PyPI installiert)
git -C /path/to/swarmcns pull

# 2. Framework-Code, Assets, Regeln, schnellen Doctor und Repo-bezogene 7-Tage-FinOps-Telemetrie aktualisieren
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade

# 3. Die Global Trusted CLI und installierte IDE-Plugins aktualisieren
python3 /path/to/swarmcns/scripts/install_global.py --upgrade --upgrade-plugins

# 4. Starte dein lokales Dashboard neu, um die aktualisierte UI und den 1-Klick-Button „IDE-Kosten importieren“ zu laden
cd /path/to/your-repo && python3 cns/epic.py site serve --writable
```

Der Upgrader prüft `cns/CNS_MANIFEST.json` auf lokale Änderungen und aktive `in_progress`-Übernahmen (blockiert unsicheres Überschreiben, sofern nicht `--force` übergeben wird), führt den schnellen **Post-Upgrade Doctor** mit `--no-epics` aus und aktualisiert automatisch die Repo-bezogene FinOps-Nutzungstelemetrie (`--no-ingest` zum Überspringen; führe jederzeit `python3 cns/epic.py doctor` für die vollständige Epic-für-Epic-Validierung aus).

| Durch `--upgrade` aktualisiert | Durch `--upgrade` strikt bewahrt |
| :--- | :--- |
| Framework-Laufzeit (`cns/*.py`) und Vorlagen | `cns/cns_repo_config.yaml` und `cns/cns_local_streams.yaml` |
| Statische Dashboard-Assets (`cns/site_assets/`) | `cns/ENV_PREFIX` und benutzerdefinierte `cns/footers/` |
| `cns/CNS_AGENT_RULES.md` und `cns/EPIC_DEVELOPMENT_DISCIPLINE.md` | Bestehende `AGENTS.md`, `CLAUDE.md` sowie alle `_cns/`-Karten/Entscheidungen |

[↑ Nach oben](#inhaltsverzeichnis)

---

## 5. Schnellstart-Runbooks (alle 8 Haupt-Workflows)

Wähle das Copy-and-Paste-Runbook, das zu deiner heutigen Arbeitsweise passt. Jeder Workflow läuft offline auf Git-versioniertem Markdown und YAML — ausschließlich mit Python 3.10+ Stdlib und `PyYAML`.

### Wähle deinen Autonomie-Grad (Stufen 0–5)

| Stufe | Modus | Primärer Befehl / Einstiegspunkt | Sicherheits-Leitplanken |
| :--- | :--- | :--- | :--- |
| **0** | **Solo Git Memory** | `cns new` -> `claim` -> `verify` -> `release` (`/cns-card`) | Null Zeremonie, POSIX-`flock`, SHA-256-Verifikations-Receipts |
| **1** | **Geführter Nächste-Karte-Loop** | `/cns-next` | Vorrangprüfungen, `owns_paths`-Sperre, striktes `verify` |
| **2** | **Swarms, Teams, Panels & Workflows** | `/swarm` + `/cns-flow`, `/cns-panel`, `cns teams enable` | Disjunkte `owns_paths`-Sperren, `can_edit_code: false`-Personas, `awaiting: human`-Schutz |
| **3** | **Autopilot Canary** | `/cns-autopilot dry-run <epic>` -> `/cns-autopilot start <epic> --once` | Isolierter Git-Worktree, Canary-Welle-1-Sperre, `basic`-Profil, `<= 5s`-Kill-Switch |
| **4** | **Begrenzter Multi-Wave-Autopilot** | `/cns-autopilot start <epic> --profile engineer --max-waves 2 --budget-cap-usd 5` | Green/Amber/Orange/Red-Ausgabenlimits, monotones `3A`-Self-Heal, Cross-Model-`@verifier` |
| **5** | **Reflex-Dauer-Autopilot** | `cns reflex eval` + `cns service install` + `/cns-govern` | Layer-`0.5`-Verfassung, 3-Optionen-Policy-Studio, `DEC-*`-Blockierung, Causal Rollback |

### Runbook 1 — Solo-Coding (1 Repo, null Zeremonie)

Der Solo-Modus läuft ohne Sicherheitszeremonie, ohne Einladungen und ohne Container-Overhead, erzwingt aber weiterhin POSIX-`flock`-Sperren, Append-Only-Entscheidungen und Aktualität hashgebundener Nachweise.

```sh
# 1. SwarmCNS + Starter-Epic einmalig installieren
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# 2. Lokales beschreibbares Dashboard starten (nur Loopback 127.0.0.1)
python3 cns/epic.py site serve --writable --port 8765

# 3. Nächste Karte auswählen, übernehmen, nach Abschluss freigeben, Checkpoint setzen und Aktualität prüfen
python3 cns/epic.py ready --epic specs/EPIC_000_CNS
python3 cns/epic.py claim S1-01 --agent solo --epic specs/EPIC_000_CNS
python3 cns/epic.py release S1-01 --agent solo --status done --note "Tests green" --epic specs/EPIC_000_CNS
python3 cns/epic.py checkpoint --epic specs/EPIC_000_CNS
python3 cns/epic.py stale --strict
```

### Runbook 2 — Lokaler Multi-IDE-Swarm / Metaswarm (gleicher Rechner, keine Einladungen)

Lasse Antigravity `/swarm`, Claude Code, Codex und Grok Build (Cursor) gleichzeitig gegen ein Repository arbeiten — ganz ohne Einladungen. Koordinatoren führen `epic.py claim` auf dem primären Checkout aus, *bevor* sie isolierte Worker-Branches oder Worktrees starten, damit Live-Sperren und die Dashboard-Subway-Map in Echtzeit aktualisiert werden; optionale interaktive Program Orchestrators (`--role program-lead`) können aktive Swarms direkt pro Epic mit reaktivem Zero-Token-Wakeup steuern ([Handbuch für lokale Metaswarms](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [Program-Orchestrator-Handbuch](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md)).

```sh
# 1. Noch nicht erstellte Pfade atomar reservieren, dann Karten übernehmen, bevor Worker gestartet werden
python3 cns/epic.py board reserve path src/api/auth.py --agent antigravity-coord
python3 cns/epic.py claim S1-01 --agent antigravity-coord --epic specs/EPIC_001_APP --owns-paths src/api/auth.py --branch feat/s1-01
python3 cns/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP --owns-paths src/ui/login.tsx --branch feat/s1-02

# 2. Über IDEs/Chats hinweg koordinieren, aktive Epics direkt steuern, reaktiv warten oder Sentinels setzen
python3 cns/epic.py board post --from antigravity-coord --to @claude-code-1 --kind question --card S1-01 --message "Freeze auth schema?"
python3 cns/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_APP --kind directive --priority high --message "Prioritize auth schema freeze"
python3 cns/epic.py board watch --agent program-lead --wake-on-message --timeout 300
python3 cns/epic.py check-rules --strict
python3 cns/epic.py sentinel set wave-1 --status READY --ci-green
```

### Runbook 3 — Verteilter / Community-Team-Swarm + einbettbares Portal

Einzel-Repositories und der `team.leader` behalten null Reibung. Beim Beitritt zu einem externen `multi_user`-Metaswarm oder bei der Aufnahme externer Community-Mitwirkender verifiziert SwarmCNS die Repository-Integrität über eine schreibgeschützte CLI außerhalb des Repos (`~/.cns/bin/cns`), erzwingt Container-Sandboxing, deckelt Tagesausgaben und exportiert rein auf Allowlists basierende öffentliche Status-Widgets ([Sicherheitsmodell](../../SECURITY.md) · [Handbuch für das Community-Swarm-Portal](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)).

```sh
# 1. Globale vertrauenswürdige CLI einmalig aus dem offiziellen swarmcns/swarmcns installieren (~/.cns/bin/cns)
python3 /path/to/swarmcns/scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# 2. Jeden externen Checkout verifizieren, BEVOR du ihn in einer KI-IDE öffnest
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# 3. Über Leader-Einladung beitreten (aktiviert require_sandbox: true & konservative Quoten) und in der Sandbox arbeiten
~/.cns/bin/cns team join "eos-invite://v1/..." --repo /path/to/external-repo
~/.cns/bin/cns sandbox init-devcontainer --repo /path/to/external-repo
~/.cns/bin/cns sandbox shell --repo /path/to/external-repo
~/.cns/bin/cns usage show --repo /path/to/external-repo

# 4. Community-Mitwirkenden-Bewerbungen (Opt-in) und öffentliches Zero-PII-Embed-Portal nur mit Allowlist
python3 cns/epic.py team apply --request-challenge --github octocat --ssh-pub ~/.ssh/id_ed25519.pub
python3 cns/epic.py team apply --github octocat --ssh-pub ~/.ssh/id_ed25519.pub --challenge CHG-1 --sig challenge.sig --statement "Proof worker"
python3 cns/epic.py team applications --status pending
python3 cns/epic.py site export-public --out .cns-public --with-embed
```

Native **Cloud-Agenten** (Cognition Devin, OpenHands, Grok Build / Cursor Cloud, OpenAI Codex Cloud, GitHub Codespaces) und **elastische Cloud-Docker-/GPU-Metaswarm-Worker-Knoten** werden automatisch über Root-eigene Container-Marker erkannt ([Handbuch für Cloud-Worker & Sandbox](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [Sandbox-Beispiele](../../examples/zero-trust-sandbox/README.md)).

### Runbook 4 — Lean-4-Beweis-Swarm (`--with-module lean`)

Skaliere 5–100+ Agenten über eine Lean-4-Formalisierungskampagne hinweg — mit eingefrorenen `*Defs.lean`- und `*Stmt.lean`-Schnittstellen, 2-stufigen Beweis-/Audit-Karten und automatischen `#print axioms`-Korrektheitsprüfungen ([Handbuch für Lean-4-Beweis-Swarms](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md) · [Modulübersicht](../../modules/README.md)).

```sh
# Optionales lean-Modul installieren, Kampagnen-Blueprint anwenden und Beweiskarten synchronisieren
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/lean-repo --upgrade --with-module lean
python3 cns/epic.py blueprint apply lean-proof-campaign --epic specs/EPIC_001_PRV --var goal_theorem=TheoremA
python3 cns/epic.py lean sync --epic specs/EPIC_001_PRV --lean-root src --goals TheoremA
python3 cns/epic.py lean status --epic specs/EPIC_001_PRV
python3 cns/epic.py lean audit --epic specs/EPIC_001_PRV --strict
```

### Runbook 5 — Generalisiertes AutoResearch / Eval-Ratchet (`--with-module experiments`)

Führe mechanische Orakel-Optimierungsschleifen im Karpathy-Stil (`greedy` oder Top-$k$-`beam`) mit einem per SHA-256 gesperrten Evaluationsskript, zerstörungsfreier Discard-Wiederherstellung und einem Append-Only-Leaderboard in `_cns/experiments/ledger.jsonl` aus ([Handbuch für Experimente & AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).

```sh
# Optionales experiments-Modul installieren, autoresearch-Blueprint anwenden und eine Eval-Welle ausführen
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/repo --upgrade --with-module experiments
python3 cns/epic.py blueprint apply autoresearch --epic specs/EPIC_002_EXP --var metric_name=val_loss
python3 cns/epic.py exp evaluate --epic specs/EPIC_002_EXP --wave 1 --strategy beam --beam-width 3
python3 cns/epic.py exp leaderboard --epic specs/EPIC_002_EXP
```

### Runbook 6 — Metaswarm Master Orchestrator / Chief of Staff & Alarm-Bridges

Verbinde **OpenClaw**, **Claude Desktop / Cowork**, **Antigravity**, **Claude Code**, **Codex**, **Gemini CLI**, **Grok Build (Cursor)**, **OpenCode**, **Cline**, **Roo Code**, **VS Code / GitHub Copilot**, **Windsurf**, **Zed**, **Block Goose**, **Sourcegraph Amp** oder eigene MCP-Agenten (**Factory**, **Jules**, **LangGraph**, **CrewAI**, **Google ADK**, **OpenAI Agents SDK**, **PydanticAI** — siehe [Agent-Framework-Rezepte](../../examples/integrations/agent-frameworks/README.md)) über lokales `stdio`-JSON-RPC 2.0 (`16` `--client`-Presets). Überwache mehrere Repositories im Portfolio-Modus und steuere Swarms mit monotonen Policy-Obergrenzen und Echtzeit-Alarmen ([Chief-of-Staff-MCP-Handbuch](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Master-Orchestrator-Handbuch](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).

```sh
# 1. MCP-Konfiguration auf Benutzerebene erzeugen (niemals eine repo-lokale .mcp.json committen)
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile inbox_only --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client zed
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client goose
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client openclaw
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client vscode

# 2. Outer-Loop Master Orchestrator (Watchdog-Tick, Worktree-Konfliktentscheidung, Skeptic QA)
python3 cns/epic.py orchestrator status
python3 cns/epic.py orchestrator policy
python3 cns/epic.py orchestrator tick --json
python3 cns/epic.py orchestrator adjudicate --epic specs/EPIC_001_APP --json
python3 cns/epic.py orchestrator skeptic --epic specs/EPIC_001_APP --json

# 3. Multi-Repo-Portfolio-Dashboard + optionale Browser-Desktop-Alarme (🔔 Alerts)
python3 cns/epic.py site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos /path/to/repo-a --port 8765
```

| MCP-Profil | Tool-Anzahl | Fähigkeiten & Sicherheitsgrenzen |
| :--- | :--- | :--- |
| **`core`** *(cns-mcp-Standard)* | `20` Tools | Kompaktes Standardprofil für `cns-mcp` (`8` Lese- + `2` Intake- [`cns_intake_add`, `cns_intake_resolve`] + `8` CoS-Schreib- [`cns_card_status`, `cns_card_archive`] + `2` Claim/Release-Tools); übergebe `--profile cos` oder `--profile full` für das vollständige Toolset. |
| **`readonly`** | `43` Tools | Status, Epic-übergreifende Preflight-Prüfung (`cns_preflight_check`), Next-Batch-Triage (`cns_next_batch`), Hintergrundketten-Status (`cns_chain_status`), Follow-On-Ledger (`cns_followon_list`), lokales Strategie-Briefing (`cns_strategy_digest`), Ambient-Peer-Status (`cns_ambient_status`), OpenAPI-Spec-Liste (`cns_openapi_list`), Upstream-Drift-Radar (`cns_upstream_status`), Ein-Befehl-Autopilot-Bericht (`cns_autopilot_report`), bereite Warteschlange, Kartenlesen, `O(N)`-GraphRAG-Abfrage (`cns_recall_related`), Backlog-Hygiene, Batch- & Self-Housekeeping-Dry-Run-Vorschauen (`cns_backlog_hygiene`, `cns_bulk_preview`, `cns_housekeep_plan`), Personas-/Teams-/Workflow-Inspektion (`cns_personas_catalog`, `cns_teams_list`, `cns_workflows_list`, `cns_workflow_plan`), Modell-Router- & Skill-Katalog-Status (`cns_models_status`, `cns_skills_catalog_search`), Cross-Repo-Status (`cns_cross_repo_status`), `L0..L4`-Prüfung (`cns_mandate_check_change`), Nur-Lese-Status für Autopilot/Reflex/Skills, PR Proof Gate (`cns_check_pr_proof`), Inspektion verknüpfter Worktrees, FinOps-Leaderboard, Dirty-Worktree-Diffs, Suche, Board-Snapshot, Trust-/Nutzungsprüfungen, Regel-/Sentinel-/Orchestrator-Ticks, Webhook-Status, PII-geschwärztes `cns_ops_due` und `8` datenschutzgefilterte `cns://`-Ressourcen. |
| **`owner_readonly`** | `43` Tools | Dieselben `43` Nur-Lese-Tools plus vom Owner autorisierter Privatstream-Lesezugriff für persönliche Remote-Assistenten über Loopback-HTTP-MCP (`cns mcp serve --transport http`). |
| **`inbox_only`** | `2` Tools | Blinde Aufnahme (`cns_intake_add`) und strikt erstellergebundener Abschluss (`cns_intake_resolve`, `inbox_intake`) für Cloudflare Email Worker, das private Backoffice `support@swarmcns.ai`, Google Workspace Gemini und Social-/Slack-/Discord-Bots; verweigert alle `read`-, `cos_write`-, `execution_claim`- und `resources/list`-Zugriffe. |
| **`cos`** *(Plugin-Vorgabe)* | `84` Tools | Ergänzt Quarantäne-Aufnahme & Abschluss (`cns_intake_add`, `cns_intake_resolve`), Follow-On-Erstellung & Triage (`cns_followon_add`, `cns_followon_resolve`), Kartenstatus-Übergänge (`cns_card_status`), ortsunabhängige Ambient-Konfliktlösung (`cns_ambient_conflict_resolve`), gouvernierte OpenAPI-Aufrufe (`cns_openapi_call`), quarantinierte externe Skill-Vorschläge (`cns_skills_propose_external`), Karten/Bugs/Kommentare, atomare Backlog-Hochstufung (`cns_promote_card`), opt-in `$0`-Self-Housekeeping (`cns_housekeep_run`), Worktree-GC (`cns_worktree_gc`), Archive-before-Reset-Rewind (`cns_rewind_card`), globalen `<= 5s`-Kill-Switch (`cns_kill_switch_trigger`), Policy-Vorschläge, `DEC-*`-Auflösung, `wait-human`, reversibles Archivieren/Papierkorb, `$0`-Antwortentwürfe, Owner-E-Mail-to-CoS, Owner-Inbox-Direktiven, Board-Posts, Pause/Resume, Sentinels, Konfliktentscheidung, Skeptic QA und Checkpoints. |
| **`full`** | `86` Tools | Ergänzt `cns_claim` und `cns_release`; typisierte Metadaten `effect_class` und `outcome_state` (Protokoll `2025-06-18`) mit allen Sicherheits-, Verfassungs- und Kontingent-Gates sowie in allen `6` Profilen gesperrten `HUMAN_ONLY_ESCAPE_TOOLS`. |

- **Strikter Non-Autopilot-Zero-Tax-Standard + Opt-in-Governance:** SwarmCNS verursacht keinerlei Governance-Overhead oder `DOC-19`-Warnungen, bis du Governance per `/cns-govern` oder `cns/mandates.yaml` aktivierst (geschützt durch die agenten-unveränderliche `Layer 0.5`-SwarmCNS-KI-Verfassung, 9 Mandatsvorlagen, 8 monotone Regler und Causal Decision Rollback). Siehe das [Handbuch zum autonomen Projektlebenszyklus](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md).

> [!TIP]
> **Intelligentes 3-Stufen-Modell-Routing (vor dem Aktivieren von kontinuierlichem Autopilot):** Immer deine Entscheidung — um kontinuierliche unbeaufsichtigte Läufe schnell und kosteneffizient zu halten, ohne Architektur- oder Verifikationsqualität zu opfern, kombiniere drei Stufen:
> 1. **Deterministische `$0`-Schicht:** Nutze `cns reflex` und `wake_on:`-Trigger für Polling, Triage und Ereignisfilterung (`$0` LLM-Tokens).
> 2. **Lokale oder kostenoptimierte gehostete Modelle für Endlosschleifen:** Erwäge, lange unbeaufsichtigte `cns dispatch`-Autopilot-Schleifen auf lokal gehostete Modelle (**Ollama**, **LM Studio**, **vLLM**) oder günstige gehostete Modelle (**DeepSeek**, **OpenRouter** Flash/mini) statt auf teure Frontier-Modelle zu routen.
> 3. **Frontier-Modelle für wirkungsvolle Entscheidungen:** Reserviere Frontier-Modelle für Architektur (`/cns-design`), komplexes Datei-übergreifendes Debugging und unabhängige Cross-Model-`@verifier`-Audits (`Writer != Auditor`). Siehe das [Handbuch für Autopilot, Reflexe, Skills & ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md).

- **Echtzeit-Alarme:** Klicke in der Dashboard-Kopfzeile auf **`🔔 Alerts`** für Browser-Desktop-Benachrichtigungen bei neuen Entscheidungen, Sentinels, Pausen und 100-%-Epic-Abschlüssen. Kombiniere OpenClaw-Chat-Relays (Telegram, WhatsApp, Slack, Discord) oder geplante E-Mail-Zusammenfassungen mit `cos_daily_briefing` und `cns_ops_due`.

### Runbook 7 — Demo Project, Advanced Test Lab & 30-Sekunden-Collision-Lab

Erkunde das **Demo Project** mit 16 Epics, sieh dir integrierte Kartenvorlagen und Schleifen-Blueprints an, führe das `$0`-**Advanced Test Lab** mit 8 Testsuiten und den Scale-Benchmark für 20–50 Agenten aus ([examples/advanced-test-lab/](../../examples/advanced-test-lab/README.md)), teste Live-Multi-IDE-Koordination im 30-Sekunden-**Collision Lab** oder führe die statischen AST- und formalen Verifikationsprüfungen von SwarmCNS lokal aus ([Verifikationsbericht](../../docs/VERIFICATION.md) · [Handbuch für formale Verifikation](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md)).

```sh
# 1. Das 16-Epic-Demo-Project erkunden sowie 28 Kartenvorlagen / 9 Mandatsvorlagen / 24 Schleifen-Blueprints (19 Engineering + 5 vertikal) / 4 Starter-Workflows / 5 Teams / 13 optionale Personas auflisten
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
python3 framework/epic.py template list
python3 framework/epic.py mandate templates --json
python3 framework/epic.py blueprint list
python3 framework/epic.py blueprint list --category vertical
python3 framework/epic.py workflow list
python3 framework/epic.py teams list
python3 framework/epic.py personas catalog
python3 framework/epic.py methodology list --json

# 2. Ein Wegwerf-Multi-IDE-Collision-Lab, den 6-Prozess-Metaswarm-Simulator oder das $0-Advanced-Test-Lab + 50-Agenten-Scale-Harness starten
python3 examples/collision-lab/create_lab.py --output /tmp/eos-collision-lab
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
python3 examples/advanced-test-lab/scale_sim.py --agents 50 --chaos --json

# 3. <1s-statische AST-Ratchets und Lean/TLA+-Formalsync-Prüfungen im SwarmCNS-Repo ausführen
python3 scripts/check_cns_invariants.py
python3 scripts/export_cns_tables_to_lean.py --check
```

### Runbook 8 — Sicherer Autopilot-Test (`/cns-autopilot`, Status-Digests & `$0` Test Lab)

Probiere **Stufen 3–5** zuerst sicher bei `$0` aus, prüfe Status-Digests mit `cns autopilot report` oder starte `/cns-autopilot` mit verpflichtender Vorab-Bestätigung ([Autopilot & ACP Handbuch](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md) · [Handbuch für autonomen Projektlebenszyklus](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)):

```sh
# 1. Alle deterministischen Autopilot-, Breaker-, Panel-, Team- & Workflow-Suites sicher mit $0 testen
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json

# 2. Autopilot-Eignung, Fähigkeitsgrenzen und Status-Digest im Repo vorab prüfen ($0)
python3 framework/epic.py dispatch --epic specs/EPIC_001_APP --dry-run --json
python3 framework/epic.py autopilot report --since 24h --history 10 --json

# 3. Bei Bedarf 4-Schichten-Orchestrierung aktivieren (13 Personas, 5 Teams, Panels, Workflows)
python3 framework/epic.py personas catalog
python3 framework/epic.py teams list
python3 framework/epic.py panel formats --json
python3 framework/epic.py workflow list
```

**Nächste Schritte:** Stöbere durch die [FAQ](../../docs/FAQ.md) (`112` F&A), entdecke die [47 Betriebshandbücher](../../docs/handbooks/README.md) (einschließlich [Upstream-Drift-Radar & Auto-Wartung](../../docs/handbooks/UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md), [Externe Bots & automatisierte Streams](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md), [Workflows, Teams, Personas & dialektische Panels](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md), [Quality Gates, Remote-Leases & Contributor-Fork-Modus](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md), [Breakthrough Discovery & dialektische Panels](../../docs/handbooks/BREAKTHROUGH_DISCOVERY_HANDBOOK.md), [Modell-Routing & API-Schlüssel](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md), [Hintergrunddienste & Autostart (`cns service`)](../../docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md), [Autonomer Projektlebenszyklus](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md), [Community- & Support-Control-Plane](../../docs/handbooks/COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md), [Git-native Knowledge Factory](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md), [Posteingangs-Triage & Dual-E-Mail-Bridge](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md), [Hot-Path-Profiling & Speedup](../../docs/handbooks/HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md), [Rigorose Designmethodik (`/cns-design`)](../../docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md), [SRE & Incident Ops](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md), [Autopilot, Reflex-Baum, Skills & ACP (`v1.7.0`)](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md), [Recall, Trigger & Bake-offs (`v1.6.0`)](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md), [PR Proof Packets & Vertrauen](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md), [Cross-Model-Verifikation & Skeptic](../../docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md), [Worktree & `cns rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md), [Terminal Control Room & FinOps](../../docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md), [Power-Workflows (`v1.5.0`)](../../docs/handbooks/POWER_WORKFLOWS_HANDBOOK.md), [Tracker- & CRM-Bridge](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md), [CRM & Business Operations](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md) und [Autonome Bot-Flotte & Company Ops](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)) oder lies die [Agenten-Terminal-Berechtigungen](../../docs/AGENT_PERMISSIONS.md), das [Sicherheitsmodell](../../SECURITY.md) (privater Support: `support@swarmcns.ai`) und den [Architekturleitfaden](../../docs/ARCHITECTURE.md). Optional kannst du mit `cns upstream init` (standardmäßig AUS) externe CLIs, MCP-Spezifikationen und SDK-Adapter ohne Rauschen überwachen.

[↑ Nach oben](#inhaltsverzeichnis)

---

## 6. CLI-Spickzettel

Deine Coding-Agenten führen die meisten der folgenden Karten-Lebenszyklus-Befehle automatisch aus, sobald `cns/CNS_AGENT_RULES.md` eingebunden ist. Halte diesen Abschnitt griffbereit, wann immer du Dashboards starten, Arbeit direkt steuern, Gesundheits-/Sicherheitsprüfungen ausführen, Metaswarms koordinieren oder Automatisierungen skripten möchtest.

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
# Neues Epic anlegen, verwandte Historie abrufen oder prüfen, was gerade bereit ist
python3 cns/epic.py init --epic specs/EPIC_001_APP --id EPIC_001_APP --title "Core App Launch"
python3 cns/epic.py recall "auth token" --limit 12
python3 cns/epic.py ready --epic specs/EPIC_001_APP --score
python3 cns/epic.py brief S1-01 --epic specs/EPIC_001_APP

# Arbeitskarten, `< 3s`-Fast-Path-Privatkarten, erstklassige Bugs anlegen oder doppelte Offline-IDs neu nummerieren
python3 cns/epic.py new S1-02 --epic specs/EPIC_001_APP --title "Implement auth middleware" --depends-on S1-01
python3 cns/epic.py new --private --auto-id --title "Capture partner idea" --scope "Draft notes" --acceptance "Reviewed" --json
python3 cns/epic.py backlog hygiene
python3 cns/epic.py bulk --all-epics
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
```

### Templates, Blueprints & Owner Inbox

```sh
# Integrierte Kartenvorlagen durchsuchen und anwenden (crucible, formal-verify, cold-eye-align, visual-qa, ...)
python3 cns/epic.py template list
python3 cns/epic.py new S2-01 --epic specs/EPIC_001_APP --template crucible --var topic="Auth Redesign"

# Atomare Multi-Karten-Schleifen-Blueprints durchsuchen und ausrollen (hardened-epic, product-onramp, breakthrough-discovery, dialectical-panel, solo-founder, research-desk, ...)
python3 cns/epic.py blueprint list
python3 cns/epic.py blueprint list --category vertical
python3 cns/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP --var feature="Billing API"
python3 cns/epic.py blueprint apply solo-founder --epic specs/EPIC_001_OPS --apply-streams --enable-personas --dry-run
python3 cns/epic.py blueprint apply product-onramp --epic specs/EPIC_001_APP --var product="Billing API"
python3 cns/epic.py blueprint apply dialectical-panel --epic specs/EPIC_001_APP --var topic="Architecture Review"

# Menschliche Direktiven in _cns/OWNER_INBOX.md einreihen oder bestätigen
python3 cns/epic.py inbox list --epic specs/EPIC_001_APP
python3 cns/epic.py inbox add --epic specs/EPIC_001_APP --author owner --message "Ship billing migration before dark mode"
python3 cns/epic.py inbox ack INBOX-001 --epic specs/EPIC_001_APP --by antigravity-1

# Isolierte INB-*-Einträge im Stream #1-Posteingang ablegen, per E-Mail synchronisieren oder triagieren
python3 cns/epic.py intake add --title "Investigate retry spike" --body "Observed 502s on edge relay"
python3 cns/epic.py intake triage INB-20261209-001 --action promote --to-epic specs/EPIC_001_APP --confirm

# Deklarative cns_factory.yaml-Konfiguration exportieren, planen oder anwenden
python3 cns/epic.py factory export --output cns_factory.yaml
python3 cns/epic.py factory plan --file cns_factory.yaml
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

# Single-Orchestrator-Hintergrund-Swarm-Ketten & dauerhaftes Follow-On-Ledger
python3 cns/epic.py chain plan --file examples/chains/two-wave-demo.json --json
python3 cns/epic.py chain status
python3 cns/epic.py chain setup --dry-run
python3 cns/epic.py followon list
python3 cns/epic.py followon summary --json

# Blockierte Sperren prüfen (schreibgeschützt), begrenzte Dirty-Worktree-Diffs anzeigen oder abgestürzte Sperren bereinigen/zurückholen
python3 cns/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP
python3 cns/epic.py diff S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py reclaim --sweep --epic specs/EPIC_001_APP
python3 cns/epic.py sentinel set wave-1 --status READY --ci-green
python3 cns/epic.py sentinel check wave-1
```

### Gesundheitsprüfungen, Validierung, Regel-Linting & Upgrades

```sh
# Post-Upgrade Doctor (`DOC-01`..`DOC-21`, standardmäßig schreibgeschützt; Opt-in --fix / --fix-gitignore / --clean-junk / --fix-stale-locks / --ack) und nicht-destruktive Shipped GC
python3 cns/epic.py doctor
python3 cns/epic.py doctor --fix
python3 cns/epic.py doctor --fix-gitignore --clean-junk --fix-stale-locks
python3 cns/epic.py doctor --ack
python3 cns/epic.py gc --shipped --dry-run
python3 cns/epic.py housekeep --dry-run

# Strikte Epic-Validierung, PR Proof Gate, Opt-in-Plan-/QA-Gates, Quittungen, Nachweisaktualität, Backlog-Abgleich, Datenschutzprüfungen, Dependency-Hygiene & Regel-Linter
python3 cns/epic.py validate --strict --epic specs/EPIC_001_APP
python3 cns/epic.py check-pr --strict
python3 cns/epic.py plan-gate status S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py plan-gate check S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py preflight --epic specs/EPIC_001_APP --json
python3 cns/epic.py today --json
python3 cns/epic.py find --since 24h
python3 cns/epic.py qa-gate status S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py qa-gate check S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py qa-gate devcontainer S1-01 --epic specs/EPIC_001_APP --image python:3.12-slim -- pytest -q
python3 cns/epic.py knowledge coverage --json
python3 cns/epic.py deps list
python3 cns/epic.py deps check --scan-imports
python3 cns/epic.py digest --weekly --days 7
python3 cns/epic.py digest --strategy --days 7 --max-lines 120 --max-tokens 1500
python3 cns/epic.py verify S1-01 --epic specs/EPIC_001_APP --holdout -- pytest -q
python3 cns/epic.py sim-lab --json
python3 cns/cns_sim.py --suite extended --json
python3 cns/epic.py stale --strict --check-backlog
python3 cns/epic.py stale --backfill
python3 cns/epic.py check-privacy --strict
python3 cns/epic.py privacy posture --json
python3 cns/epic.py audit-public --strict --json
python3 cns/epic.py privacy install-hook --pre-commit --pre-push
python3 cns/epic.py snapshot api-rates --epic specs/EPIC_001_APP --from-file /tmp/rates.json --format json --card S1-01
python3 cns/epic.py check-rules --strict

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
python3 cns/epic.py top --portfolio --once --plain
~/.cns/bin/cns usage show --repo /path/to/your-repo
~/.cns/bin/cns usage show --card S1-01 --repo /path/to/your-repo
python3 cns/epic.py usage ingest --tool all --since 48 --dry-run
python3 cns/epic.py usage otlp-listen --host 127.0.0.1 --port 4318 --json-status
python3 cns/epic.py usage leaderboard --share-card
python3 cns/epic.py bakeoff compare ../wt-a ../wt-b --card S1-01 --epic specs/EPIC_001_APP
~/.cns/bin/cns sandbox status --repo /path/to/external-repo
~/.cns/bin/cns sandbox reviewer --dry-run --repo /path/to/external-repo
python3 cns/epic.py lease status S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py lease acquire S1-01 --epic specs/EPIC_001_APP --holder agent-1

# Multi-User-Einladungen, Mitwirkenden-Bewerbungen und Mitgliederverwaltung
python3 cns/epic.py team invite --github bob --handle bob --role member
python3 cns/epic.py team applications
python3 cns/epic.py team kick bob --reason "Rotating access"
```

### Nativer MCP-Server, Master Orchestrator & optionale Module

```sh
# Least-Privilege-MCP-Konfiguration für Claude, Antigravity, Cursor, Devin, OpenCode, Cline, Roo Code, Zed, Goose, Amp, OpenClaw oder VS Code ausgeben oder per stdio bereitstellen
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client antigravity
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client codex
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client zed
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client goose
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client amp
~/.cns/bin/cns mcp serve --repo /path/to/your-repo --profile cos
~/.cns/bin/cns mcp serve --repo /path/to/your-repo --transport http --host 127.0.0.1 --port 8768 --profile owner_readonly

# Outer-Loop des Master Orchestrators (Status, Policy-Obergrenze, Watchdog-Tick, Konfliktentscheidung, Skeptic QA)
python3 cns/epic.py orchestrator status
python3 cns/epic.py orchestrator policy
python3 cns/epic.py orchestrator tick --json
python3 cns/epic.py orchestrator skeptic --solo --json

# Optionale Module (sofern per --with-module aktiviert), Autopilot/Reflex/Skills/ACP, signierte Webhooks, IDE-Plugins & UI-Highlight-Decks
python3 cns/epic.py autopilot status --json
python3 cns/epic.py autopilot report --since 24h --history 10 --json
python3 cns/epic.py autopilot unquarantine --all --json
python3 cns/epic.py autopilot budget --json
python3 cns/epic.py reflex eval --dry-run --json
python3 cns/epic.py skills list --json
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
python3 cns/epic.py rel init-playbook --profile standard --json
python3 cns/epic.py rel gate-check REL-01 --epic specs/EPIC_001_REL
python3 cns/epic.py mandate templates --json
python3 cns/epic.py mandate constitution --json
python3 cns/epic.py decide list --status pending --json
python3 cns/epic.py knowledge check --epic specs/EPIC_001_APP --json
python3 cns/epic.py wait-human S1-01 --epic specs/EPIC_001_APP --kind external_access --reason "Need staging API key"
python3 cns/epic.py archive S1-05 --epic specs/EPIC_001_APP --actor owner --reason "Deferred"
python3 cns/epic.py guard check-cmd "pytest -q" --json
python3 cns/epic.py guard freeze src/ --reason "Focused debugging"
python3 cns/epic.py skills context-bill --json
python3 cns/epic.py skills catalog list
python3 cns/epic.py models status --json
python3 cns/epic.py personas list
python3 cns/epic.py personas catalog
python3 cns/epic.py teams list
python3 cns/epic.py workflow list
python3 cns/epic.py workflow plan research-to-spec --var topic="Architecture Review"
python3 cns/epic.py panel formats --json
python3 cns/epic.py methodology recommend "stalled after 2 rewinds" --json
python3 cns/epic.py loop evaluate S1-03 --epic specs/EPIC_001_APP --passed --reason "Rubric >= 0.85"
python3 cns/epic.py service render --json
python3 cns/epic.py ops due --days 14
python3 cns/epic.py showcase build --epic specs/EPIC_001_APP --images-dir docs/images
python3 cns/epic.py upstream init --dry-run
python3 cns/epic.py upstream status --json
python3 cns/epic.py upstream check --dry-run --json
```

[↑ Nach oben](#inhaltsverzeichnis)
