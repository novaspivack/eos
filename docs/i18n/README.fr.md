<!-- cns-i18n-source: README.md -->
<!-- cns-i18n-source-sha256: 9263d140bda8c86e5fa53ba9f3bfefc81afca5f96827f28c917c99cd81f8e17d -->
<!-- mcp-name: ai.swarmcns/swarmcns -->
![SwarmCNS (CNS) — Le Système Nerveux Central pour Agents de Code IA](../../docs/images/swarmcns-cover.png)

# SwarmCNS™ (CNS) : Système Nerveux Central Fair Source et natif Git pour agents IA

[![CI](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml/badge.svg)](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/swarmcns/swarmcns)](https://github.com/swarmcns/swarmcns/releases/latest)
[![PyPI](https://img.shields.io/pypi/v/swarmcns)](https://pypi.org/project/swarmcns/)
[![License: Fair Source (FSL-1.1-Apache-2.0)](https://img.shields.io/badge/License-FSL--1.1--Apache--2.0-blue.svg)](../../LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](../../requirements.txt)
[![GitHub stars](https://img.shields.io/github/stars/swarmcns/swarmcns?style=flat)](https://github.com/swarmcns/swarmcns/stargazers)
[![Verified by SwarmCNS](https://github.com/swarmcns/swarmcns/actions/workflows/cns-pr-proof.yml/badge.svg)](https://github.com/swarmcns/swarmcns)
[![Follow @swarmcns on X](https://img.shields.io/badge/X-@swarmcns-000000?logo=x&logoColor=white)](https://x.com/swarmcns)
[![Follow @novaspivack on X](https://img.shields.io/badge/X-@novaspivack-000000?logo=x&logoColor=white)](https://x.com/novaspivack)

Dites *"card this in your CNS"* dans n'importe quel agent de code — **SwarmCNS™ (`CNS`)** (`pip install swarmcns`, CLI : `cns` / `swarmcns`) connecte les agents IA que vous payez déjà à travers chats, IDE et machines via de simples fichiers Git. Vos modèles et IDE sont les **cerveaux** ; SwarmCNS est le **Système Nerveux Central** qui les relie avec une **Mémoire** persistante, des **Nerfs & Sens** en direct, des **Réflexes de Sécurité** à `$0` et une **Orchestration Avancée** optionnelle — sans serveur cloud, sans base de données et sans clé API obligatoire.

[Démarrage Rapide](QUICKSTART.fr.md) · [Installation & Plugins](../../docs/INSTALLATION.md) · [Référence CLI](../../docs/CLI_REFERENCE.md) · [Tour du Tableau de Bord](../../docs/DASHBOARD_TOUR.md) · [Carte Plateforme](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [Matrice Comparative](../../docs/COMPARISON_MATRIX.md) · [Manuels (47 Guides)](../../docs/handbooks/README.md) · [FAQ (112 Q&R)](../../docs/FAQ.md) · [Sécurité](../../SECURITY.md) · [Vérification](../../docs/VERIFICATION.md)

**Suivez-nous sur X :** **[@swarmcns](https://x.com/swarmcns)** · **[@novaspivack](https://x.com/novaspivack)** | **Étoile, inscription & flux :** **[Star sur GitHub](https://github.com/swarmcns/swarmcns)** · **[updates.swarmcns.ai](https://updates.swarmcns.ai)** ([Atom Annonces](https://updates.swarmcns.ai/feed.atom) · [Atom Releases](https://github.com/swarmcns/swarmcns/releases.atom) · [Discussions](https://github.com/swarmcns/swarmcns/discussions))

*Langues : 🇺🇸 [English](../../README.md) · 🇨🇳 [简体中文](README.zh-CN.md) · 🇯🇵 [日本語](README.ja.md) · 🇰🇷 [한국어](README.ko.md) · 🇪🇸 [Español](README.es.md) · 🇧🇷 [Português](README.pt-BR.md) · 🇩🇪 [Deutsch](README.de.md) · 🇫🇷 **Français*** *(Le Dashboard supporte **14 langues**, incl. arabe & hébreu RTL)*

*Agents IA : lisez [`llms.txt`](../../llms.txt) pour une carte complète de la plateforme en un seul passage.*

---

## Tableau de Bord en Direct & Visite Visuelle

Lancez le tableau de bord local sans CDN (`cns ui` ou `python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766` pour le **Demo Project** de 16 épiques) :

![Aperçu du Tableau de Bord SwarmCNS](../../docs/images/dashboard-overview.png)

<table>
  <tr>
    <td width="50%">
      <img src="../../docs/images/dashboard-kanban.png" alt="Kanban et Actions de Carte">
      <br><b>Kanban &amp; Actions de Carte</b> — Files glisser-déposer, verrous de fichiers et actions en direct.
    </td>
    <td width="50%">
      <img src="../../docs/images/dashboard-board.png" alt="Tableau Metaswarm Multi-IDE et Présence">
      <br><b>Tableau Metaswarm Multi-IDE &amp; Présence</b> — Sessions multi-IDE, réservations et relais en fil.
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="../../docs/images/dashboard-autopilot.png" alt="Autopilot v2 Optionnel et Kill Switch">
      <br><b>Autopilot v2 Optionnel &amp; Kill Switch</b> — Vagues autonomes bornées, budgets et arrêt en <code>&lt;= 5s</code>.
    </td>
    <td width="50%">
      <img src="../../docs/images/dashboard-knowledge.png" alt="Graphe de Connaissances et GraphRAG">
      <br><b>Graphe de Connaissances &amp; GraphRAG</b> — Graphe interactif de 353 nœuds reliant décisions, specs et code.
    </td>
  </tr>
</table>

Découvrez les 20+ captures dans le **[Tour du Tableau de Bord (`docs/DASHBOARD_TOUR.md`)](../../docs/DASHBOARD_TOUR.md)**.

---

## Pourquoi SwarmCNS Existe

Les swarms intégrés d'Antigravity, Claude Code, Codex et Cursor sont éphémères et enfermés dans un seul chat. Comme un **Système Nerveux Central** biologique, SwarmCNS relie chaque agent via quatre couches : **Mémoire** (épiques, cartes, décisions et GraphRAG local en Git survivant aux resets), **Nerfs & Sens** (tableau Metaswarm inter-IDE, verrous atomiques et bots externes surveillant X, e-mail, CRM et support), **Réflexes de Sécurité à `$0`** (réflexes déterministes, Constitution IA `Layer 0.5`, disjoncteurs de blocage/boucle, quarantaine toxique, kill switch `<= 5s` et auto-entretien `$0`), et **Orchestration Avancée Optionnelle** (Autopilot v2, Équipes & Personas Spécialistes, Workflows Composables, Panels Dialectiques / Crucibles, Blueprints YAML et FinOps — noyau léger sans cérémonie jusqu'à votre activation).

Ensemble, ces couches résolvent les sept défaillances réelles de l'ingénierie multi-agents :

- **Dégradation du contexte & amnésie :** Les resets effacent les décisions — SwarmCNS conserve `DECISIONS.md`, GraphRAG `cns recall` et la Mémoire Négative `cns rewind` dans Git.
- **Collisions d'agents & dérive de branches :** Les sessions parallèles s'écrasent mutuellement — claims atomiques, refus strict des chevauchements `owns_paths` dans le même arbre de travail (plus `strict_path_locks: true` / `--strict-paths` pour refuser aussi les chevauchements entre worktrees distincts), worktrees liés et `ForkedSessionError` bloquent les conflits avant le merge.
- **Faux « terminé » non vérifiés :** Les agents crient victoire sans relancer les tests — SwarmCNS exige des reçus `Owned Files SHA-256`, Holdouts aveugles et revue `Writer != Auditor`.
- **Coûts incontrôlés & boucles silencieuses :** Les agents brûlent des tokens en boucle — coupe-circuits, plafonds budgétaires, quarantaine et watchdogs stoppent le gaspillage.
- **Dépendance cloud & IDE unique :** Plutôt qu'un SaaS ou un harnais unique, 100 % de l'état vit dans Git sans serveur, base ni clé API.
- **Bots externes isolés sans mémoire commune :** X, e-mail, CRM et support agissent à l'aveugle — SwarmCNS les unifie dans des flux d'entrée en quarantaine.
- **Absence de garde-fous humains :** Impose une Constitution `Layer 0.5` immuable par les agents, un kill switch `<= 5s` et une confidentialité locale `PRIV-06`.

Comparez avec les usines cloud et frameworks dans la **[Matrice Comparative (`docs/COMPARISON_MATRIX.md`)](../../docs/COMPARISON_MATRIX.md)**.

---

## Capacités Révolutionnaires

- **Metaswarms Multi-IDE & Découverte Ambiante en Git Pur :** Coordonnez Claude Code, Codex, Antigravity, Cursor (Grok Build), Gemini CLI et OpenClaw sur un même dépôt avec **Découverte Ambiante entre Chats**, négociation pré-édition et arbitrage à porte-parole unique (`cns ambient`) — sans serveur cloud, sans DB et sans clé API ([Manuel Metaswarm Local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
- **Vérification Formelle & Test Labs en Conditions Réelles :** Nous avons lancé 20 à 50 agents simultanés — en injectant pannes, contention de verrous, cartes toxiques et arrêts d'urgence en pleine vague — avec **zéro claim perdu, zéro corruption, arrêt en `<= 5s` et latence p95 `<40ms`** (`8/8` suites de l'Autopilot Test Lab, `cns sim-lab`). Sous le capot, de vraies preuves mathématiques : **`78` modules Lean 4 sans `sorry` (`863` théorèmes)**, **`13` modèles TLA+ (`26` configs, `2,99M+` états)** et cliquets AST `<1s` ([docs/VERIFICATION.md](../../docs/VERIFICATION.md)).
- **Chaînes d'Orchestrateur Unique, Suivis Durables & Orchestration Opt-In :** Travaillez sans cérémonie en solo ou pilotez des **Chaînes d'Essaims en Arrière-Plan** multi-flux (`cns chain`) et un **Registre de Suivis** zéro-perte (`cns followon`) entre Chat, Dashboard et **Autopilot v2** — avec **`13` Personas Spécialistes**, **`5` Équipes**, **Workflows Composables** (`/cns-flow`), **Panels Dialectiques** (`/cns-panel`), **Blueprints YAML** (`24` boucles : `19` ingénierie + `5` verticaux / `28` modèles), **Constitution Layer 0.5**, baux CAS distants et **Auto-entretien `$0`** (`cns housekeep`) ([Manuel Cycle Autonome](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)).
- **GraphRAG Local, Recherche `<100ms` & Synthèse Stratégique Locale :** Retrouvez correctifs, décisions et contradictions instantanément via SQLite FTS5 + Personalized PageRank (`cns recall`), `cns find` et des **Synthèses Stratégiques** strictement locales à la demande (`cns digest --strategy`) ([Manuel Knowledge Factory](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md)).
- **Hub de Bots Externes, Multi-Flux & OpenAPI 3.x Au-Delà du Code :** Routez X, e-mail, CRM, support et specs **OpenAPI 3.x gouvernées** avec dry-run par défaut (`cns openapi`) via `cns_routing.yaml`, `cns_intake_add` / `cns_intake_resolve` et webhooks signés ([Manuel Bots Externes](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md)).
- **Dashboard Offline 14 Langues, FinOps & Serveur MCP/ACP Compact :** UI sans CDN (`2,731` clés UI × `14` langues incl. RTL arabe/hébreu, Plan Métro, cockpit Chaînes & Suivis, Graphe de Connaissances, résolution des Conflits Ambiants, Radar de Dérive Upstream), FinOps par carte, SPI `cns_extensions`, `cns acp serve` et **`86` outils MCP** (`core` compact de `20` par défaut) ([Manuel MCP Chief of Staff](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)).
- **Confidentialité Zero-Trust (`PRIV-06`) & Liberté Fair Source :** Quatre postures de confidentialité, sandboxing OCI et `FSL-1.1-Apache-2.0` Core + `Apache-2.0` Edge — **100 % gratuit en interne** pour particuliers, chercheurs et entreprises ([SECURITY.md](../../SECURITY.md) · [docs/LICENSING.md](../../docs/LICENSING.md)).

---

## Démarrage Rapide (60 Secondes)

Requiert **Git** et **Python 3.10+** (`PyYAML`) sur macOS ou Linux.

```sh
# 1. Installer le CLI SwarmCNS et le serveur MCP depuis PyPI
pip install swarmcns

# 2. Initialiser votre dépôt Git (configuration sûre et réversible ; --profile light par défaut, ou --profile full)
cns init --repo .

# 3. Créer, réclamer, vérifier par de vrais tests et livrer une carte
cns new S1-01 --epic specs/EPIC_001_APP --title "Implement auth"
cns claim S1-01 --agent agent-1 --epic specs/EPIC_001_APP --owns-paths src/auth.py
cns verify S1-01 --epic specs/EPIC_001_APP -- pytest -q
cns release S1-01 --agent agent-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP

# 4. Ouvrir le Dashboard local en direct (loopback 127.0.0.1 uniquement)
cns ui
```

Ou collez le **[Prompt de Démarrage](../../instructions/GET_STARTED_PROMPT.md)** dans n'importe quel agent (ou essayez sur une copie isolée via le **[Prompt Dry Run](../../instructions/DRY_RUN_PROMPT.md)**). Voir **[QUICKSTART](QUICKSTART.fr.md)** et **[docs/INSTALLATION.md](../../docs/INSTALLATION.md)** pour les plugins et mises à niveau sûres.

**Compatible avec :** Claude Code · OpenAI Codex · Google Antigravity · Gemini CLI · Grok Build (Cursor) · OpenClaw · Cognition Devin · OpenCode · Cline · Roo Code · Windsurf · Zed · Block Goose · Sourcegraph Amp · VS Code / GitHub Copilot · Claude Desktop · Nous Research Hermes · LangGraph · CrewAI · Google ADK · OpenAI Agents SDK · PydanticAI · et tout client MCP ou ACP.

---

## Façons d'Utiliser SwarmCNS

**Noyau léger par défaut** — commencez au Niveau 0 avec de simples cartes Git (`new` → `claim` → `verify` → `release`) ; équipes, workflows, panels, Autopilot et auto-entretien restent 100 % optionnels :

- **Développeur Solo :** Cartes sans friction, `DECISIONS.md` persistant, worktrees et Mémoire Négative `cns rewind` pour ne jamais perdre le fil ([Guide Utilisateur](../../docs/USER_GUIDE.md) · [Manuel Worktree & `cns rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md)).
- **Metaswarm Multi-IDE :** Lancez Antigravity `/swarm`, Claude Code, Codex, Cursor, Gemini CLI et OpenClaw sur le même dépôt sans collisions ([Manuel Metaswarm Local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [Sécurité](../../SECURITY.md)).
- **Équipes, Workflows, Panels Dialectiques & Blueprints (Optionnel) :** Activez `5` équipes (`core_delivery`, `research_lab`, `product_discovery`, `program_governance`, `design_studio`), `13` personas, workflows récursifs (`/cns-flow`), Panels Dialectiques (`/cns-panel`) et `24` blueprints YAML (`19` ingénierie + `5` boucles de démarrage verticales) ([Manuel Workflows, Équipes et Panels](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)).
- **Hub de Bots Externes (Hors Code) :** Reliez bots X, e-mail, CRM et support via `inbox_only` MCP (`cns_intake_add` / `cns_intake_resolve`) ([Manuel Bots Externes](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md) · [Boîte & Pont E-mail](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md)).
- **Autopilot v2 Optionnel & Auto-entretien `$0` :** Activez `cns dispatch` (`/cns-autopilot`, `cns autopilot report`, `cns_autopilot_report`) aux Niveaux 0–5 sous la Constitution **Layer 0.5**, kill switch `<= 5s` et `$0` `cns housekeep`. Testez à `$0` dans l'**[Advanced Test Lab](../../examples/advanced-test-lab/README.md)** (`python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json`) ([Manuel Cycle Autonome](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)).

### Choisissez Votre Niveau d'Autonomie (Levels 0–5)

| Niveau | Mode | Point d'Entrée Principal | Garde-Fous Clés |
| :--- | :--- | :--- | :--- |
| **0–1** | **Mémoire Git Solo & File Guidée** | `cns new` → `claim` → `verify` → `release`, `/cns-next` | Zéro cérémonie, POSIX `flock`, reçus SHA-256 |
| **2** | **Swarms, Équipes & Panels Coordonnés** | `/swarm`, `/cns-flow`, `/cns-panel`, `cns teams` | Verrous `owns_paths`, `13` personas (`can_edit_code: false`), `awaiting: human` |
| **3–4** | **Autopilot Canari & Multi-Vague Bornée** | `/cns-autopilot dry-run` → `start --once` / `--profile engineer` | Worktrees isolés, plafonds budgétaires, `Writer != Auditor`, kill switch `<= 5s` |
| **5** | **Autopilot Continu par Réflexes** | `cns reflex eval` + `cns service install` + `/cns-govern` | Constitution Layer `0.5`, blocage `DEC-*`, Causal Rollback, mur humain `L4` |

---

## Capacités de la Plateforme en Bref

| Capacité | Ce Que SwarmCNS Apporte | Détails |
| :--- | :--- | :--- |
| **Vérification Formelle & Test Labs** | **78 modules Lean 4** (`683` théorèmes publics / `863` au total, `0 sorry`), **13 modèles TLA+** (`26` configs, `2,99M+` états), cliquets AST `<1s`, **Autopilot Test Lab** `$0` (`8/8` suites, `36/36` checks, `cns sim-lab`) et **Simulation 20–50 Agents** (`0` double-claim, `0` corruption, `0` perte, `p95 <= 36ms`). | [docs/VERIFICATION.md](../../docs/VERIFICATION.md) · [Manuel Vérification Formelle](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) |
| **Serveur MCP & ACP Natif** | MCP `stdio` et HTTP loopback sans dépendance (**`86` outils sur `6` profils** : `core` `20` par défaut, `readonly` `43`, `owner_readonly` `43`, `inbox_only` `2`, `cos` `84`, `full` `86`), `16` presets client, recettes de frameworks (`LangGraph`, `CrewAI`, `Google ADK`, `OpenAI Agents SDK`) et `cns acp serve`. | [Manuel MCP Chief of Staff](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Profils MCP](../../docs/CLI_REFERENCE.md#least-privilege-mcp-profiles--tool-tiers) |
| **Plugins IDE Officiels & Upgrades** | Installation **3 couches sans conflit** sur **10 écosystèmes IDE** + **6 marketplaces** (`17` commandes `/cns*`, `18` skills, `0` surcoût de contexte) et `--upgrade` en `<5s`. | [docs/INSTALLATION.md](../../docs/INSTALLATION.md) · [Manuel Plugins IDE](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md) |
| **GraphRAG Local & Recherche Rapide** | SQLite FTS5 `0o600` + graphe 2-hop (`cns recall`) et `cns find`, rafraîchissement incrémental `<100ms` et partitionnement strict `PRIV-06`. | [Knowledge Factory](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md) · [Manuel Recall](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md) |
| **Modules, Blueprints & `cns_extensions` SPI** | Noyau léger (`PyYAML` + stdlib), `8` modules optionnels, `28` modèles, `24` blueprints (`19` ingénierie + `5` verticaux), `13` personas, `5` équipes, `4` workflows et `47` Manuels Opérationnels. | [Carte Plateforme](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [47 Manuels](../../docs/handbooks/README.md) |

---

## Nouveautés dans `v2.5.2`

- **Contrôle renforcé des références privées et portes de confidentialité et d'audit plus sûres (`v2.5.2`) :** Chaque champ de relation d'une carte est désormais vérifié pour détecter les liens vers des cartes et épopées privées, les ID privés exacts sont repérés et les journaux CI affichent un court code `private-ref:` au lieu de l'ID privé. Les fichiers de configuration illisibles et l'historique Git tronqué ou superficiel bloquent désormais au lieu de passer silencieusement, les hooks Git vérifient exactement ce que vous commitez et poussez, le masquage des clés `age` est plus sûr, les valeurs de visibilité inconnues sont traitées strictement et `ssh-keygen` n'est cherché que dans des chemins système de confiance, y compris NixOS et Linuxbrew ([`CHANGELOG.md#252--2026-12-18`](../../CHANGELOG.md#252--2026-12-18)).

### Versions Récentes

- **Hooks Natifs OpenCode, Taux de Cache Prompt FinOps & Auto-Attribution, Auto-Import Opt-In & Service Dashboard Permanent (`v2.5.1`) :** Livre le plugin TypeScript sans dépendance pour OpenCode (`plugins/opencode-swarmcns/cns.ts` installé via `scripts/install_plugin.py --target opencode` avec garde `tool.execute.before`, injection en direct des directives `.cns-board/` et suivis, `cns doctor` `DOC-10` et audit `cns verify-repo`) ; calcule des ratios exacts de cache prompt pour Antigravity, Claude Code et Codex (`cns usage leaderboard --json` + KPI et colonne dans le Dashboard 14 langues, `2,731` clés), l'auto-attribution par session IDE et fenêtre de réclamation univoque, ainsi que les tarifs `gemini-4-hydrogen-tiered-high` (+ variantes Gemini 4) ; ajoute l'option désactivée par défaut **Auto-Import IDE Costs** dans les Paramètres, le service loopback `cns site service install|uninstall|status|restart` (`launchd`/`systemd --user`) avec redémarrage automatique lors de la mise à niveau `~/.cns`, ainsi que l'épinglage IP du transport distant et le polissage mobile ([`CHANGELOG.md#251--2026-12-17`](../../CHANGELOG.md#251--2026-12-17)).

- **Radar de Dérive Upstream Zéro-Bruit Opt-In & Auto-Maintenance Graduée (`v2.5.0`) :** Surveille sur option (désactivé par défaut) les CLI externes sans dépendance, spécifications MCP, intégrations IDE et adaptateurs SDK, filtre le bruit des sorties courantes afin que seules les dérives cassantes, protocolaires ou de sécurité ouvrent des alertes dédupliquées en boîte de réception, protège les dépôts consommateurs par des garde-fous stricts de frontière de noyau et Lean 4 (`78` modules / `683` publics / `863` théorèmes au total) sur les modes `report_only`, `approve_pr` et `autopilot_patch` opt-in, ajoute une CI hebdomadaire isolée Live-SDK Canary (`LangGraph`, `CrewAI`, `Google ADK`, `OpenAI Agents SDK`), ajoute l'outil MCP en lecture seule `cns_upstream_status` (`86` outils au total tout en gardant `core=20`), ajoute les contrôles Radar dans le Dashboard 14 langues et améliore la fiabilité CI Ubuntu ([`CHANGELOG.md#250--2026-12-16`](../../CHANGELOG.md#250--2026-12-16) · [Manuel Radar de Dérive Upstream](../../docs/handbooks/UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md)).

- **Finitions Communautaires — Avertissements MCP `cns_claim`, `strict_path_locks` et Tampons `source_id` (`v2.4.1`) :** Retourne directement les avertissements de chevauchement inter-worktrees et de chemins additifs partagés dans les réponses de MCP `cns_claim` et CLI `cns claim --json`, met en avant `strict_path_locks: true`, ajoute des tampons `source_id` conformes à `PRIV-06` aux artefacts exportés et accélère la CI macOS ([`CHANGELOG.md#241--2026-12-16`](../../CHANGELOG.md#241--2026-12-16)).

- **Porte de Cohérence Preflight à Deux Niveaux, Adoption Légère, Ergonomie d'Essaim, Interopérabilité de Frameworks et QA Locale Devcontainer (`v2.4.0`) :** Ajoute des contrôles de cohérence inter-épiques en `<200ms` (`cns preflight` / MCP `cns_preflight_check`, `85` outils MCP en gardant `core=20`), les profils `cns init --profile light|full` + `cns upgrade-profile` réversible et des indices discrets `cns hints`, les outils quotidiens et de provenance (`cns today`, `cns find --since`, `cns knowledge coverage`, pondération de provenance dans recall, triage des correctifs récupérés, `reads_paths` + `cns stale --rerun` optionnel, amorçage CoW des worktrees, `shared_additive_paths` + hooks merge-driver, garde anti-rebase au réveil), des recettes sans dépendance cœur pour **LangGraph, CrewAI, Google ADK et OpenAI Agents SDK** ([examples/integrations/agent-frameworks/](../../examples/integrations/agent-frameworks/README.md)), la QA éphémère locale Docker/Colima Devcontainer (`cns qa-gate devcontainer`) et `4` nouvelles matrices Lean 4 (`77` modules / `674` publics / `854` au total, `0 sorry`) ([`CHANGELOG.md#240--2026-12-16`](../../CHANGELOG.md#240--2026-12-16)).
- **Durcissement du Parcours Hebbien GraphRAG Confirmé par l'Usage (`v2.3.3`) :** Remplace l'auto-renforcement à la simple requête par une co-activation réelle et une confirmation d'usage — les renforcements à la requête s'appliquent uniquement aux ponts ancre-à-ancre directement trouvés, les voisins non visités attendent dans une fenêtre de 15 minutes partitionnée `PRIV-06` confirmée à l'ouverture (`cns brief`, MCP `cns_card_read`, Dashboard `/api/doc`) ou à la citation lors de la clôture (`cns release --status done`), les appels internes passent `reinforce=False`, et la porte de signal à 64 états est prouvée en Lean 4 ([`CHANGELOG.md#233--2026-12-16`](../../CHANGELOG.md#233--2026-12-16)).
- **Audit Unifié Next-Batch, Notes de Travail Brouillon vs. Relues & Bannière de Mise à Jour (`v2.3.2`) :** Exécutez `cns next` (ou `cns_next_batch` MCP) pour un lot de triage `$0` à l'échelle du dépôt couvrant l'ingestion en quarantaine, les cartes rapides, les suivis ouverts, les clôtures, les brouillons et le travail prêt (niveaux de politique Autopilot `tier1`/`tier2`/`tier3`), distinguez les notes de travail d'agents non relues avec `cns new --draft`, `cns review` et `cns recall --reviewed-only`, et affichez une bannière hors ligne masquable **What's New** ainsi qu'un filtre par plateforme matérielle dans **Experiments** sur les 14 langues du Dashboard (`2,634` clés) ([`CHANGELOG.md#232--2026-12-15`](../../CHANGELOG.md#232--2026-12-15)).

- **Clarté Inactif/Planifié vs. Actif, Collecteur Mécanique de Suivis & Finition Mobile (`v2.3.1`) :** Étiquette les pairs ambiants en `[running:<card>]`, `[editing:<paths>]` ou `[idle]` avec compteurs `(R running, E editing)`, affiche l'`execution_state` dérivé des épics (`planned | idle | running | blocked | complete`) dans le CLI, `cns top` et le Dashboard 14 langues, collecte mécaniquement les `## Follow-on tasks` via un hook `Stop` `$0` + balayage `PreInvocation` `<50ms` + `cns release --followon`, et ajoute un dégagement mobile pour le bouton Chat dans `#boardChainsFollowonsPanel` ([`CHANGELOG.md#231--2026-12-15`](../../CHANGELOG.md#231--2026-12-15)).
- **Chaînes d'Essaims en Arrière-Plan, Registre de Suivis & GraphRAG Hebbien (`v2.3.0`) :** Pilotez des chaînes multi-flux déclaratives depuis un seul chat Orchestrateur (`cns chain`), suivez les éléments `cns followon` sans aucune perte dans Chat, Dashboard 14 langues et Autopilot v2, renforcez les chemins GraphRAG fréquents par apprentissage hebbien cloisonné par confidentialité + plancher de décroissance `0.20` (`cns recall`), lancez des dépôts hors ingénierie avec `5` blueprints verticaux, générez des synthèses stratégiques locales `$0` (`cns digest --strategy`) et vérifiez avec `70` modules Lean 4 / `13` modèles TLA+ ([`CHANGELOG.md#230--2026-12-14`](../../CHANGELOG.md#230--2026-12-14)).
- **Fiabilisation Terrain, Auto-ID Atomique, `cns_card_status` dans MCP `core` & `cns status --reopen` (`v2.2.4`) :** Verrou `--auto-id` concurrent, hachage d'épinglage strictement privé pour les flux non privés, résolution unifiée `--epic` court, index `cns find --stream` v3, `cns_card_status` dans MCP `core` à `20` outils et réouverture `cns status <ID> todo --reopen` ([`CHANGELOG.md#224--2026-12-14`](../../CHANGELOG.md#224--2026-12-14)).
- **Découverte Ambiante entre Chats & Pont OpenAPI 3.x Gouverné (`v2.2.3`) :** Silencieux en solo, négociation automatique des chevauchements (`cns_edit_guard.py`), porte-parole unique (`cns ambient`), réponse 14 langues au Dashboard et pont REST dry-run par défaut (`cns openapi`) ([`CHANGELOG.md#223--2026-12-14`](../../CHANGELOG.md#223--2026-12-14)).
- **Refonte Zero-Loss de `README.md` & `llms.txt` (`v2.2.2`) :** Façade claire appuyée par `docs/CLI_REFERENCE.md`, `docs/DASHBOARD_TOUR.md`, `docs/INSTALLATION.md` unifié, [`llms.txt`](../../llms.txt) à la racine et synchro en 7 langues `docs/i18n/README.*.md` ([`CHANGELOG.md#222--2026-12-13`](../../CHANGELOG.md#222--2026-12-13)).
- **Auto-Entretien `$0` & Autopilot v2.2 (`v2.2.0`–`v2.2.1`) :** Nettoyage sans suppression sous porte Lean 4 à `576` états (`cns housekeep`), bilans `$0` (`cns autopilot report`), escalade 4 niveaux, baux CAS distants et Niveaux 0–5 ([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)).
- **Restez Informé (`updates.swarmcns.ai`) :** Abonnez-vous sur **[https://updates.swarmcns.ai](https://updates.swarmcns.ai)** ou consultez l'historique complet dans **[CHANGELOG.md](../../CHANGELOG.md)**.

---

## CLI Essentiel (6 Commandes Quotidiennes)

| Commande | Rôle |
| :--- | :--- |
| `cns ready --epic specs/EPIC_001_APP` | Lister les cartes dont toutes les dépendances sont terminées |
| `cns claim S1-01 --agent a1 --epic specs/EPIC_001_APP --owns-paths src/a.py` | Verrouiller atomiquement une carte et déclarer ses fichiers |
| `cns verify S1-01 --epic specs/EPIC_001_APP -- pytest -q` | Enregistrer un reçu SHA-256 infalsifiable |
| `cns release S1-01 --agent a1 --status done --note "Tests green" --epic specs/EPIC_001_APP` | Libérer le verrou et marquer la tâche terminée |
| `cns recall "auth token" --limit 8` / `cns digest --strategy` | Rechercher la mémoire GraphRAG locale ou générer un brief stratégique local |
| `cns chain status` / `cns followon list` / `cns doctor` | Inspecter les chaînes d'essaims, le registre de suivis ou `DOC-01`..`DOC-21` |
| `cns upstream status` / `cns upstream check --dry-run` | Inspecter les veilles opt-in d'écosystèmes externes sans bruit |

```sh
# Boucle quotidienne en 4 commandes (ou `cns ui` pour le Dashboard en direct)
cns ready --epic specs/EPIC_001_APP
cns claim S1-01 --agent agent-1 --epic specs/EPIC_001_APP --owns-paths src/app.py
cns release S1-01 --agent agent-1 --status done --note "Tests green" --epic specs/EPIC_001_APP
cns checkpoint --epic specs/EPIC_001_APP

# Chaînes d'orchestrateur unique, suivis durables, brief stratégique local & radar upstream optionnel
cns chain status
cns followon list
cns digest --strategy
cns upstream status
```

Retrouvez chaque sous-commande, opération board, sandbox et option MCP dans la **[Référence CLI (`docs/CLI_REFERENCE.md`)](../../docs/CLI_REFERENCE.md)**.

---

## Licence Fair Source, Genèse & Communauté

### Licence Fair Source (`FSL-1.1-Apache-2.0` Core + `Apache-2.0` Edge)

- **100 % gratuit pour usage personnel, académique, recherche et entreprise interne :** Particuliers, startups et entreprises peuvent utiliser librement SwarmCNS (`FSL-1.1-Apache-2.0`, `Copyright (c) 2026 Nova Spivack`) dans leurs dépôts personnels ou commerciaux, avec conversion automatique en **`Apache-2.0`** après 2 ans ([LICENSE](../../LICENSE) · [Guide de Licence (`docs/LICENSING.md`)](../../docs/LICENSING.md)).
- **Composants Edge `Apache-2.0` :** Actions CI (`actions/cns-proof-check/`), plugins IDE (`plugins/`), skills et modèles CI (`examples/ci/`) sont sous **`Apache-2.0`**. *(Les versions historiques `<= v1.10.x` publiées sous `novaspivack/eos` restent sous `AGPL-3.0-only` ; licences commerciales OEM/hébergées via **[support@swarmcns.ai](mailto:support@swarmcns.ai)**.)*
- **Limites Opérationnelles :** SwarmCNS est un plan de contrôle local Git — les écritures de fichiers utilisent POSIX `flock` + `fsync` atomiques, les checkpoints multi-fichiers sont des mises à jour coordonnées à écrivain unique et le Dashboard écoute uniquement en loopback (`127.0.0.1` / `localhost` / `::1`) en lecture seule sauf `--writable` ([Architecture](../../docs/ARCHITECTURE.md) · [Security Model](../../SECURITY.md)).

### Genèse & Crédits Multi-Agents

SwarmCNS est né de l'écriture d'environ **15 millions de lignes de code agentique** sous Cursor, Claude Code, Codex et Antigravity — puis s'est développé en utilisant SwarmCNS lui-même pour orchestrer des Metaswarms multi-IDE sur son propre dépôt. Créé et maintenu par **Nova Spivack**, co-construit avec :

1. **Antigravity** — Bâtisseur principal et orchestrateur Metaswarm de `v0.1` à `v2.5.2` pour le CLI Git, le serveur MCP, le Dashboard local, les modules et la vérification formelle.
2. **Claude Code** — Codéveloppement multi-IDE, contributions Theory & Reasoning et tests multi-sessions.
3. **Codex** — Tests de coordination multi-IDE, raffinement CLI et revues de code.
4. **Grok Build (ex-Cursor)** — Tests de coordination, intégration workspace et itérations UI.

### Contribuer, Sécurité & Communauté

- **Contributions & Sécurité :** PR bienvenues selon **[CONTRIBUTING.md](../../CONTRIBUTING.md)** et **[CLA.md](../../CLA.md)** ; signalez toute faille ou demande privée à **[support@swarmcns.ai](mailto:support@swarmcns.ai)** ([SECURITY.md](../../SECURITY.md)).
- **Étoile, Inscription & Discussions :** **[Mettre une Star](https://github.com/swarmcns/swarmcns)** · **[S'inscrire sur updates.swarmcns.ai](https://updates.swarmcns.ai)** · **[Rejoindre GitHub Discussions](https://github.com/swarmcns/swarmcns/discussions)**.
