<!-- cns-i18n-source: README.md -->
<!-- cns-i18n-source-sha256: 64bb0bede24960eb88fe07af040528cfbe1d86cbb8c537374b64e32cfbb8c2b0 -->
<!-- mcp-name: ai.swarmcns/swarmcns -->

# SwarmCNS™ : OS multi-agents Fair Source et natif Git

[![CI](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml/badge.svg)](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml)
[![Verified by SwarmCNS](https://github.com/swarmcns/swarmcns/actions/workflows/cns-pr-proof.yml/badge.svg)](https://github.com/swarmcns/swarmcns/actions/workflows/cns-pr-proof.yml)
[![Release](https://img.shields.io/github/v/release/swarmcns/swarmcns)](https://github.com/swarmcns/swarmcns/releases/latest)
[![License: Fair Source (FSL-1.1-Apache-2.0)](https://img.shields.io/badge/License-FSL--1.1--Apache--2.0-blue.svg)](../../LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](../../requirements.txt)
[![Follow @swarmcns on X](https://img.shields.io/badge/X-@swarmcns-000000?logo=x&logoColor=white)](https://x.com/swarmcns)
[![Follow @novaspivack on X](https://img.shields.io/badge/X-@novaspivack-000000?logo=x&logoColor=white)](https://x.com/novaspivack)

> **SwarmCNS est le système nerveux agentique.**
> **Une couche de coordination multiplateforme révolutionnaire pour les agents IA et les essaims.**

SwarmCNS est le plan de contrôle 100 % gratuit et natif Git qui relie les agents de code que vous payez déjà entre chats, IDE et machines dans de simples fichiers Git — transformant des outils isolés en un essaim d'ingénierie à mémoire persistante, sans collision et formellement vérifié, sans serveur cloud, sans base de données et sans clé API.

- **Metaswarms inter-IDE :** Coordonnez des chats, outils et ordinateurs distincts (Claude Code, OpenAI Codex, Antigravity, Cursor, Gemini CLI, OpenClaw) sur le même dépôt via des prises en charge atomiques, des verrous de périmètre de fichiers et un tableau synchronisé par Git — sans serveur cloud ni clé API.
- **La preuve plutôt que l'optimisme :** Les tâches ne se ferment qu'avec des reçus de vérification SHA-256 infalsifiables, des scénarios Holdout aveugles optionnels et une revue mécanique inter-modèles (`Writer != Auditor`), soutenus par des invariants formels Lean 4 et TLA+.
- **Autonomie constitutionnelle :** Restez sans cérémonie en solo ou activez en option Autopilot v2 gouverné par une Constitution IA par défaut immuable pour les agents (`Layer 0.5`), des réflexes déterministes à `$0` et un kill-switch global `<= 5s`.

> **Noyau léger par défaut — tous les personas, équipes, workflows composables, panels, portes et routage de modèles sont 100 % sur option (opt-in).** Le développement quotidien en solo ou en petit essaim ne requiert aucune configuration supplémentaire au-delà de simples cartes Git (`new` → `claim` → `verify` → `release`).

[Démarrage rapide](QUICKSTART.fr.md) · [Carte de la plateforme](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [Matrice comparative](../../docs/COMPARISON_MATRIX.md) · [**Aide-mémoire CLI**](#aide-mémoire-cli) · [**FAQ (106 Q&R)**](../../docs/FAQ.md) · [**Manuels (46 guides)**](../../docs/handbooks/README.md) · [Permissions des agents](../../docs/AGENT_PERMISSIONS.md) · [Vocabulaire](../../docs/VOCABULARY.md) · [Modèle de sécurité](../../SECURITY.md) · [Vérification](../../docs/VERIFICATION.md)

![SwarmCNS — The Agentic Nervous System for AI Coding Agents](../../docs/images/swarmcns-cover.png)

### Fonctionne avec

- **IDE et éditeurs IA :** Claude Code · OpenAI Codex · Grok Build (Cursor) · Antigravity · Gemini CLI · VS Code / GitHub Copilot · Windsurf · Zed · OpenCode · Cline · Roo Code · Goose · Amp
- **Agents autonomes et distants :** OpenHands · Cognition Devin · OpenClaw · Nous Hermes · runners cloud headless (`superplane`, GitHub Actions) · Google Workspace Gemini (`@gmail.com`) + Cloudflare Email Worker
- **Protocoles ouverts :** MCP (`71` outils sur `6` profils — défaut compact `core` à `20` outils ; `readonly`/`owner_readonly`/`inbox_only`/`cos`/`full` + HTTP loopback) · Agent Client Protocol (ACP) · OTLP FinOps

### Comparaison de SwarmCNS avec les usines logicielles, harnais d'agents et frameworks

Les usines logicielles hébergées exécutent des agents sur des serveurs distants, les harnais d'agents encapsulent une seule boucle de codage et les frameworks SDK vous demandent de bâtir votre propre couche d'orchestration. **SwarmCNS est le plan de contrôle 100 % gratuit, local-first et natif Git qui coordonne, mémorise et vérifie *tous* les agents de codage IA que vous utilisez déjà (`Claude Code`, `Codex`, `Antigravity`, `Cursor`, `Gemini CLI`, `OpenClaw`, etc.) dans votre propre dépôt** — sans serveur, sans base de données et sans qu'aucune donnée ne quitte votre machine.

Consultez la comparaison détaillée face aux usines logicielles hébergées/auto-hébergées, harnais d'agents et frameworks multi-agents (et comment SwarmCNS s'y associe) : **[Matrice Comparative SwarmCNS (`docs/COMPARISON_MATRIX.md`)](../../docs/COMPARISON_MATRIX.md)**.

### Mettez une étoile au dépôt, suivez les sorties

**Suivez-nous sur X :** **[@swarmcns](https://x.com/swarmcns)** — compte officiel sur X · **[@novaspivack](https://x.com/novaspivack)** — créateur de SwarmCNS

Si SwarmCNS facilite votre workflow multi-agents, laissez une **Étoile**, activez **Watch → Custom → Releases** (ou abonnez-vous au [flux Atom des releases](https://github.com/swarmcns/swarmcns/releases.atom)) et échangez dans **[GitHub Discussions](https://github.com/swarmcns/swarmcns/discussions)**.

> [!TIP]
> **🌐 Langues d'accueil (8) :** 🇺🇸 [English](../../README.md) · 🇨🇳 [简体中文](README.zh-CN.md) · 🇯🇵 [日本語](README.ja.md) · 🇰🇷 [한국어](README.ko.md) · 🇪🇸 [Español](README.es.md) · 🇧🇷 [Português](README.pt-BR.md) · 🇩🇪 [Deutsch](README.de.md) · 🇫🇷 **Français**
>
> *Ces 8 pages constituent la porte d'entrée multilingue pour démarrer rapidement — l'**interface interactive du tableau de bord SwarmCNS** prend quant à elle en charge **14 langues** (dont l'arabe et l'hébreu en RTL) via **Paramètres → Langue**.*
>
> La version [anglaise (`README.md`)](../../README.md) fait foi en tant que source canonique ; les améliorations par PR de locuteurs natifs sont les bienvenues.

---

## Pourquoi SwarmCNS existe

Quiconque développe de vrais logiciels ou mène des projets de recherche avec des agents de code IA (**Antigravity, Claude Code, Codex, Grok Build (anciennement Cursor)** ou des essaims multi-agents) se heurte rapidement aux mêmes limites :

- **Érosion du contexte et amnésie de session :** Les longues conversations sont compactées ou réinitialisées, et les agents oublient les décisions d'architecture, les bugs ouverts ou la raison d'être d'une contrainte établie la veille.
- **Dérive d'état :** Les plans vivent dans un fichier Markdown, les cases à cocher dans un autre et les résumés de conversation dans un troisième — jusqu'à ce que personne ne sache plus ce qui est réellement terminé, bloqué ou sûr à entreprendre ensuite.
- **Déclarations « terminé » non vérifiées :** Les agents marquent des tâches comme achevées alors que le code a changé ensuite ou que les tests n'ont jamais été relancés.
- **Collisions multi-agents et humaines :** Un humain repriorise ou modifie une tâche pendant qu'un worker d'essaim y travaille activement, ou des agents en parallèle écrasent les mêmes fichiers.
- **Chats isolés et essaims cloisonnés :** Même au sein d'une seule application de code — ou entre différents outils et postes de coéquipiers — des conversations et des essaims distincts n'ont aucun moyen natif de se parler, de négocier la propriété des fichiers ou de se mettre en pause proprement sans se marcher dessus.

SwarmCNS est né directement de l'écriture d'environ **15 millions de lignes de code agentique** sur Cursor, Claude Code, Codex et Antigravity ([lire l'histoire d'origine](#comment-swarmcns-a-été-conçu)). Vos modèles de code et IDE sont les **cerveaux** ; SwarmCNS est le **système nerveux natif Git** qui les connecte — apportant une mémoire partagée (`DECISIONS.md`, GraphRAG `cns recall`, mémoire négative `cns rewind`), des réflexes locaux à `$0` avant de réveiller un LLM, la coordination et la signalisation (`.cns-board/`, verrous atomiques, réservations de chemins) ainsi que l'homéostasie de sécurité (garde-fous constitutionnels, régulation budgétaire, kill-switch `<= 5s`, reçus de vérification infalsifiables).

### Pourquoi SwarmCNS démultiplie les essaims intégrés aux IDE

Les essaims intégrés aux IDE coordonnent déjà des sous-agents au sein d'une même session de chat. SwarmCNS ne les remplace pas — il apporte la **mémoire persistante, les garde-fous et le pont inter-outils** dont chaque essaim réel a besoin :

- **Mémoire qui survit aux redémarrages et compactions :** L'état des cartes, les décisions (`DEC-*`), les tentatives passées échouées (`cns rewind`) et la connaissance hybride (`cns recall`) survivent à toute réinitialisation de session.
- **Verrous atomiques sur les fichiers et worktrees sans collisions :** Les agents parallèles revendiquent des périmètres explicites et des worktrees isolés avant d'éditer, empêchant tout écrasement silencieux.
- **Preuves cryptographiques plutôt que confiance aveugle :** Tout travail achevé exige de vrais tests, des reçus de commande SHA-256, un audit inter-modèles (`Writer != Auditor`) et des règles prouvées en Lean 4.
- **Pont Metaswarm inter-IDE :** Reliez une session Claude Code, un essaim Antigravity, Codex CLI et Gemini CLI dans le même dépôt sur un tableau et un protocole unifiés.

[↑ Haut de page](#table-des-matières)

---

## Démarrage rapide (60 secondes)

```sh
# 1. Installer dans n'importe quel dépôt Git existant (sans npm, Node ni base de données)
uvx swarmcns init

# 2. Ou installer directement depuis la source
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo

# 3. Ouvrir le tableau de bord local en boucle locale uniquement
python3 cns/epic.py site serve --writable --port 8765
```

> Vous voulez les prompts automatisés en 1 ligne, les plugins IDE officiels et les mises à niveau sûres ? Voir **[Configuration complète, Plugins IDE officiels et Mises à niveau sûres](#configuration-complète-plugins-ide-officiels-et-mises-à-niveau-sûres)** ci-dessous ou consultez **[QUICKSTART.fr.md](QUICKSTART.fr.md)**.

[↑ Haut de page](#table-des-matières)

---






## Table des matières

> **Arborescence complète de la plateforme (`1.` – `11.3`) :** Vous cherchez une carte hiérarchique numérotée de tous les sous-systèmes, intégrations, garde-fous, modules optionnels, méthodologies et manuels de SwarmCNS ? Accédez directement à la **[Carte d'Architecture et de Capacités SwarmCNS (`docs/PLATFORM_ARCHITECTURE_MAP.md`)](../../docs/PLATFORM_ARCHITECTURE_MAP.md)**.

1. [Façons d'utiliser SwarmCNS](#façons-dutiliser-swarmcns)
   - [1. Développement quotidien dans un seul IDE](#1-développement-quotidien-dans-un-seul-ide)
   - [2. Développement quotidien sur plusieurs IDE simultanément](#2-développement-quotidien-sur-plusieurs-ide-simultanément)
   - [3. Metaswarms (Essaims d'essaims entre chats, IDE et machines)](#3-metaswarms-essaims-dessaims-entre-chats-ide-et-machines)
   - [4. Autopilot constitutionnel intelligent en option](#4-autopilot-constitutionnel-intelligent-en-option)
   - [5. Usines métiers et cas d'usage spécialisés](#5-usines-métiers-et-cas-dusage-spécialisés)
2. [Nouveautés de la `v2.2.1`](#nouveautés-de-la-v221)
3. [Configuration complète, Plugins IDE officiels et Mises à niveau sûres](#configuration-complète-plugins-ide-officiels-et-mises-à-niveau-sûres)
4. [Vocabulaire de base et modèle opérationnel](#vocabulaire-de-base-et-modèle-opérationnel)
5. [Metaswarms, multi-IDE et sécurité multi-utilisateurs](#metaswarms-multi-ide-et-sécurité-multi-utilisateurs)
6. [Serveur MCP natif, Orchestrateur Maître et passerelles d'alertes](#serveur-mcp-natif-orchestrateur-maître-et-passerelles-dalertes)
7. [Visite du tableau de bord et démonstration interactive en direct](#visite-du-tableau-de-bord-et-démonstration-interactive-en-direct)
8. [Vérification formelle et garde-fous d'ingénierie](#vérification-formelle-et-garde-fous-dingénierie)
9. [Instructions pour les agents, règles de fonctionnement et chat du tableau de bord](#instructions-pour-les-agents-règles-de-fonctionnement-et-chat-du-tableau-de-bord)
10. [Modules optionnels composables et plans YAML purs](#modules-optionnels-composables-et-plans-yaml-purs)
11. [Aide-mémoire CLI](#aide-mémoire-cli)
12. [Documentation et exemples](#documentation-et-exemples)
13. [Limites opérationnelles](#limites-opérationnelles)
14. [Comment SwarmCNS a été conçu](#comment-swarmcns-a-été-conçu)
15. [Contribution, sécurité et crédits multi-agents](#contribution-sécurité-et-crédits-multi-agents)
16. [Licence](#licence)

---

## Façons d'utiliser SwarmCNS

Commencez au niveau adapté au travail du jour — chaque palier repose dessous sur le même état en fichiers simples sous Git, sans aucune cérémonie superflue lorsque vous travaillez en solo.

### Choisissez votre niveau d'autonomie (Niveaux 0–5)

Commencez au **Niveau 0** pour le codage quotidien — chaque niveau supérieur est 100 % opt-in et conserve dessous toute la sécurité Git, les verrous de fichiers et les reçus de vérification.

| Niveau | Mode | Qui pilote l'exécution | Idéal pour | Commande principale / Point d'entrée | Garde-fous de sécurité |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **0** | **Mémoire Git en solo** | Vous + 1 chat de code | Fonctionnalités quotidiennes, correctifs et conservation des décisions entre réinitialisations de chat | `cns new` -> `claim` -> `verify` -> `release` (`/cns-card`) | Zéro cérémonie, `flock` POSIX, reçus de vérification SHA-256 |
| **1** | **Boucle guidée carte suivante** | 1 agent puisant dans votre file priorisée | Avancer régulièrement sur un petit backlog avec revue humaine par carte | `/cns-next` | Contrôles de précédence, verrou `owns_paths`, `verify` strict |
| **2** | **Essaims, équipes, panels et workflows coordonnés** | Chats/IDE parallèles (`/swarm`) + `13` personas spécialistes, `5` équipes nommées et panels dialectiques hybrides optionnels | Fonctionnalités multi-fichiers, travail multi-IDE, débats d'architecture et pipelines SDLC ou R&D reproductibles | `/swarm` + `/cns-flow`, `/cns-panel`, `cns teams enable` | Verrous disjoints `owns_paths`, personas lecture seule (`can_edit_code: false`), boucliers `awaiting: human` |
| **3** | **Canari Autopilot** *(Premier pas sans surveillance)* | Autopilot local opt-in exécutant **1 carte à la fois** | Tester l'exécution autonome en sécurité sur une tâche bornée ou dans le Test Lab à `$0` | `/cns-autopilot dry-run <epic>` -> `/cns-autopilot start <epic> --once` | Worktree Git isolé, verrou Canari vague 1, profil `basic`, coupe-circuit `<= 5s` |
| **4** | **Autopilot multi-vagues borné** | Autopilot v2 (`3A–3D`) faisant avancer un DAG multi-cartes sous plafonds stricts | Sprints nocturnes avec auto-réparation bornée et Draft PR prêtes le matin | `/cns-autopilot start <epic> --profile engineer --max-waves 2 --budget-cap-usd 5` | Plafonds Green/Amber/Orange/Red, auto-réparation monotone `3A`, `@verifier` inter-modèles, Auto-PR Draft uniquement |
| **5** | **Autopilot continu piloté par réflexes** | Règles locales Reflex à `$0` réveillant les workers uniquement sur événements actionnables | Tri continu de boîte de réception, réparation CI ou usines autonomes multi-jours | `cns reflex eval` + `cns service install` + `/cns-govern` | Constitution `Layer 0.5`, Studio de politiques à 3 choix, blocage `DEC-*`, rollback causal, mur humain `L4` |

**Pile d'orchestration opt-in en 4 couches :** Dès que le Niveau 2+ demande de la structure, composez **`13` Personas Spécialistes** (`cns personas catalog`), **`5` Équipes Nommées** avec sièges `human:<handle>` (`cns teams list`), **Panels Dialectiques Hybrides** (`/cns-panel`) et **Workflows Composables Bornés** (`/cns-flow`, `cns workflow list`) — strictement silencieux sans taxe cognitive s'ils ne sont pas utilisés ([Manuel Workflows, Équipes, Personas et Panels](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)).

**Testez les Niveaux 3–5 en sécurité en 60 secondes (`$0` jetons) :** Exécutez l'Advanced Test Lab en salle blanche dans un dépôt Git temporaire jetable avant de toucher votre vrai projet :

```sh
# Exécuter toutes les suites déterministes Autopilot, Breaker, Panel, Team et Workflow ($0 jetons)
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
```

### 1. Développement quotidien dans un seul IDE

Même avec un seul développeur et un seul IDE (**Antigravity, Claude Code, Codex ou Cursor**), SwarmCNS remplace la mémoire fragile du chat par des cartes pilotées par spécifications, des prises en charge atomiques, des worktrees Git liés et la mémoire négative `cns rewind`. À mesure que votre base de code grandit, les décisions d'architecture, les correctifs passés (`cns recall`) et les reçus de vérification s'accumulent dans Git au lieu de s'évaporer lorsqu'un fil est compacté — et si vous ouvrez deux ou trois conversations parallèles dans ce même IDE, SwarmCNS verrouille les `owns_paths` déclarés afin que des sessions parallèles n'écrasent jamais les fichiers des autres ([Guide utilisateur](../../docs/USER_GUIDE.md) · [Manuel Worktrees et `cns rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md)).

### 2. Développement quotidien sur plusieurs IDE simultanément

Exécutez **Antigravity, Claude Code, Codex et Cursor** côte à côte sur le même dépôt sur une seule machine sans aucune invitation ni aucun serveur. Chaque session prend sa propre carte avec des verrous `owns_paths`, coordonne les contrats via le tableau local inter-sessions (`.cns-board/`), reste protégée contre les collisions de sessions forkées (`ForkedSessionError`) et affiche l'avancement en direct dans le tableau de bord local en loopback ([Manuel Metaswarm local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).

### 3. Metaswarms (Essaims d'essaims entre chats, IDE et machines)

Un **Metaswarm** coordonne plusieurs essaims indépendants entre chats d'IDE distincts, sessions CLI, ordinateurs de coéquipiers ou conteneurs workers dans le cloud au sein d'une même équipe cohérente. Des **Sentinelles de chaînage d'essaims** intégrées permettent aux exécutions nocturnes multi-vagues d'attendre proprement que les commits en amont passent la CI, tandis que le **Program Orchestrator** optionnel (`--role program-lead`) et l'**Orchestrateur Maître** supervisent l'exécution multi-worktree. Pour les contributeurs externes et la synchronisation multi-appareils, SwarmCNS impose la vérification hors dépôt de la chaîne d'approvisionnement (`~/.cns/bin/cns verify-repo`), des sandboxes OCI durcies et des portails publics sans PII (**Community Team Swarm**).

Deux sessions `/swarm` Antigravity indépendantes (`S4-01` et `S4-02`) lancées sans aucune mention du tableau de messages dans l'un ou l'autre prompt — toutes deux se sont découvertes via `AGENTS.md`, ont verrouillé leurs périmètres de fichiers, négocié leur contrat partagé en 5 messages structurés, réussi 107/107 tests combinés et posé leurs commits séquentiels proprement :

![Négociation Metaswarm en direct entre 2 essaims sur le tableau SwarmCNS](../../docs/images/metaswarm-live-negotiation.jpg)

### 4. Autopilot constitutionnel intelligent en option

Les boucles autonomes classiques brûlent aveuglément des jetons et font confiance au code de sortie `0`. L'**Autopilot v2** optionnel de SwarmCNS (`--with-module autopilot`) associe l'exécution bornée `cns dispatch` à une **Constitution IA SwarmCNS par défaut (`Layer 0.5`)** immuable pour les agents, **8 curseurs d'autonomie réglables** dans le **Policy Studio à 3 options** (du plus strictement contraint à la recherche créative d'objectif), des **Réflexes déterministes à `$0`**, un **kill-switch global `<= 5s`** et le **Causal Decision Rollback** qui s'arrête sur les commits humains et préserve les dépendances en diamant ([Manuel Cycle de Vie Autonome](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md) · [Manuel Autopilot, Réflexes, Skills et ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)).

> [!TIP]
> **Routage intelligent des modèles en 3 niveaux (Gardez des exécutions continues rapides et abordables) :** Toujours selon votre choix — pour garder les exécutions continues d'Autopilot rapides et économiques sans sacrifier la rigueur architecturale ni la revue :
> 1. **Couche déterministe à `$0` :** Utilisez `cns reflex` et les déclencheurs `wake_on:` pour le polling, le filtrage de boîte de réception et le triage d'événements (`$0` en jetons LLM).
> 2. **Modèles locaux ou hébergés optimisés en coût pour les boucles continues :** Envisagez de router les longues boucles autonomes d'Autopilot vers des modèles hébergés localement (**Ollama**, **LM Studio**, **vLLM**) ou des modèles hébergés économiques (**DeepSeek**, **OpenRouter** Flash/mini) plutôt que vers des modèles frontier coûteux.
> 3. **Modèles Frontier pour le jugement à fort levier :** Réservez les modèles frontier à l'architecture (`/cns-design`), au débogage multi-fichiers complexe et aux audits indépendants inter-modèles par `@verifier` (`Writer != Auditor`).

### 5. Usines métiers et cas d'usage spécialisés

Parce que le cœur de SwarmCNS repose sur de simples cartes natives Git, des flux et des portes de vérification mécaniques, le même moteur alimente des workflows spécialisés via des modules optionnels sans dépendances et des plans prêts à l'emploi :

- **Usine logicielle :** Transformez les dépôts en quarantaine de `#1 Inbox` (`cns intake`, passerelles e-mail, formulaires Turnstile, synchro Jira/Linear/GitHub) en PR relues et testées avec Paquets de preuve `Verified by SwarmCNS` et score de confiance de merge ([Manuel Inbox et passerelle e-mail](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) · [Manuel Paquets de preuve PR](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md)).
- **Usine de connaissance :** Transformez le savoir-faire dispersé de l'équipe en cartes de connaissance `KFL`/`DEC` versionnées sous Git (*Skills*, *Connaissance métier*, *Accès aux données*) liées au code et aux décisions qu'elles régissent, consultables via GraphRAG `O(N)` `cns recall`. **SwarmCNS ne supprime, ne purge et n'expire jamais silencieusement une connaissance** — les dates d'expiration (`valid_until`, `ttl_days`) sont strictement des rappels non destructifs de révision documentaire ([Manuel Usine de Connaissance Git-Native](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md)).
- **Recherche théorique :** Suivez hypothèses, dérivations, réfutations et alertes `stale_premise` en mathématiques, physique et programmes de recherche ([Manuel Recherche et Théorie](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md)).
- **Essaim de preuves Lean 4 :** Coordonnez 5 à 100+ agents en parallèle démontrant des théorèmes Lean 4 sur des définitions gelées et des fichiers feuilles disjoints avec vérifications automatisées `#print axioms` ([Manuel Essaims de preuves Lean 4](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)).
- **CRM & Business Operations :** Pilotez pipelines partenaires/investisseurs, cadences de prospection et listes de suivi dans des flux privés ignorés par Git avec garde-fous stricts anti-fuite PII — distinct du DevOps/SRE ([Manuel CRM & Business Operations](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md)).
- **AutoResearch / Cliquet d'évaluation :** Exécutez des boucles d'optimisation à oracle mécanique de style Karpathy (`greedy` ou `beam` top-$k$) avec scripts d'évaluation verrouillés et classements en ajout seul ([Manuel Expériences et AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).
- **Orchestrateur Maître / Chief of Staff et Flotte de Bots Externe :** Connectez OpenClaw, Claude Desktop/Cowork, Antigravity, Cursor, Gemini CLI ou des bots externes (réseaux sociaux, favoris, e-mails) via MCP à moindre privilège (`73` outils, `6` profils avec le défaut compact `core` à `20` outils ; `inbox_only` `2` outils avec `cns_intake_add` et `cns_intake_resolve` limité au créateur ; `--profile cos` `71` / `--profile full` `73`) pour superviser l'ingénierie multi-dépôts, les flux communauté/ventes/support et les dépôts personnels de notes ([Manuel MCP Chief of Staff](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Bots externes et flux automatisés](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md) · [Manuel Flotte de Bots Autonome](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)).
- **SRE & Opérations d'incidents :** Lancez des analyses multi-plans strictement en lecture seule, isolez les anomalies en cartes `INC-*`/`BUG-*` et bouclez des post-mortems constructifs ([Manuel SRE & Opérations d'incidents](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md)).
- **Projet Démo, Advanced Test Lab et Laboratoire de collisions :** Explorez la vitrine intégrée à 16 épiques, exécutez l'Advanced Test Lab à 8 suites à `$0` et le benchmark d'échelle chaotique de 20–50 agents, ou mettez à l'épreuve localement en 30 secondes la coordination multi-IDE en direct ([Manuel Projet Démo et Labo de collisions](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md) · [Advanced Test Lab](../../examples/advanced-test-lab/README.md)).

[↑ Haut de page](#table-des-matières)

---

## Nouveautés de la `v2.2.1`

**`v2.2.1` : Auto-entretien `$0` en option (`cns housekeep`), champs de présence supervisée natifs, correctif SPDX `DOC-02`/`DOC-03`, parité du cliquet AST des verrous, pastille de cadence localisée et routage vers Discussion `#8`** *([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13) · [Guide d'installation](../../docs/INSTALLATION.md) · [Vérification](../../docs/VERIFICATION.md))* :

> **Noyau léger par défaut — tous les personas, équipes, workflows composables, panels, portes, auto-entretien et routage de modèles sont 100 % sur option (opt-in).**

- **Auto-entretien `$0` en option (`cns housekeep --dry-run`) :** Lorsqu'il est activé (`housekeeping.enabled: true`), SwarmCNS exécute un passage de nettoyage sans suppression ni emballement aux frontières sûres (`post_checkpoint`, `post_gc`, `post_wave`) ou périodiquement — fermant automatiquement les epics livrés, purgeant les réservations de tableau expirées, réchauffant les index Recall/recherche obsolètes, ouvrant des cartes d'entrée dédupliquées (`Tier 2`) et remontant au propriétaire les écarts de politique/doctor (`Tier 3`) sous une **porte d'action Lean 4 à `576` états** (`HousekeepActionGateMatrix.lean`, portant la vérification formelle à `65` modules Lean 4 / `569` théorèmes publics) et deux outils MCP (`cns_housekeep_plan`, `cns_housekeep_run`, étendant MCP à `35/35/2/20/71/73`) ([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)).

- **Présence supervisée native et cliquets AST d'ordre des verrous :** Ajoute `autopilot` à `VALID_PRESENCE_ROLES` et préserve nativement `supervisor_run_id`, `supervised_by_autopilot`, `wave_card_ids` et `max_workers` dans `cns_board.record_presence()`, simplifiant le pont de vagues Antigravity `/swarm` en une seule écriture atomique tout en enregistrant `autopilot_quarantine_lock` et `autopilot_fuse_lock` dans le cliquet statique ([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)).
- **Correctif SPDX `DOC-02`/`DOC-03`, pastille de cadence localisée et Discussion `#8` :** Empêche les jetons de licence Fair Source et SPDX (`FSL-1.1-Apache-2.0`, `Apache-2.0`, `GPL-2.0`, etc.) de déclencher de faux avertissements de version obsolète dans `cns doctor`, localise la pastille de cadence des rapports dans le tableau de bord sur les 14 langues et pointe les annonces de version vers la Discussion `#8` épinglée ([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)).

### Versions récentes (`v1.9.3`–`v2.2.0`)

- **`v2.2.0` — Fiabilité autonome d'Autopilot v2.2, baux distants multi-utilisateurs, concurrence par épique, pont de vagues Antigravity `/swarm`, `/cns-autopilot` et UI d'orchestration Zero-Tax ([`CHANGELOG.md#220--2026-12-13`](../../CHANGELOG.md#220--2026-12-13)) :** Rapports d'état périodiques à `$0` (`cns autopilot report`, `cns_autopilot_report` MCP `34/34/2/20/69/71`, webhooks `autopilot_status_digest`), matrice d'escalade à 4 niveaux + transfert Stop-and-Ask en 4 parties, chien de garde de blocage en cours de tour, quarantaine de cartes (`cns autopilot unquarantine`) & fusible d'échecs consécutifs, plafonds de session et analyse réelle des coûts, baux Git CAS distants & synchro par vague, multi-Autopilot par épique (`--allow-shared-epic`), `--llm-proxy` optionnel (`127.0.0.1` + `CNS_RUN_TOKEN`), `ControlLoopAuthorityGateMatrix.lean` à **`1,600` états** (`64` modules Lean 4 / `561` théorèmes publics / `725` au total, `0 sorry`) + `CnsSwarmAutopilotBridge.tla` (`11` modèles TLA+ / `22/22` configs), pont `antigravity-swarm`, `/cns-autopilot` (`18e` skill / `17e` commande slash) & Niveaux d'autonomie 0–5, UI en `14` langues et six correctifs de fiabilité.

- **`v2.1.0` :** Routage d'ingestion multi-flux MCP/e-mail (`cns_routing.py`, `IntakeRoutingGateMatrix.lean` `96` états) et générateur Cloudflare Email Worker multi-adresses, GC non destructif des cartes livrées (`DOC-21`, `cns gc --shipped`), profil MCP compact `core` à `20` outils et clôture `cns_intake_resolve` par créateur, SPI d'extension `cns_extensions.py`, portail d'inscription sans télémétrie (`https://updates.swarmcns.ai`), durcissement de `install.py --upgrade` et `cns doctor --fix`, ainsi que le Test Lab 7+1 à `$0` et les bancs de charge chaotique de 20–50 agents ([`CHANGELOG.md#210--2026-12-13`](../../CHANGELOG.md#210--2026-12-13)).

- **`v2.0.1` :** Intégrité stricte unifiée des reçus PR, heuristique d'affaiblissement des tests au niveau du diff, hook local optionnel de portée de réclamation, sortie CLI FinOps honnête pour l'usage non mesuré ou non tarifé, détection des boucles de réessai alternées `A/B/A/B`, ancre monotone `Acked At` dans Owner Inbox, `StaleClaimEpochError` structuré et diagnostics de vivacité à 4 signaux, et rafraîchissement visuel neural splat corail sur bleu marine ([`CHANGELOG.md#201--2026-12-13`](../../CHANGELOG.md#201--2026-12-13)).

- **`v2.0.0` :** Changement de marque d'EOS vers **SwarmCNS™ (`CNS`)** (`swarmcns.ai`, `github.com/swarmcns/swarmcns`, PyPI `swarmcns`, `ai.swarmcns/swarmcns`), licence Fair Source (`FSL-1.1-Apache-2.0`) Core + `Apache-2.0` Edge (`docs/LICENSING.md`), valeurs par défaut canoniques `cns/` + `DOC-20` (`cns doctor --fix-legacy-paths` / `cns migrate`) et compatibilité en double lecture sans rupture pour les dépôts hérités `_eos/` ([`CHANGELOG.md#200--2026-12-12`](../../CHANGELOG.md#200--2026-12-12)).

- **`v1.10.4` :** Plan Design Direction Sprint et workflow `design-to-delivery`, persona `product_designer` en lecture seule et équipe `design_studio`, auto-rafraîchissement du tableau de bord plus discret, finitions FinOps et documentation des mises à niveau sûres plus courte ([`CHANGELOG.md#1104--2026-12-12`](../../CHANGELOG.md#1104--2026-12-12)).

- **`v1.10.3` :** `install.py --upgrade` rapide en une commande (`< 5s`) avec ingestion automatique FinOps limitée au dépôt, journaux de session Claude Code et Codex limités au dépôt, bouton **Importer les coûts IDE** en 1 clic dans les 14 langues de l'interface du tableau de bord, polling `304` conforme à la RFC et QA navigateur en direct obligatoire avant chaque push ([`CHANGELOG.md#1103--2026-12-11`](../../CHANGELOG.md#1103--2026-12-11)).
- **`v1.10.2` :** Ingestion par lots en `O(N)` de l'usage FinOps sous verrou unique, avertissements de parsing bornés, résilience aux répertoires illisibles, alias `--since-hours` et tarifs initiaux `gpt-6` / `codex-auto` ([`CHANGELOG.md#1102--2026-12-11`](../../CHANGELOG.md#1102--2026-12-11)).
- **`v1.10.1` :** `site serve` en moins de 3 s, `check_privacy` et `doctor --ack` rapides, recherche SQLite de cartes `< 100ms`, Fast-File `< 1s` aligné avec `bug`, auto-sentinelles passives, correctif `PreToolUse` Antigravity, ingestion de transcriptions FinOps multi-IDE et ancres de watchdog `Acked At` ([`CHANGELOG.md#1101--2026-12-11`](../../CHANGELOG.md#1101--2026-12-11)).
- **`v1.10.0` :** Équipes d'agents nommées (`4`), `12` personas spécialistes, workflows composables (`/cns-flow`), panels dialectiques hybrides (`/cns-panel`), routage de modèles par tâche (`cns models`), baux Git CAS distants, preuves PR sur base approuvée, mode fork contributeur, portes opt-in Plan/QA et `69` outils MCP adossés à `63` modules Lean 4 et `10` modèles TLA+ ([`CHANGELOG.md#1100--2026-12-11`](../../CHANGELOG.md#1100--2026-12-11)).
- **`v1.9.3` :** Confidentialité défensive consciente de la posture (`public`/`private_may_publish`/`private_team`/`local_only`), `cns audit-public` hors ligne en 5 plans, création rapide de cartes en `< 3s` + `cns_yaml_fallback.py` en pure stdlib, cliquet CI de budget de contexte et interface Paramètres Confidentialité en 14 langues ([`CHANGELOG.md#193--2026-12-10`](../../CHANGELOG.md#193--2026-12-10)).

<details>
<summary><b>Nouveautés de la `v1.10.0`, `v1.9.3`, `v1.9.2`, `v1.9.1`, `v1.9.0` et versions précédentes</b></summary>

- **`v1.10.0` — Équipes d'agents nommées, `12` personas spécialistes, workflows composables (`/cns-flow`), panels dialectiques hybrides (`/cns-panel`), routage des modèles (`cns models`), gouvernance des flux, baux CAS distants et portes opt-in Plan/QA ([`CHANGELOG.md#1100--2026-12-11`](../../CHANGELOG.md#1100--2026-12-11) · [Workflows, équipes, personas et panels](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md) · [Portes de qualité, baux distants et mode fork](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md)) :** `4` équipes d'agents nommées opt-in + `12` personas spécialistes opt-in (`cns personas`/`teams`), `3` workflows de démarrage composables (`cns workflow`/`loop evaluate`, `/cns-flow`), panels dialectiques hybrides avec sièges humains en direct (`cns panel`, `/cns-panel`), `breakthrough-discovery`, routage Autopilot persona/modèle/méthodologie + `--kind consult` + critères Gherkin + `docs_sync`, `$0` `backlog hygiene` et `bulk` en dry-run, garde de cartes `PreToolUse`, `cns models` (`12` préréglages + OpenRouter), `skills.trusted_catalogs` opt-in, Skeptic par flux + `--override-skeptic` à 3 niveaux + Annulation de 10 s dans la corbeille, `$0` `wait-card`, baux Git CAS distants (`cns lease`), preuves PR monotones sur base approuvée + attestations SLSA PyPI, `gh work-issue` + mode fork, `plan-gate`/`qa-gate` opt-in, `cns sandbox reviewer`, `$0` `cns digest`, `cns deps check`, `69` outils MCP (`33/33/1/67/69`, `2025-06-18`), `16` commandes slash / `17` skills, `63` modules Lean 4 (`550` théorèmes publics) et `10` modèles TLA+ (`20` configs).

- **`v1.9.3` — Confidentialité consciente de la posture, audit 5 plans `cns audit-public`, création rapide de cartes en `< 3s` et cliquet CI de budget de contexte ([`CHANGELOG.md#193--2026-12-10`](../../CHANGELOG.md#193--2026-12-10) · [Modèle de sécurité](../../SECURITY.md)) :** Quatre postures de dépôt (`public`, `private_may_publish`, `private_team`, `local_only`), verrous humains hors bande, exceptions TOCTOU strictement humaines (`VisibilityExceptionGateMatrix.lean`), scissions unidirectionnelles `PRIV-06` `Private -> Public`, `cns audit-public` hors ligne en 5 plans, `< 3s` `cns new --private --auto-id` avec repli YAML en pure stdlib, cliquets CI de budget de contexte permanent et `58` modules Lean 4 / `480` théorèmes publics.

- **`v1.9.2` — Refonte éditoriale et de positionnement, architecture standard en 5 parties sur les 41 guides et conseils de routage intelligent des modèles ([`CHANGELOG.md#192--2026-12-10`](../../CHANGELOG.md#192--2026-12-10) · [Guide de style documentaire](../../docs/DOCS_STYLE_GUIDE.md)) :** Positionnement de rupture **système nerveux agentique** & **« Superchargeur, pas redondant »**, Table des matières remontée, 5 *Façons d'utiliser SwarmCNS* en langage clair, preuve en direct à 2 essaims, architecture uniforme en 5 parties sur les `41` manuels, clarification des TTL non destructifs de l'Usine de connaissance, recadrage de `CRM & Business Operations`, conseil de routage intelligent des modèles en 3 niveaux et synchronisation SHA-256 de 14 fichiers `docs/i18n/`.

- **`v1.9.1` — Durcissement sécurité & contrôle de bout en bout, garde-fou destructif (`cns guard`), auto-sentinelles permanentes, services d'arrière-plan multiplateformes et capture Turnstile ([`CHANGELOG.md#191--2026-12-10`](../../CHANGELOG.md#191--2026-12-10) · [Manuel Services d'arrière-plan](../../docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md)) :** Ajout d'`cns guard check-cmd` + `/freeze` en pur Python adossé au module Lean 4 #57 (`DestructiveGuardGateMatrix.lean`), `cns skills context-bill` passif, portes mécaniques `review_contract` et interopérabilité MIT `garrytan/gstack` ; maintenance automatique `.cns-board/sentinels/` par épique ; `cns service` multiplateforme sans droits root (`launchd`, `systemd --user`, Planificateur de tâches Windows) ; formulaire Web Cloudflare Turnstile ; préréglages LLM DeepSeek, xAI/Grok, Groq et Mistral (`local` + `11` préréglages) ; `--client codex` (`16` préréglages MCP) ; `60` outils MCP (`25/25/1/58/60`, MCP `2025-06-18`) ; indexation d'instantané à froid `2×+` plus rapide ; et `24` correctifs transversaux de sécurité/contrôle (`57` modules Lean 4 / `471` théorèmes, `9` modèles TLA+, `41` manuels, `84` FAQ, `2 178` clés UI × 14 langues, Sim-Lab à `12` scénarios).

- **`v1.9.0` — Cycle de vie autonome de projet, Constitution IA par défaut (`Layer 0.5`), Support à deux niveaux (`support@swarmcns.ai`) et Usine de connaissance Git-native ([`CHANGELOG.md#190--2026-12-09`](../../CHANGELOG.md#190--2026-12-09)) :** Défaut Zero-Tax sans Autopilot, Constitution IA SwarmCNS par défaut en 5 articles (`Layer 0.5`), Policy Studio à 3 options (`9` modèles, `8` curseurs, Mode Shadow), Autopilot v2 (`3A–3D`), Causal Decision Rollback, Support à deux niveaux (`support@swarmcns.ai`) + MCP HTTP en loopback (`owner_readonly`), Usine de connaissance Git-native (`KFL`/`DEC`), GraphRAG `O(N)` `cns recall`, Liens inter-dépôts, `wait-human`, Archive/Corbeille réversibles, `DOC-19` et `/cns-govern`.

- **`v1.8.0` — Usine IA Inbox-to-Ship, Passerelle E-mail, `/cns-design` rigoureux et Automatisation des Playbooks de Release ([`CHANGELOG.md#180--2026-12-09`](../../CHANGELOG.md#180--2026-12-09)) :** Flux `#1 Inbox` en quarantaine (`cns intake`) + MCP aveugle `inbox_only` + Double passerelle e-mail, Doctor `DOC-18` (`--fix-stale-locks`), Playbooks de Release personnalisables (`rel init-playbook`/`gate-check`), `/cns-design`, `ready --score`, `Merge Confidence` des paquets de preuve PR, `cns_factory.yaml` et `--client gemini-cli` autonome.

- **`v1.7.0` — Autopilot optionnel et Noyau de sécurité Layer-1 ([`CHANGELOG.md#170--2026-12-09`](../../CHANGELOG.md#170--2026-12-09) · [Manuel Autopilot et ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)) :** Autopilot optionnel `cns dispatch` (`modules/autopilot/`), treillis de capacités immuables `allow:`/`deny:` en Layer-1, cadence budgétaire Green/Amber/Orange/Red, kill-switch global `<= 5s` (`os.killpg` + pause du tableau), arbre réactif `$0.00` `cns reflex`, `cns skills` épinglés par SHA-256, adaptateur natif `cns acp serve` JSON-RPC 2.0 et intégration SuperPlane × `Verified by SwarmCNS`.

- **`v1.6.0` — Plan de contrôle open-source d'Usine logicielle IA ([`CHANGELOG.md#160--2026-12-09`](../../CHANGELOG.md#160--2026-12-09)) :** `cns recall` local hybride (FTS5 double table + décroissance 45 jours + ponts de graphe à 2 sauts), déclencheurs conditionnels lecture seule `wake_on:` (`DOC-16`), `cns bakeoff` à double pile de rôles (cartes de score SVG `1200×630`), Scénarios Holdout (`verify --holdout`), Personas Typés (`can_edit_code: false`), Salles en direct `#epic`, `$0` `cns sim-lab` inclus dans le wheel, `cns top --portfolio`, FinOps OTLP/OpenCode/Devin et préréglages `zed`/`goose`/`amp`.

- **`v1.5.0`–`v1.5.2` — Audit de sécurité, Badges universels `Verified by SwarmCNS` et Pack Power Fleet ([`CHANGELOG.md#152--2026-12-09`](../../CHANGELOG.md#152--2026-12-09)) :** Parité `exclude_private` de bout en bout, badges `Verified by SwarmCNS` pour push direct et release, worktrees Git natifs (`claim --worktree`), mémoire négative `cns rewind`, salle de contrôle terminal `cns top`, classements FinOps empiriques et commandes slash natives `/cns*`.

- **`v1.0.0`–`v1.4.0` — Paquets de preuve PR, `cns init`, `cns replay`, Porte inter-modèles, Trackers et UI RTL 14 langues ([`CHANGELOG.md#140--2026-12-09`](../../CHANGELOG.md#140--2026-12-09)) :** Action de preuve PR `Verified by SwarmCNS` en 5 lignes, `uvx swarmcns init` en 10 secondes, films de build zéro-CDN `cns replay`, `Writer != Auditor` optionnel, paquet PyPI + packs marketplace, synchro Jira/Linear/Trello/Notion/Salesforce/Sentry, sécurité `/fork` (`ForkedSessionError`) et Tableau de bord RTL 14 langues.

Détails techniques complets et historique des versions : **[CHANGELOG.md](../../CHANGELOG.md)** · **[Dernière release](https://github.com/swarmcns/swarmcns/releases/latest)**

</details>

[↑ Haut de page](#table-des-matières)

---

## Configuration complète, Plugins IDE officiels et Mises à niveau sûres

Pour une intégration automatisée en 1 prompt ou une copie d'essai sans risque, utilisez l'**[Option A dans QUICKSTART.fr.md](QUICKSTART.fr.md#1-option-a--configuration-automatisée-avec-votre-agent-de-code-recommandé)** ([GET_STARTED_PROMPT.md](../../instructions/GET_STARTED_PROMPT.md) · [DRY_RUN_PROMPT.md](../../instructions/DRY_RUN_PROMPT.md)). Vous trouverez ci-dessous la configuration manuelle complète, le workflow du Jour 1, l'architecture des plugins et le chemin de mise à niveau.

### Option B : Configuration manuelle (CLI pas à pas)

#### 1. Installer SwarmCNS dans votre projet (`cns init` en 10 secondes ou PyPI / `install.py`)

Initialisez n'importe quel dépôt Git en 10 secondes avec `uvx swarmcns init` (`cns init` — X-Ray sûr en lecture seule du dépôt, balises réversibles `<!-- cns:start -->` sur 13 clients dont `gemini-cli` et `--uninstall`), installez `cns` et `cns-mcp` globalement depuis PyPI (`pip install swarmcns`), ou copiez le **runtime complet et autonome de SwarmCNS** dans un dépôt sans jamais écraser votre `AGENTS.md` :

```sh
# Prise en main en 10 secondes (prévisualisez d'abord l'X-Ray en lecture seule, ou installez la CLI autonome depuis PyPI)
uvx swarmcns init --dry-run
pip install swarmcns
```

```sh
# Installation standard — runtime SwarmCNS complet, sans cartes d'exemple (recommandé pour les dépôts existants)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo

# Installation de démarrage — ajoute un epic d'exemple de prise en main à 4 cartes (specs/EPIC_000_CNS + specs/CNS_HOME.md)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# Modules métier optionnels (répétable : autopilot, experiments, github_bridge, lean, ops, releases, theory, trackers)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-module experiments --with-module releases

# CLI globale de confiance optionnelle (~/.cns/bin/cns) et pack de plugin IDE (antigravity | claude | cursor | codex | opencode | cline | roo)
python3 /path/to/swarmcns/scripts/install_global.py
python3 /path/to/swarmcns/scripts/install_plugin.py --target antigravity
```

Ajoutez les fichiers générés localement par SwarmCNS à votre `.gitignore` (ou exécutez `python3 cns/epic.py doctor --fix-gitignore`) :

```gitignore
.cns-site/
.cns-chat/
.cns-board/
.cns-local/
**/.cns.lock
cns/cns_local_streams.yaml
```

#### 2. Workflow essentiel du jour 1 (une fois installé)

Vous ne pilotez pas SwarmCNS en tapant des commandes de cartes bas niveau à la main — vos agents de code exécutent `claim`, `release`, `comment` et `validate` automatiquement dès que `cns/CNS_AGENT_RULES.md` est relié à votre outil (`AGENTS.md`, `CLAUDE.md` ou `.cursor/rules/cns.mdc`) :

1. **Adoptez un dépôt existant — ou planifiez un nouveau projet avec votre agent :**
   - **Code base existante :** Collez **[instructions/ADOPT_EXISTING_REPO_PROMPT.md](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md)** dans votre agent de code afin qu'il lise vos PRD, votre feuille de route et votre code existants et organise le travail actif en epics SwarmCNS sans renommer vos documents existants ([Manuel d'adoption d'un dépôt existant](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md)).
   - **Nouveau projet :** Décrivez à votre agent ce que vous construisez et faites-lui rédiger votre premier epic, vos specs et vos cartes de travail — en invoquant un **Crucible** (revue parallèle par des spécialistes sécurité/architecture/UX) ou le plan intégré `hardened-epic` de SwarmCNS dès qu'une conception présente des enjeux élevés ([Manuel des bonnes pratiques et Crucibles](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md)).
2. **Ouvrez le tableau de bord en direct :** Lancez le tableau de bord local en écriture (ou le mode Portfolio multi-dépôts via `~/.cns/bin/cns` après avoir exécuté `scripts/install_global.py`) pour inspecter la carte Métro, prioriser votre file Kanban par glisser-déposer et approuver les décisions ouvertes :

```sh
# Tableau de bord pour un seul dépôt (boucle locale 127.0.0.1 uniquement)
python3 cns/epic.py site serve --writable --port 8765

# Tableau de bord Portfolio multi-dépôts (nécessite scripts/install_global.py)
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765
```

3. **Démarrez votre agent de code ou des agents en parallèle :** Demandez à votre agent de code — ou lancez une tâche multi-agents parallèle (comme des sous-agents Claude Code / Codex / Cursor, Antigravity `/swarm` ou un Metaswarm multi-IDE) — de prendre le travail prêt depuis `specs/CNS_HOME.md`. SwarmCNS gère automatiquement en arrière-plan les verrous atomiques de cartes, les périmètres de fichiers déclarés, les décisions en ajout seul, les preuves liées par empreinte et la validation stricte.

> Vous voulez voir les commandes CLI exactes que vos agents exécutent en coulisses — ou lancer vous-même des contrôles avancés, commandes pause/reprise, analyses de sécurité et commandes de modules ? Rendez-vous à l'**[Aide-mémoire CLI](#aide-mémoire-cli)**.

### Essayer SwarmCNS directement dans ce dépôt (Projet de démonstration)

Envie de tester l'outil avant de toucher à votre propre dépôt ? Exécutez la suite de tests et explorez le **Demo Project** synthétique de 16 epics directement depuis votre copie locale de SwarmCNS :

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q

# Inspecter le Demo Project ou lancer son tableau de bord interactif (boucle locale 127.0.0.1 uniquement)
python3 framework/epic.py stale --strict --repo examples/showcase-demo
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

### Mises à niveau sûres

Mettre à niveau un dépôt existant ne prend que quelques secondes : SwarmCNS préserve la configuration de votre dépôt, vos pieds de page personnalisés et votre `AGENTS.md`, bloque les écrasements dangereux en présence de prises en charge actives (ne passez `--force` que si une carte abandonnée est encore `in_progress`), exécute le **Post-Upgrade Doctor** rapide avec `--no-epics` et actualise automatiquement la télémétrie FinOps sur 7 jours limitée au dépôt (`--no-ingest` pour l'ignorer) ([Guide d'installation](../../docs/INSTALLATION.md)) :

```sh
# 1. Récupérez la dernière version de SwarmCNS (ou lancez `pip install -U swarmcns` si installé via PyPI)
git -C /path/to/swarmcns pull

# 2. Mettez à niveau votre dépôt en une seule commande rapide (doctor rapide + actualisation FinOps limitée au dépôt incluses)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade

# 3. Actualisez la CLI globale de confiance (`~/.cns/bin/cns`) et les plugins IDE installés
python3 /path/to/swarmcns/scripts/install_global.py --upgrade --upgrade-plugins

# 4. Redémarrez votre tableau de bord local pour charger l'UI mise à niveau (avec « Importer les coûts IDE » en 1 clic dans FinOps)
cd /path/to/your-repo && python3 cns/epic.py site serve --writable
```

### Plugins officiels d'IDE vs installation par dépôt (zéro conflit)

SwarmCNS repose sur trois couches distinctes et non chevauchantes — installer le plugin IDE et mettre à jour directement depuis le dépôt **n'entre donc jamais en conflit** :

| Couche | Emplacement | Ce qu'elle vous apporte | Comment mettre à jour |
| :--- | :--- | :--- | :--- |
| **1. Runtime par dépôt** | `<repo>/cns/` | CLI locale au dépôt, règles (`cns/CNS_AGENT_RULES.md`), modèles, plans et tableau de bord local | `scripts/install.py --destination <repo> --upgrade` |
| **2. CLI globale de confiance** | `~/.cns/trusted/` & `~/.cns/bin/cns` | Tableau de bord Portfolio multi-dépôts, vérification zéro-confiance des dépôts externes et binaire serveur MCP en direct | `scripts/install_global.py --upgrade` |
| **3. Plugin officiel d'IDE** *(optionnel, recommandé)* | `~/.gemini/config/plugins/cns/` (ou `~/.claude/`, `~/.cursor/`, `~/.codex/`, `~/.config/opencode/`, `~/.cline/`, `~/.roo/`, `~/.config/zed/`, `~/.config/goose/`, `~/.config/amp/`) | Enregistre automatiquement le serveur **Chief of Staff MCP** de `71` outils (`cos`) dans chaque espace de travail, installe les **17 commandes slash natives `/cns*`** (y compris `/cns-autopilot`, `/cns-panel`, `/cns-flow`, `/cns-design` et `/cns-govern`) + **`18` skills** à la demande (zéro surcharge de contexte permanent) et ajoute une règle pointeur de 8 lignes | `scripts/install_plugin.py --target all --upgrade` *(ou ajoutez `--upgrade-plugins` à `install_global.py`)* |

- **Pourquoi installer le plugin si vous installez déjà SwarmCNS par dépôt ?** L'installation par dépôt fournit aux agents les fichiers locaux `cns/` dans ce projet ; le plugin branche automatiquement `~/.cns/bin/cns mcp serve --profile cos` dans **Antigravity, Claude Code, Cursor (Grok Build), Codex, OpenCode, Cline, Roo Code, Zed, Goose, Amp ou Hermes** sur *tous* vos dépôts, pousse automatiquement les directives non lues du tableau Antigravity avant chaque tour et charge les check-lists SwarmCNS détaillées à la demande plutôt que de consommer votre budget global de règles permanentes.
- **Prise en charge des marketplaces et registres sur 6 écosystèmes :** Aux côtés de l'installateur local (`scripts/install_plugin.py`), SwarmCNS fournit des manifestes natifs pour **Antigravity**, **Claude Code** (`/plugin marketplace add swarmcns/swarmcns`), **Cursor / Grok Build** ([.cursor-plugin/plugin.json](../../.cursor-plugin/plugin.json)), **OpenAI Codex / `skills.sh`** (`npx skills add swarmcns/swarmcns`), **Nous Research Hermes** ([plugins/hermes-swarmcns/README.md](../../plugins/hermes-swarmcns/README.md)) et le **Registre Officiel MCP** ([server.json](../../server.json)).
- **Que se passe-t-il si vous mettez à jour la CLI du dépôt ou la CLI globale avant d'actualiser le plugin ?** Rien ne casse — la configuration MCP du plugin exécute `~/.cns/bin/cns` en direct et sa règle pointeur de 8 lignes renvoie directement vers le fichier `cns/CNS_AGENT_RULES.md` propre à chaque dépôt. Seule la copie optionnelle de la skill `cns-workflow` peut prendre du retard, et **`DOC-10`** dans `epic.py doctor` (ainsi que `install_global.py --upgrade`) vous alerte automatiquement sur les IDE installés lorsqu'une actualisation est disponible ([Manuel des plugins IDE et de la passerelle GitHub](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)).

```sh
# 1. Installer la CLI globale de confiance (~/.cns/bin/cns) une seule fois
python3 /path/to/swarmcns/scripts/install_global.py

# 2. Installer le plugin IDE pour votre outil (antigravity | claude | cursor | codex)
python3 /path/to/swarmcns/scripts/install_plugin.py --target antigravity

# 3. Plus tard, actualiser en une commande tous les plugins IDE déjà installés (ne touche jamais aux IDE non utilisés)
python3 /path/to/swarmcns/scripts/install_plugin.py --target all --upgrade
```

### Choisissez votre workflow (8 guides de démarrage rapide)

Les commandes complètes prêtes à copier-coller se trouvent dans **[QUICKSTART.fr.md](QUICKSTART.fr.md)** et dans les **[46 manuels opérationnels](../../docs/handbooks/README.md)** :

1. **Développement solo :** Pilotez un agent de code avec specs persistantes, cartes atomiques, preuves liées par empreinte et tableau de bord local en direct ([Guide utilisateur](../../docs/USER_GUIDE.md)).
2. **Essaim multi-IDE local :** Faites travailler Antigravity `/swarm`, Claude Code, Codex et Cursor ensemble sur le même dépôt sans collision de fichiers ([Manuel Metaswarm local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
3. **Essaim d'équipe communautaire et portail public :** Invitez des coéquipiers ou contributeurs externes avec vérification zéro-confiance, exécution en bac à sable et widgets d'avancement publics intégrables ([Manuel du portail d'essaim communautaire](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)).
4. **Essaim de preuves Lean 4 :** Coordonnez des agents en parallèle prouvant des théorèmes sur des définitions verrouillées et des fichiers feuilles disjoints avec vérification automatique des axiomes ([Manuel des essaims de preuves Lean 4](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)).
5. **AutoResearch / cliquet d'évaluation :** Exécutez des boucles autonomes de benchmark ou d'optimisation avec scripts d'évaluation verrouillés et classement en ajout seul ([Manuel Expériences et AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).
6. **Orchestrateur Maître / Chef de cabinet :** Connectez un assistant exécutif permanent (OpenClaw, Claude Desktop, Antigravity, Cursor, VS Code) via MCP natif pour superviser, trier et piloter plusieurs dépôts ([Manuel Chef de cabinet MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Manuel Orchestrateur Maître](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).
7. **Demo Project et Collision Lab :** Explorez le **Demo Project** de 16 epics fourni ou mettez à l'épreuve la coordination multi-IDE en direct dans un **Collision Lab** jetable en 30 secondes ([Manuel Demo et Collision Lab](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)).
8. **Essai sûr d'Autopilot (`/cns-autopilot` & Test Lab `$0`) :** Prévisualisez avec `/cns-autopilot dry-run <epic>`, consultez les synthèses d'état (`cns autopilot report`) ou exécutez l'Advanced Test Lab à `$0` avant de lancer des vagues Canari bornées ([Manuel Autopilot & ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)).

[↑ Haut de page](#table-des-matières)

---

## Vocabulaire de base et modèle opérationnel

SwarmCNS s'appuie sur un petit vocabulaire partagé entre humains et agents (voir **[docs/VOCABULARY.md](../../docs/VOCABULARY.md)** pour le dictionnaire complet et le guide de formulation de prompts) :

- **Epic :** Une initiative cohérente, vague de fonctionnalités ou piste de recherche dotée de sa propre charte, de son graphe de dépendances et de son journal de décisions en ajout seul.
- **Spec :** La vérité de conception (*quoi* construire ou vérifier). Les specs restent épurées et ne dupliquent jamais de cases à cocher d'état en direct.
- **Carte :** La source unique de vérité pour l'état en direct — statut, dépendances, verrou d'agent actif, périmètre de fichiers déclaré, historique, commentaires et preuves liées par empreinte.
- **Flux (Stream) :** Toute file nommée de cartes affichée dans le tableau de bord — epics d'ingénierie, bugs, idées différées, listes de veille, notes de recherche ou pistes privées CRM/ops ignorées par Git.
- **Swarm (Essaim) :** Un coordinateur et ses sous-agents s'exécutant dans une même session de chat sur une seule machine.
- **Metaswarm :** Un essaim d'essaims couvrant plusieurs chats, outils de code, postes de coéquipiers ou conteneurs workers cloud — tous coordonnés via un seul état SwarmCNS partagé.
- **« Mettre en carte » (« Card it ») :** Transformer toute idée, bug, décision ou suivi en une carte durable afin que rien ne se perde dans l'historique d'un chat.
- **Pratiques de rigueur nommées :** Invoquez des workflows structurés à la demande — **Crucibles** (revues parallèles par spécialistes), audits **Cold-Eye & Align**, **chasses aux bugs inter-coutures (Cross-Seam Bug Hunts)** et **durcissement architectural (Architectural Hardening)** ([Manuel des bonnes pratiques](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md)).

### Ce qui distingue SwarmCNS

| Capacité | Pourquoi c'est important | Pour aller plus loin |
| :--- | :--- | :--- |
| **Zéro base de données, zéro enfermement** | Pur Python 3.10+ stdlib + `PyYAML`. Tout vit dans de simples fichiers Git juste à côté de votre code. | [Architecture](../../docs/ARCHITECTURE.md) |
| **Indépendant des modèles, zéro taxe API** | Le cœur de SwarmCNS n'appelle jamais de LLM et n'exige aucune clé API — vos agents de code existants opèrent directement sur les fichiers SwarmCNS. | [FAQ](../../docs/FAQ.md) |
| **Metaswarms multi-IDE et multi-appareils en direct** | Des chats séparés, différents outils IA et les machines de vos coéquipiers se coordonnent en direct via des verrous atomiques, des périmètres de fichiers et un tableau synchronisé par Git — sans backend cloud. | [Metaswarm local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) |
| **Sécurité zéro-confiance et bac à sable pour les nouveaux arrivants** | Zéro friction sur votre propre dépôt solo ; lorsque vous rejoignez le dépôt d'un tiers, SwarmCNS détecte les pièges cachés, impose l'isolation en conteneur et plafonne votre dépense quotidienne en calcul/tokens. | [Modèle de sécurité](../../SECURITY.md) |
| **Serveur MCP natif et Orchestrateur Maître** | Connectez Claude Desktop, OpenClaw, Antigravity, Cursor, Codex ou VS Code en tant que Chef de cabinet sur un ou plusieurs dépôts — avec des profils d'outils à moindre privilège et des garde-fous réservés à l'humain. | [Chef de cabinet MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) |
| **Immutabilité des cartes prises en charge et résistance aux crashs** | Les cartes activement prises en charge se verrouillent en vol afin que ni les humains ni les agents parallèles ne puissent écraser un travail en cours, avec écritures atomiques et sûreté de verrou unique. | [Guide utilisateur](../../docs/USER_GUIDE.md) |
| **Tableau de bord visuel et carte d'avancement en direct** | Tableau de bord local en fichier unique sans CDN, doté d'un plan Métro interactif, d'une grille de complétion, d'une frise Gantt, d'un tableau Kanban, d'un graphe de connaissances, de la santé des règles et d'un sélecteur Portfolio multi-dépôts. | [Visite du tableau de bord](#visite-du-tableau-de-bord-et-démonstration-interactive-en-direct) |
| **Garde-fous formellement vérifiés** | Les règles critiques de concurrence et de sécurité sont vérifiées mécaniquement par TLA+, Lean 4, cliquets AST rapides et simulations de chaos multi-processus — sans aucune dépendance d'exécution supplémentaire. | [Vérification formelle](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) |

[↑ Haut de page](#table-des-matières)

---

## Metaswarms, multi-IDE et sécurité multi-utilisateurs

Parce qu'SwarmCNS repose sur de simples fichiers Git, vous pouvez exécuter **Antigravity, Claude Code, Codex et Grok Build (anciennement Cursor)** sur le même dépôt en même temps — dans des chats distincts d'une même application, entre différents IDE sur un même portable, ou entre les machines de vos coéquipiers et des nœuds workers cloud.

```sh
# 1. Réserver atomiquement un numéro d'epic ou un chemin de fichier pas encore créé
python cns/epic.py board reserve epic --agent antigravity-1 --role coordinator --note "Next telemetry epic"
python cns/epic.py board reserve path src/telemetry/ring_buffer.py --agent antigravity-1 --note "Ring buffer"

# 2. Prendre en charge des cartes atomiquement avec des périmètres de fichiers déclarés
python cns/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_001_APP --owns-paths src/a.py --branch feat/s1-01
python cns/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP --owns-paths src/b.py --branch feat/s1-02

# 3. Se coordonner entre chats ou IDE avec des messages en fil de discussion
python cns/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-01 --message "Freeze OTLP v2.1 payload?"
python cns/epic.py board post --from claude-code-1 --to @antigravity-1 --kind answer --reply-to MSG-... --message "Yes — frozen on feat/s1-02."
python cns/epic.py board read --for antigravity-1 --unread --kind answer

# 4. Synchroniser présence et messages entre ordinateurs sans toucher à main
python cns/epic.py board sync

# 5. Libérer proprement une fois terminé
python cns/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP
```

### Comment la coordination parallèle reste sûre

- **Mode solo discret, visibilité multi-agents instantanée :** Les exécutions à un seul agent restent totalement silencieuses ; dès qu'au moins deux sessions ou essaims sont actifs, SwarmCNS affiche automatiquement la présence en direct, les réservations et les messages en fil ([Manuel Metaswarm local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
- **Protection stricte des périmètres de fichiers :** Les agents déclarent les fichiers qu'ils possèdent lors de la prise en charge d'une carte, de sorte que les prises en charge concurrentes sur un même fichier sont refusées en amont avant tout conflit de fusion.
- **Discipline de file et cloisonnement des verrous obsolètes :** Les agents ne peuvent pas doubler des travaux plus prioritaires ni des directives approuvées du propriétaire, et les sessions évincées ne peuvent pas écraser accidentellement une prise en charge plus récente.
- **Sécurité du forking de conversation (`ForkedSessionError`) :** Le cloisonnement mécanique des sessions empêche les chats IDE ou CLI forkés d'entrer en collision avec la carte active de la conversation parente ou de la libérer ([Manuel Metaswarm local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md#conversation-forking-safety-fork--forkedsessionerror)).
- **Pause instantanée et reprise après crash :** Cliquez une fois sur **Pause** pour stopper tous les essaims actifs entre chats et portables jusqu'à votre reprise ; si un ordinateur se met en veille, qu'un agent plante en cours de tâche ou qu'une session reste coincée dans une boucle d'échec de réessai d'outils, SwarmCNS inspecte 4 signaux de vivacité et récupère les verrous bloqués sans danger ([Runbook incident et récupération](../../docs/handbooks/INCIDENT_AND_RECOVERY_RUNBOOK.md)).
- **Pilotage direct d'essaim en cours et Program Orchestrator :** Acheminez des directives en plein vol directement vers l'essaim actif d'un epic (`epic.py board post --to-epic`), réveillez les superviseurs à chaque nouveau message avec zéro token LLM (`epic.py board watch --wake-on-message`), et synchronisez les mises à jour entre le chat et le tableau de bord via le Program Orchestrator interactif optionnel ([Manuel Program Orchestrator](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md)).
- **Listes d'autorisation terminal sûres et accès Grok Bot :** Configurez des préréglages éprouvés Allow/Deny pour Antigravity, Claude Code, Codex CLI, Cursor / Grok Build et Windsurf — ou connectez Grok Bot en lecture seule à votre tableau SwarmCNS en direct — dans le [Guide des permissions des agents](../../docs/AGENT_PERMISSIONS.md).
- **Testez-le en 30 secondes :** Générez un dépôt jetable de test de charge multi-IDE dans [examples/collision-lab/README.md](../../examples/collision-lab/README.md).

### Équipes multi-utilisateurs et souveraineté locale

- **Vous gardez toujours le contrôle de votre machine :** Les politiques locales, approbations et limites matérielles résident hors de Git sur votre propre disque — aucun coéquipier distant ni agent pair ne peut contourner vos règles locales de sécurité ([Modèle de sécurité](../../SECURITY.md)).
- **Cloisonnement anti-injection de prompt et consentement explicite par carte :** Les cartes et messages rédigés par des pairs sont nettoyés des séquences cachées de terminal/Unicode, explicitement balisés comme données non fiables, et exigent votre approbation locale avant exécution en mode multi-utilisateurs.
- **Plafonds matériels et budgétaires contrôlés par l'utilisateur :** Chaque contributeur décide de la part de CPU, RAM, disque, GPU ou de budget quotidien en tokens/dollars qu'il souhaite allouer à un Metaswarm partagé — directement depuis le tableau de bord ou la CLI ([Manuel d'administration multi-utilisateurs](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)).
- **Gouvernance d'équipe sans serveur :** Gérez les rôles, les invitations à usage unique de 10 minutes, les références Git par utilisateur signées par SSH, les files de modération et la révocation des membres sans aucun serveur central.

### Chaîne logistique zéro-confiance et bac à sable pour nouveaux arrivants

Les dépôts solo et le Chef d'équipe sur son propre dépôt fonctionnent sans aucune friction supplémentaire. Lorsque vous rejoignez un Metaswarm externe ou partagé, SwarmCNS protège automatiquement votre machine hôte, vos secrets et votre budget de tokens :

```sh
# 1. Installer une fois la CLI globale de confiance hors dépôt depuis l'officiel swarmcns/swarmcns
python3 scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# 2. Vérifier tout dépôt externe AVANT de l'ouvrir dans un IDE IA ou de rejoindre son Metaswarm
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# 3. Rejoindre via l'invitation du Leader (active des plafonds prudents + bac à sable conteneur) et travailler isolé
~/.cns/bin/cns team join "eos-invite://v1/..." --repo /path/to/external-repo
~/.cns/bin/cns sandbox init-devcontainer --repo /path/to/external-repo
~/.cns/bin/cns sandbox shell --repo /path/to/external-repo

# 4. Vérifier la consommation glissante sur 24h et les budgets
~/.cns/bin/cns usage show --repo /path/to/external-repo
```

- **N'exécutez jamais de code issu d'un dépôt non fiable :** Exécutez `~/.cns/bin/cns` depuis votre installation globale en lecture seule afin qu'SwarmCNS vérifie les empreintes du manifeste du dépôt et analyse les hooks Git, tâches IDE, DevContainers, configurations MCP et fichiers de règles à la recherche de pièges cachés avant ouverture ([Modèle de sécurité](../../SECURITY.md)).
- **Isolation en conteneur activée par défaut pour les nouveaux arrivants :** Les tâches des collaborateurs s'exécutent dans des bacs à sable Docker/DevContainer durcis et limités en ressources (avec détection native pour Cognition Devin, OpenHands, Cursor Cloud Agents, Codex Cloud, GitHub Codespaces et pods GPU cloud) sauf dérogation explicite d'un humain ([Manuel Workers cloud et bac à sable](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [Exemples de bac à sable](../../examples/zero-trust-sandbox/README.md)).
- **Protection intégrée contre le parasitisme et budgets par carte :** Appliquez des plafonds glissants sur 24 heures portant sur le nombre d'agents simultanés, de cartes, de tokens et de dépenses en dollars, complétés par des budgets par carte pour qu'un essaim partagé ne puisse jamais épuiser votre compte à votre insu.

[↑ Haut de page](#table-des-matières)

---

## Serveur MCP natif, Orchestrateur Maître et passerelles d'alertes

SwarmCNS embarque un **serveur Model Context Protocol (MCP) sans dépendance** (`cns mcp serve`) couplé à un **Orchestrateur Maître de Metaswarm** optionnel. Connectez n'importe quel assistant de bureau compatible MCP, IDE de programmation ou framework d'agents personnalisé (voir la matrice des clients ci-dessous) comme **Chef de cabinet (CoS)** sur un ou plusieurs dépôts, sans Node ni SDK tiers requis.

- **Alertes temps réel sur bureau, webhook et mobile :** Activez **`🔔 Alerts`** dans l'en-tête du tableau de bord pour recevoir des notifications de bureau dans le navigateur, configurez des webhooks sortants locaux signés (`epic.py notify`) pour Zapier/IFTTT/n8n/Make/Slack/Discord/PagerDuty, ou associez les relais Telegram/WhatsApp/Slack/Discord d'OpenClaw à SwarmCNS MCP pour des approbations mobiles bidirectionnelles ([Manuel des webhooks et passerelles d'automatisation](../../docs/handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md) · [Manuel Chef de cabinet MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)).

### Clients MCP et orchestrateurs pris en charge

| Catégorie | Clients et hubs compatibles | Préréglage / cible de config |
| :--- | :--- | :--- |
| **Hubs Chef de cabinet permanents** | **OpenClaw** *(pilotez SwarmCNS 24/7 via Telegram, WhatsApp, Slack, Discord ou interface web)* | `--client openclaw` → `~/.openclaw/openclaw.json` (`mcp.servers`) |
| **Assistants exécutifs de bureau** | **Claude Desktop / Claude Cowork**, **Antigravity** *(chat ops + `/schedule`)* | `--client claude` ou `--client antigravity` (`mcpServers`) |
| **IDE et CLI de code agentique** | **Claude Code**, **Cognition Devin** *(Cloud/Desktop/CLI/Outposts)*, **Gemini CLI**, **Grok Build (Cursor)**, **OpenCode**, **Cline**, **Roo Code**, **Windsurf**, **Zed**, **Goose**, **Amp**, **VS Code / GitHub Copilot**, **OpenAI Codex** | `--client claude\|devin\|gemini-cli\|codex\|cursor\|opencode\|cline\|roo\|windsurf\|zed\|goose\|amp\|vscode` (`16` préréglages ; `servers` pour VS Code ; `[mcp_servers.cns]` dans `~/.codex/config.toml` pour Codex) |
| **Frameworks d'agents personnalisés** | **LangGraph**, **CrewAI**, **PydanticAI**, **SDK Agents OpenAI / Anthropic**, orchestrateurs internes | `--client generic` (`stdio` JSON-RPC 2.0 local standard) |

> [!TIP]
> **Plan de contrôle Chef de cabinet multi-dépôts :** Enregistrez plusieurs entrées MCP nommées dans le même client (p. ex. `cns-app`, `cns-api`, `cns-research`) pour qu'un seul assistant exécutif suive l'avancement, signale des bugs et coordonne les essaims sur l'ensemble de votre portefeuille depuis une unique conversation.

### Ce que votre Chef de cabinet et l'Orchestrateur Maître peuvent faire

- **Conscience situationnelle instantanée :** Consultez en un appel l'avancement en direct des epics, les blocages, les sessions actives, l'état de confiance et les dépenses sur tous les dépôts.
- **« Mettre en carte » depuis n'importe quel chat :** Déclarez bugs, suivis, idées ou nouvelles cartes de travail sans jamais toucher au YAML brut.
- **Piloter les essaims en toute sécurité :** Déposez des directives dans la boîte du propriétaire (Owner Inbox), écrivez aux coordinateurs actifs ou mettez en pause / reprenez l'ensemble du Metaswarm sans corrompre les verrous.
- **Orchestrateur Maître en boucle externe :** Activez-le en option (`solo`) ou automatiquement (`multi_user`) pour des plafonds hiérarchiques de politique, des arbres d'escalade récursifs aboutissant toujours au propriétaire humain, l'arbitrage automatisé de conflits et des audits Skeptic QA ([Manuel Orchestrateur Maître](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).

### Configuration client en 1 commande

```sh
# JSON mcpServers standard (Claude Desktop, Antigravity, Claude Code, Cursor, Windsurf, generic)
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos

# Cognition Devin, Gemini CLI, Codex, OpenCode, Cline, Roo Code, Zed, Goose ou Amp
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client codex
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client cline
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client roo
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client zed
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client goose
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client amp

# OpenClaw (~/.openclaw/openclaw.json -> mcp.servers avec transport: "stdio")
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client openclaw

# VS Code / GitHub Copilot (mcp.json utilisateur -> servers avec type: "stdio")
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client vscode
```

Collez le bloc généré dans la configuration utilisateur de votre client MCP :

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

### Profils à moindre privilège et frontières de sécurité

Chaque appel d'outil MCP passe par une porte de profil vérifiée sous Lean 4 ([Manuel Chef de cabinet MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)) :

| Profil | Niveaux d'outils autorisés | Rôle prévu |
| :--- | :--- | :--- |
| **`core`** *(défaut `cns-mcp`)* | `read` (`10`) + `inbox_write` (`2`) + `cos_write` (`6`) + `execution_claim` (`2`) | Surface MCP compacte par défaut (`20` outils via `CORE_PROFILE_TOOLS` : statut/ready/lecture/recherche/recall/tableau/validation/preuve/vérification/confiance, `cns_intake_add`/`cns_intake_resolve`, carte/bug/commentaire/inbox/tableau/checkpoint et `cns_claim`/`cns_release` ; passez `--profile cos` pour `71` ou `--profile full` pour `73` outils) |
| **`readonly`** | `read` (`cns_overview`, `cns_ready`, `cns_card_read`, `cns_search`, `cns_recall_related`, `cns_autopilot_status`, `cns_autopilot_report`, `cns_backlog_hygiene`, `cns_bulk_preview`, `cns_housekeep_plan`, `cns_reflex_status`, `cns_models_status`, `cns_personas_catalog`, `cns_teams_list`, `cns_workflows_list`, `cns_workflow_plan`, `cns_skills_status`, `cns_skills_catalog_search`, `cns_cross_repo_status`, `cns_mandate_check_change`, `cns_board_snapshot`, `cns_verify_repo`, `cns_trust_status`, `cns_usage_show`, `cns_validate`, `cns_check_rules`, `cns_sentinel_check`, `cns_orchestrator_tick`, `cns_ops_due`, `cns_notify_status`, `cns_get_card_dirty_diff`, `cns_check_pr_proof`, `cns_list_worktrees`, `cns_worktree_status`, `cns_finops_leaderboard`) plus `8` ressources `cns://` filtrées par confidentialité | Tableaux de bord d'état, mémoire GraphRAG `O(N)` (`cns_recall_related`), hygiène du backlog et aperçus en lot et d'auto-entretien (`cns_backlog_hygiene`, `cns_bulk_preview`, `cns_housekeep_plan`), inspection des personas/équipes/workflows (`cns_personas_catalog`, `cns_teams_list`, `cns_workflows_list`, `cns_workflow_plan`), inspection du routeur de modèles (`cns_models_status`), statut inter-dépôts (`cns_cross_repo_status`), vérification `L0..L4` (`cns_mandate_check_change`), statut pilote automatique/réflexes/skills/catalogue, préparation PR Proof, inspection des worktrees liés, classement FinOps, inspection des diffs de worktrees sales, état des webhooks et audits en lecture seule (`35` outils) |
| **`owner_readonly`** | `read` (les mêmes `35` outils en lecture seule) plus l'accès en lecture aux flux privés autorisé par le propriétaire & `8` ressources `cns://` | Assistants personnels distants via HTTP MCP loopback durci (`cns mcp serve --transport http`) + Cloudflare Tunnel sans port ouvert (`35` outils ; zéro écriture) |
| **`inbox_only`** | `inbox_write` (`cns_intake_add`, `cns_intake_resolve` limité au créateur ; zéro lecture ni accès `cns://`) | Passerelles d'ingestion externe et clôture des propres réponses (Cloudflare Email Worker, back-office privé `support@swarmcns.ai`, bots sociaux/communauté, relais mobiles, webhooks sans accès au dépôt ; `2` outils) |
| **`cos`** *(préréglage plugin)* | `read` + `cos_write` + `inbox_write` (`36` outils d'orchestration et d'écriture d'ingestion) | Orchestration Chef de cabinet — ingestion blind & clôture, propositions de skills externes en quarantaine, création de cartes, promotion atomique, auto-entretien `$0` en option (`cns_housekeep_run`), GC de worktrees, archive/retour arrière/corbeille, directives en boîte de réception, messages sur le tableau, pause/reprise, coupe-circuit `<= 5s`, propositions de politique, résolution `DEC-*`, `wait-human`, brouillons `$0`, Owner Email-to-CoS, sentinelles, arbitrage de conflits et Skeptic QA (`71` outils) |
| **`full`** | `read` + `cos_write` + `inbox_write` + `execution_claim` (`cns_claim`, `cns_release`) | Agents d'exécution au sein d'un espace de travail autorisé (`73` outils ; `ToolAnnotations` MCP `2025-06-18` avec `openWorldHint` + `structuredContent`, métadonnées typées `effect_class` + `outcome_state` et tous les garde-fous de sécurité, constitutionnels et de quota appliqués) |

- **Enregistrement utilisateur & HTTP loopback durci :** Enregistrez toujours SwarmCNS MCP dans votre configuration client personnelle pointant vers `~/.cns/bin/cns` — n'exécutez jamais automatiquement un `.mcp.json` provenant d'un dépôt non fiable (`cns doctor` / `cns guard` avertissent lorsqu'un `.mcp.json` voisin monte conjointement des serveurs `filesystem`/`git` en écriture racine avec `/freeze` ou des personas en lecture seule). Pour les assistants distants, utilisez `cns mcp serve --transport http` (liaison stricte à la boucle locale + jetons Bearer SHA-256 `0o600` + limitation `60 req/min`).
- **Les contournements constitutionnels et de sécurité réservés à l'humain restent interdits :** Les purges destructives de corbeille, activations de politiques, orientations de mandats, résolutions et rollbacks de décisions humaines, contournements de Skeptic, admissions de skills externes, envois sortants réels par e-mail/GitHub, sorties de bac à sable, dérogations de quota, approbations de cartes dangereuses et exclusions d'équipe sont omis de `tools/list` et refusés sans condition dans les `6` profils (voir le [Manuel Chef de cabinet MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)).

[↑ Haut de page](#table-des-matières)

---

## Visite du tableau de bord et démonstration interactive en direct

*Toutes les captures d'écran ci-dessous proviennent du **Demo Project** synthétique fourni (`examples/showcase-demo/` — 16 epics, 152 cartes, 38 décisions et 353 nœuds du graphe de connaissances reliés par 947 arêtes). Rien dans `examples/` n'est jamais copié dans votre dépôt.*

- **Localisation en 14 langues et RTL complet :** Basculez le tableau de bord entre anglais, espagnol, français, allemand, portugais, japonais, chinois simplifié et traditionnel, arabe (RTL), coréen, hindi, italien, néerlandais et hébreu (RTL) depuis **Paramètres (Settings)** sur les builds en écriture, en lecture seule et statiques hors ligne — y compris pour les widgets publics `<cns-progress-map>` localisés.
- **Onglets détachables multi-écrans et réancrage :** Cliquez sur **`↗ Pop Out`** à côté de **Tout replier (Collapse All)** pour détacher n'importe quel onglet actif (y compris **Modules**) dans sa propre fenêtre compacte avec **`↙ Dock Back`** et synchronisation en direct entre fenêtres pour les thèmes, langues et mises à jour de cartes ou du tableau.

Lancez la démonstration interactive complète en local avec une seule commande (voir **[Manuel Demo Project et Collision Lab](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)**) :

```sh
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

*(Ajoutez `--writable` pour essayer le plan de contrôle humain, le réordonnancement Kanban par glisser-déposer et les actions en direct sur les cartes.)*

### Vue d'ensemble et carte d'avancement en direct à 3 modes
![SwarmCNS Dashboard Overview — Dark Mode](../../docs/images/dashboard-overview.png)

<details>
<summary>Aperçu de la Vue d'ensemble en mode clair, Grille de complétion, Frise Gantt, fenêtre d'intégration en 1 clic et Widget autonome</summary>

![SwarmCNS Dashboard Overview — Light Mode](../../docs/images/dashboard-overview-light.png)
![SwarmCNS Dashboard Progress Map — Completion Grid](../../docs/images/dashboard-progress-grid.png)
![SwarmCNS Dashboard Progress Map — Gantt Timeline](../../docs/images/dashboard-progress-gantt.png)
![SwarmCNS Dashboard 1-Click Embed Dialog](../../docs/images/dashboard-embed-dialog.png)
![SwarmCNS Standalone Embed Widget](../../docs/images/dashboard-embed-standalone.png)

</details>

### Sélecteur Portfolio multi-dépôts et menu dynamique `Modules ▾`
<details>
<summary>Aperçu du tiroir Portfolio multi-dépôts et du menu déroulant Modules</summary>

![SwarmCNS Dashboard Multi-Repo Portfolio](../../docs/images/dashboard-portfolio.png)
![SwarmCNS Dashboard Modules Dropdown](../../docs/images/dashboard-modules-dropdown.png)

</details>

### Tableau Kanban et actions universelles sur les cartes
![SwarmCNS Dashboard Kanban](../../docs/images/dashboard-kanban.png)

<details>
<summary>Aperçu du tiroir de détail universel d'une carte (Message @agent, Discuter sur le tableau, Commentaires et Libération forcée)</summary>

![SwarmCNS Dashboard Card Detail Drawer](../../docs/images/dashboard-card-actions.png)

</details>

### Lecteur d'Epics et de Specs
![SwarmCNS Dashboard Epics and Specs](../../docs/images/dashboard-epics.png)

### Graphes — DAG des dépendances
![SwarmCNS Dashboard Dependency Graph — Latest Epic](../../docs/images/dashboard-dag-latest.png)

![SwarmCNS Dashboard Dependency Graph — All Epics Cluster Atlas](../../docs/images/dashboard-dag.png)

### Graphes — Graphe de connaissances et recherche universelle (353 nœuds · 947 arêtes)
![SwarmCNS Dashboard Knowledge Graph](../../docs/images/dashboard-knowledge.png)

### Audit et règles — Décisions, audit des preuves et santé des règles à 4 couches
![SwarmCNS Dashboard Decisions and Audit — Dark Mode](../../docs/images/dashboard-audit.png)

<details>
<summary>Aperçu de Décisions et Audit en mode clair</summary>

![SwarmCNS Dashboard Decisions and Audit — Light Mode](../../docs/images/dashboard-audit-light.png)

</details>

### Frise chronologique
![SwarmCNS Dashboard Chronology Timeline](../../docs/images/dashboard-chronology.png)

### Tableau et essaims — Présence en direct, sentinelles, Orchestrateur Maître et boîte de réception
![SwarmCNS Dashboard Board and Swarms](../../docs/images/dashboard-board.png)

### Boîte de réception humaine et plateau de lecture des messages
![SwarmCNS Dashboard Human Inbox Reader Tray](../../docs/images/dashboard-inbox-tray.png)

### Gouvernance d'équipe, confiance de la chaîne logistique et plafonds matériel/budget
Depuis **Identité et gouvernance d'équipe**, le Chef d'équipe peut émettre des liens d'invitation à usage unique valables 10 minutes, approuver les nouveaux arrivants, gérer les politiques de messagerie et de récupération des blocages, et inspecter en direct l'état de confiance de la chaîne logistique. Chaque collaborateur peut également plafonner en un clic ses propres limites locales de CPU, RAM, GPU ainsi que ses budgets quotidiens et par carte en tokens et en dollars ([Manuel d'administration multi-utilisateurs](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)).

![SwarmCNS Dashboard Identity and Team Governance](../../docs/images/dashboard-governance.png)

<details>
<summary>Aperçu des limites de capacité locale de l'appareil et des quotas de contribution</summary>

![SwarmCNS Dashboard Local Device Capacity](../../docs/images/dashboard-device-capacity.png)

</details>

### Paramètres, gouvernance des flux et routage optionnel des modèles (`cns models`)
Utilisez le mode local hors ligne intégré à `$0` de SwarmCNS, ou configurez le routage optionnel par tâche entre Ollama, LM Studio (avec détection de modèles en 1 clic), OpenRouter, OpenAI, Anthropic, Gemini, DeepSeek, xAI / Grok, Groq, Mistral ou un point d'accès Custom OpenAI-Compatible (`12` préréglages) via des noms de variables d'environnement uniquement — jamais avec des clés API en clair ([Manuel Routage des modèles et clés API](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md) · [Guide utilisateur](../../docs/USER_GUIDE.md)). Gérez les préfixes par flux (`card_id_prefix`) et les contrôles qualité (`skeptic_policy`) dans **Paramètres → Flux**.

![SwarmCNS Dashboard Settings and Model Configuration](../../docs/images/dashboard-settings.png)

<details>
<summary>Aperçu du menu d'export zéro-CDN (capture PNG, JSON, Markdown et PDF)</summary>

![SwarmCNS Dashboard Export Menu](../../docs/images/dashboard-export-menu.png)

</details>

### Palette de commandes instantanée `⌘K` / `Ctrl+K`
![SwarmCNS Dashboard Command Palette](../../docs/images/dashboard-cmd-palette.png)

[↑ Haut de page](#table-des-matières)

---

## Vérification formelle et garde-fous d'ingénierie

**Les copies `cns/` installées dans les projets consommateurs restent strictement sans dépendance (Python 3.10+ stdlib + `PyYAML` uniquement).** Au sein du dépôt source de SwarmCNS, verrous critiques, protocoles de concurrence et frontières de sécurité sont vérifiés mécaniquement sur quatre couches en CI ([Workflow CI formelle](../../.github/workflows/formal.yml) · [Manuel de vérification formelle](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) · [Journal de vérification](../../docs/VERIFICATION.md#formal-proof--benchmark-inventory)) :

- **Modèles de concurrence TLA+ :** Onze modèles TLC exhaustifs (`2,992,474` états validés sur `22/22` configs Fixed+Buggy) démontrent le verrouillage sans interblocage, la prise en charge atomique des cartes, la dominance causale pause/reprise, la révocation d'invitations, l'isolation CSRF inter-dépôts, les époques de rewind en worktree, les boucles de kill-switch et d'auto-réparation, la récupération des verrous obsolètes, le blocage par époque de politique, les baux CAS distants et la propriété de supervision Autopilot `/swarm`. Chaque spécification validée s'accompagne d'un contre-exemple volontairement défaillant confirmant que les invariants détectent de véritables courses de concurrence.
- **Preuves de matrices de décision Lean 4 :** Les tables Python actives de sécurité, de gouvernanza et d'autorisation s'exportent automatiquement vers **65 modules Lean 4 comptant `569` théorèmes publics** (`480` `decide`, `165` privés, `734` au total, `0 sorry`, `0 axiom`, zéro Mathlib) et sont vérifiées contre toute dérive à chaque PR.
- **Cliquets statiques AST et de sécurité :** Des vérifications en stdlib de moins d'une seconde imposent la pureté zéro dépendance, l'isolation entre modules, la sérialisation sûre, les garde-fous HTTP Host/CSRF/SSRF, la protection de confidentialité et contre les fuites de secrets, l'immutabilité constitutionnelle, l'épinglage de la chaîne logistique CI ainsi que la synchronisation de l'interface en 14 langues (`2 461` clés × `14` langues) et des modèles formels.
- **Fuzzing de chaos avec graine, portes Eval et E2E de course en direct :** Des fuzzers déterministes de traces et de réducteurs UI, des portes quantitatives de régression d'évaluation, un simulateur temps réel de collisions OS à 6 processus (`623` opérations concurrentes avec zéro violation), un laboratoire de stress en worktrees à 12 agents, un Advanced Test Lab à 8 suites à `$0` et des benchmarks d'échelle de 20–50 agents sous `flock` POSIX + `--chaos` vérifient de bout en bout le comportement réel sur disque et navigateur.

### Test Lab et benchmarks d'échelle de l'essaim

Benchmarks hors ligne reproductibles dans [examples/advanced-test-lab/README.md](../../examples/advanced-test-lab/README.md) (télémétrie complète dans [docs/VERIFICATION.md](../../docs/VERIFICATION.md)) :

| Benchmark | Échelle et coût | Résultat clé vérifié |
| :--- | :--- | :--- |
| **Advanced Test Lab (`--bench all`)** | `8/8` suites (`36/36` vérifications), `$0.00`, `~47–51s` | Auto-réparation Autopilot `3A`, dérivation théorique, curseurs d'autonomie, 6 disjoncteurs (kill-switch `<= 5s`), courses multi-utilisateurs, Panels Dialectiques Hybrides, 13 Personas, 5 Équipes et 4 Workflows Composables |
| **Simulation d'échelle et de chaos (20 agents)** | `20` processus OS concurrents (`~17–24s`, `24–26 claim ops/s`) | `0` double prise en charge, `0` carte corrompue, `0` message `.cns-board/` perdu |
| **Simulation d'échelle et de chaos (50 agents)** | `50` processus OS concurrents (`~25–34s`, `27–34 claim ops/s`) | `720` messages sur le tableau, `138` rejets pour époque obsolète/chevauchement, `0` double prise en charge, `0` carte corrompue, `0` message perdu, reprise complète après chaos (`validate --strict` PASS) |

```sh
# Reproduire l'Advanced Test Lab à 8 suites à 0 $ et le benchmark d'échelle chaotique à 50 agents
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
python3 examples/advanced-test-lab/scale_sim.py --agents 50 --chaos --json
```

<details>
<summary><b>Voir l'inventaire détaillé des preuves formelles et benchmarks (états TLA+, 65 modules Lean 4 et suites de chaos)</b></summary>

Tous les détails figurent dans [docs/VERIFICATION.md](../../docs/VERIFICATION.md#formal-proof--benchmark-inventory) et le [Manuel de vérification formelle](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md).

#### Modèles de concurrence TLA+ / TLC ([`formal/tla/`](../../formal/tla/) · [`scripts/run_tlc.py`](../../scripts/run_tlc.py))

| Modèle | Résultat vérifié (`11` modèles / `22` configs, `2,992,474` états Fixed) |
| :--- | :--- |
| `CnsClaimReorder.tla` | `11,448` états **PASS** (`NoDoubleClaim`, `NoOverlappingActivePaths`, `ClaimedCardImmutable`, `PrecedenceRespected`, `NoNestedLockDeadlock`, `ClaimEpochFencing`) ; `_Buggy` détecte `NoNestedLockDeadlock` en `22` états |
| `CnsControlSync.tla` | `2,922,408` états **PASS** (`PauseBeatsConcurrentResume`, `PausedBlocksNewClaims`, `SingleWinnerReservation`, `NoCrossUserMessageTamper`) ; `_Buggy` détecte `PauseBeatsConcurrentResume` en `1,824` états |
| `CnsCommunityApplicationFlow.tla` | `401` états **PASS** ; `_Buggy` détecte `RevokedNeverReplaysInvite` en `192` états |
| `CnsPortfolioCsrfIsolation.tla` | `270` états **PASS** ; `_Buggy` détecte `NoCrossRepoCsrfMutation` en `39` états |
| `CnsRemoteCasLease.tla` | `4,568` états **PASS** ; `_Buggy` viole `InvSingleActiveFencedWriter` en `24` états |
| `CnsSwarmAutopilotBridge.tla` | `136` états **PASS** ; `_Buggy` détecte `InvSingleActiveOwnerPerEpic` sur collision 1-essaim |
| `CnsWorktreeRewind.tla`, `CnsAutopilotKillSwitch.tla`, `CnsStaleLockRace.tla`, `CnsAutopilotSelfHealLoop.tla`, `CnsPolicyEpochDecisionBlock.tla` | Les `5` configurations Fixed **PASS** avec des contre-exemples `_Buggy` en échec attendu |

#### Matrices de décision finies Lean 4 ([`formal/lean/`](../../formal/lean/) · [`scripts/export_cns_tables_to_lean.py`](../../scripts/export_cns_tables_to_lean.py))

Auto-exporté depuis les tables Python en direct (`0` dérive) avec `569` théorèmes publics (`480` `decide`, `165` privés, `734` au total, `0 sorry`, `0 axiom`, zéro Mathlib) :

- **Gouvernance, autorité et confiance (`13`) :** `GovernanceMatrix.lean`, `ControlLattice.lean`, `ZeroTrustClaimMatrix.lean`, `McpProfileMatrix.lean` (`30` états incl. `core` & `owner_readonly`), `McpHttpAuthGateMatrix.lean`, `McpResourcePrivacyMatrix.lean`, `CommunityMembershipMatrix.lean`, `OrchestratorAuthorityMatrix.lean`, `ControlLoopAuthorityGateMatrix.lean` (`1,600` états), `MandateEnforcementGateMatrix.lean`, `PolicyAmendmentGateMatrix.lean`, `DecisionBlockGateMatrix.lean`, `OwnerEmailCosGateMatrix.lean`
- **Confidentialité, export et garde-fous (`12`) :** `PublicExportFilterMatrix.lean`, `PortfolioHttpGateMatrix.lean`, `CardPrivacyGateMatrix.lean`, `VisibilityExceptionGateMatrix.lean`, `ReplayExportFilterMatrix.lean`, `RecallPrivacyBridgeMatrix.lean`, `RecallEmbeddingSsrfMatrix.lean`, `WebhookSsrfMatrix.lean`, `DestructiveGuardGateMatrix.lean`, `DirtyDiffGateMatrix.lean`, `InitSafetyGateMatrix.lean`, `LeanProofAuditMatrix.lean`
- **Cycle de vie des cartes, baux et portes Git/CI (`18`) :** `SkepticDoneGateMatrix.lean`, `ForkedSessionGateMatrix.lean`, `RetryLoopStallGateMatrix.lean`, `BacklogPromotionGateMatrix.lean`, `CrossModelAuditGateMatrix.lean`, `PrProofGateMatrix.lean`, `WorktreeReleaseGateMatrix.lean`, `RewindGateMatrix.lean`, `StaleLockRemediationGateMatrix.lean`, `ReleaseGateDriftMatrix.lean`, `CardArchiveTrashGateMatrix.lean`, `HumanWaitGateMatrix.lean`, `CrossRepoLinkGateMatrix.lean`, `KnowledgeCurationGateMatrix.lean`, `RemoteCasLeaseGateMatrix.lean`, `ForkContributorClaimGateMatrix.lean`, `PlanAndQaGateMatrix.lean`, `AutoPrGateMatrix.lean`
- **Autopilot, réflexes, ingestion, routage, auto-entretien et skills (`22`) :** `AutopilotCapabilityGateMatrix.lean`, `BudgetPacingBandGateMatrix.lean`, `ReflexDispatchGateMatrix.lean`, `AutopilotDispatchGateMatrix.lean`, `SelfHealRetryGateMatrix.lean`, `AdmittedSkillPromotionGateMatrix.lean`, `SkillPolicySandboxGateMatrix.lean`, `ExternalSkillAdmissionGateMatrix.lean`, `ModelRoutingBudgetGateMatrix.lean`, `CapabilityPreflightGateMatrix.lean`, `BakeoffDispatchGateMatrix.lean`, `WakeOnTriggerGateMatrix.lean`, `InboxQuarantineGateMatrix.lean`, `EmailIntakeGateMatrix.lean`, `IntakeRoutingGateMatrix.lean` (`96` états), `HousekeepActionGateMatrix.lean` (`576` états), `OutboundReplyGateMatrix.lean`, `FactoryApplyPolicyMatrix.lean`, `TrackerImportGateMatrix.lean`, `TopControlGateMatrix.lean`, `FinopsAttributionGateMatrix.lean`, `OtlpReceiverGateMatrix.lean`

#### Cliquets statiques AST et suites de chaos / stress avec graine

- **Cliquets statiques AST et d'hygiène ([`scripts/check_cns_invariants.py`](../../scripts/check_cns_invariants.py)) :** Vérifications `<1s` imposant la pureté stdlib+PyYAML, l'isolation des modules, les listes blanches `importlib`, l'interdiction des API dangereuses et SDK LLM, l'ordre sûr des verrous, les gardes Host/CSRF/écriture sur HTTP `POST`, le transport SSRF-safe et les portes strictement loopback pour OTLP/embedding/HTTP-MCP, les murailles constitutionnelles `Layer 0.5` & `HUMAN_ONLY_ESCAPE_TOOLS`, les contrôles PII `PRIV-05`/`PRIV-06` & `ops`, l'épinglage CI SHA-40, les budgets de contexte permanent, la parité de localisation UI en 14 langues, l'hygiène zéro CDN/XSS et la synchronisation TLA+/Lean.
- **Fuzzers de chaos, portes Eval et simulateurs :** [`tests/test_chaos_and_sim.py`](../../tests/test_chaos_and_sim.py), [`tests/test_v191_eval_regression_gate.py`](../../tests/test_v191_eval_regression_gate.py), [`tests/test_v191_hardening_chaos.py`](../../tests/test_v191_hardening_chaos.py), [`tests/test_v191_stress_sim_and_wheel_e2e.py`](../../tests/test_v191_stress_sim_and_wheel_e2e.py), [`tests/test_v120_formal_and_fuzz.py`](../../tests/test_v120_formal_and_fuzz.py), [`tests/test_v130_formal_and_chaos.py`](../../tests/test_v130_formal_and_chaos.py), [`tests/test_v140_chaos_fuzz.py`](../../tests/test_v140_chaos_fuzz.py), [`tests/test_worktree_rewind_chaos.py`](../../tests/test_worktree_rewind_chaos.py), [`tests/test_top_finops_chaos.py`](../../tests/test_top_finops_chaos.py), [`tests/test_v160_formal_and_chaos.py`](../../tests/test_v160_formal_and_chaos.py), [`tests/test_v170_formal_and_chaos.py`](../../tests/test_v170_formal_and_chaos.py), [`tests/test_v18_chaos_fuzz.py`](../../tests/test_v18_chaos_fuzz.py) et [`examples/collision-lab/metaswarm_sim.py`](../../examples/collision-lab/metaswarm_sim.py) (`623` ops concurrentes multi-processus avec `0` violation, labo de stress en worktrees à 12 agents, Sim-Lab `$0` à `12` scénarios, E2E en venv isolé depuis le wheel pour un nouvel utilisateur et `--scale-bench` 50 épiques / 1 500 cartes).

</details>

Exécutez la suite de vérification localement (voir [docs/VERIFICATION.md](../../docs/VERIFICATION.md)) :

```sh
python3 scripts/check_cns_invariants.py
python3 scripts/export_cns_tables_to_lean.py --check
python3 scripts/run_tlc.py --jar /path/to/tla2tools.jar --workers auto
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json
python3 examples/collision-lab/metaswarm_sim.py --scale-bench --json
python3 -m pytest -q tests/test_formal_tla.py tests/test_formal_lean.py tests/test_chaos_and_sim.py
```

[↑ Haut de page](#table-des-matières)

---

## Instructions pour les agents, règles de fonctionnement et chat du tableau de bord

Installer la CLI Python seule ne suffit pas — SwarmCNS est un **contrat partagé entre humains et agents de code**. Sans règles claires chargées dans les instructions de votre agent, les agents retombent sur la mémoire du chat, sautent les points de contrôle ou entrent en collision lors des modifications.

SwarmCNS fournit quatre fichiers d'instructions propres et indépendants du dépôt sous [`instructions/`](../../instructions/) :

| Fichier | Rôle | Comment l'utiliser |
| :--- | :--- | :--- |
| **[`instructions/CNS_AGENT_RULES.md`](../../instructions/CNS_AGENT_RULES.md)** | Contrat SwarmCNS central **obligatoire** | À câbler dans chaque dépôt SwarmCNS ; définit la réhydratation, les cartes, les points de contrôle, les verrous atomiques et la discipline de l'Owner Inbox. |
| **[`instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`](../../instructions/EPIC_DEVELOPMENT_DISCIPLINE.md)** | Playbook d'ingénierie **optionnel** | Installé passivement sans coût de contexte ; couvre la conception orientée spec, les Crucibles, la vérification formelle et la stratification allégée des règles. |
| **[`instructions/AGENTS.example.md`](../../instructions/AGENTS.example.md)** | Modèle de règles de démarrage du dépôt | À fusionner dans votre `AGENTS.md`, `CLAUDE.md` ou `.cursor/rules/cns.mdc`. |
| **[`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md)** | Prompt d'intégration d'un dépôt existant | À coller dans votre agent de code pour adopter SwarmCNS proprement sans déplacer vos documents existants. |

### Préséance des règles et linter de conflits (`epic.py check-rules`)

SwarmCNS n'écrase jamais votre `AGENTS.md`, votre `CLAUDE.md` ni vos règles d'IDE personnelles. Il applique une **pile de préséance claire à 4 couches** (`Sécurité hôte locale` → `Invariants mécaniques SwarmCNS` → `Contrat partagé du dépôt` → `Règles utilisateur personnelles`) et intègre un linter en lecture seule pour détecter les règles conflictuelles, les fichiers permanents trop volumineux ou les noms de specs en double avant qu'ils ne provoquent une dérive ([Manuel des règles et du linter de conflits](../../docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md)) :

```sh
# Auditer les règles du dépôt et le nommage des epics/specs (ajoutez --strict pour la CI, --include-global pour les règles d'IDE personnelles)
python3 cns/epic.py check-rules
~/.cns/bin/cns check-rules --repo /path/to/repo --include-global --strict
```

### Chat du tableau de bord et mémoire glissante

- **Fonctionne hors ligne pour `0 $` dès le départ :** Le mode local répond aux questions et prépare des propositions `[Approve & Apply]` directement à partir de l'état SwarmCNS en direct, sans aucune clé API.
- **Apportez votre propre modèle (`cns models`) :** Conservez le mode local à `$0` ou configurez des profils nommés sur Ollama, LM Studio, OpenRouter, OpenAI, Anthropic, Gemini, DeepSeek, xAI / Grok, Groq, Mistral ou Custom OpenAI-Compatible (`12` préréglages) dans `0o600` `.cns-local/models.json` en utilisant uniquement des noms de variables d'environnement, avec chaînes de repli et plafonds quotidiens en USD ([Manuel Routage des modèles](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md)).
- **Historique glissant par phases :** Les longues conversations restent rapides et consultables en scellant les phases terminées dans des résumés locaux de passation compacts ([Guide utilisateur](../../docs/USER_GUIDE.md)).

[↑ Haut de page](#table-des-matières)

---

## Modules optionnels composables et plans YAML purs

SwarmCNS fonctionne immédiatement pour les projets logiciels classiques sans aucun module optionnel activé. Lorsque vous avez besoin de workflows spécialisés, enfichez l'un des huit modules optionnels sans dépendance (tous **désactivés par défaut** et vérifiés par SHA-256) :

- **`autopilot`** — Activez des cadences déclaratives de dispatch en pilote automatique ainsi que des plafonds stricts de budget API et des coupe-circuits d'échecs ([Manuel Pilote automatique, Réflexes et ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)).

- **`theory`** — Suivez hypothèses, preuves, réfutations et prémisses obsolètes dans les dépôts de recherche théorique ([Manuel Recherche et théorie](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md)).
- **`lean`** — Coordonnez 5 à 100+ agents prouvant des théorèmes Lean 4 avec définitions verrouillées, fichiers feuilles disjoints et audit automatisé des axiomes ([Manuel des essaims de preuves Lean 4](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)).
- **`experiments`** — Exécutez des boucles d'optimisation AutoResearch à la Karpathy avec scripts d'évaluation verrouillés, stratégies greedy/beam et classement en ajout seul ([Manuel Expériences et AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).
- **`releases`** — Gérez trains de livraison, journaux des changements automatisés, jalons de sévérité et post-mortems constructifs ([Manuel Releases et post-mortems](../../docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md)).
- **`ops`** — Pilotez des pipelines CRM, de la prospection partenaires/investisseurs et des opérations commerciales hors ingénierie dans des flux privés ignorés par Git dotés de garde-fous stricts contre les commits PII ([Manuel CRM et opérations commerciales](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md)).
- **`github_bridge`** — Synchronisez de façon idempotente les GitHub Issues étiquetées vers des cartes SwarmCNS et publiez des commentaires de synthèse de vérification sur les PR appuyés par des empreintes de preuve SHA-256 et des reçus `epic.py verify` ([Manuel des plugins IDE et de la passerelle GitHub](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)).
- **`trackers`** — Synchronisez des lots actifs filtrés depuis Jira (y compris ADF), Linear, Trello, Notion, CRM Salesforce/HubSpot et JSON générique vers des cartes SwarmCNS légères, cloisonnées et protégées contre les PII, et exportez des reçus de vérification compacts ([Manuel passerelle trackers et CRM](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md)).

SwarmCNS propose également un catalogue optionnel de modèles, workflows, équipes, personas et outils de vitrine visuelle — accessibles depuis la CLI et le menu **`+ Quick Add`** du tableau de bord ([Manuel des modèles, plans et decks](../../docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) · [modules/README.md](../../modules/README.md)) :

| Catalogue | Briques optionnelles incluses |
| :--- | :--- |
| **Modèles et plans** | `28` modèles de cartes réutilisables, `9` modèles de mandat de gouvernance et `19` plans de boucle multi-cartes |
| **Workflows composables (`4`)** | `research-to-spec`, `full-sdlc-delivery`, `iterative-refinement-loop` et `design-to-delivery` |
| **Équipes nommées (`5`) et Personas (`13`)** | `core_delivery`, `product_discovery`, `program_governance`, `research_lab` et `design_studio` associés à `13` personas spécialistes |
| **Vitrine visuelle** | Générateur optionnel de **UI Highlight Deck** sans CDN (`cns showcase build`) |

```sh
# Installer ou mettre à niveau avec des modules optionnels
python /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-module theory --with-module lean
python /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade --with-module experiments

# Appliquer un plan de boucle multi-cartes ou interroger les relations de théorie
python cns/epic.py blueprint apply autoresearch --epic specs/EPIC_001_EXP --var metric_name=val_loss
REL="python cns/modules/theory/relations.py"
$REL relate S2-L2 derives_from S2-L1 --epic specs/EPIC_001_THY --note "uses Lemma 1"
$REL contested
```

[↑ Haut de page](#table-des-matières)

---

## Aide-mémoire CLI

Vos agents de code exécutent automatiquement la plupart des commandes du cycle de vie des cartes ci-dessous une fois reliés à `cns/CNS_AGENT_RULES.md`. Gardez cette référence sous la main lorsque vous souhaitez lancer des tableaux de bord, inspecter ou orienter le travail directement, effectuer des contrôles de santé/sécurité, piloter des Metaswarms ou scripter des automatisations.

### Tableau de bord, Portfolio multi-dépôts et export public

```sh
# Lancer le tableau de bord local en lecture seule ou en écriture (strictement boucle locale 127.0.0.1)
python3 cns/epic.py site serve --port 8765
python3 cns/epic.py site serve --writable --port 8765

# Servir plusieurs dépôts dans un unique sélecteur Portfolio multi-dépôts
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765

# Générer un instantané HTML statique autonome, un replay de build zéro-CDN + carte SVG ou un portail d'avancement public filtré par liste blanche
python3 cns/epic.py site build --out .cns-site/index.html
python3 cns/epic.py replay --out .cns-site/build-replay.html --svg-out .cns-site/build-replay.svg
python3 cns/epic.py site export-public --out ./public-status --with-embed
```

### Cycle de vie des epics et des cartes (exécuté automatiquement par les agents)

```sh
# Initialiser un nouvel epic, rappeler l'historique associé ou inspecter ce qui est prêt dès maintenant
python3 cns/epic.py init --epic specs/EPIC_001_APP --id EPIC_001_APP --title "Core App Launch"
python3 cns/epic.py recall "auth token" --limit 12
python3 cns/epic.py find --status open --epics --json
python3 cns/epic.py find "auth token" --status open --severity P0 --json
python3 cns/epic.py bug --repo /path/to/repo --title "Fix crash on reload" --severity P0 --scope "Repro steps" --json
python3 cns/epic.py ready --epic specs/EPIC_001_APP
python3 cns/epic.py brief S1-01 --epic specs/EPIC_001_APP

# Créer des cartes de travail, des bugs de premier plan ou renuméroter des ID dupliqués hors ligne
python3 cns/epic.py new S1-02 --epic specs/EPIC_001_APP --title "Implement auth middleware" --depends-on S1-01
python3 cns/epic.py bug --epic specs/EPIC_001_APP --title "Token refresh race" --severity P1
python3 cns/epic.py renumber S1-02 S1-09 --epic specs/EPIC_001_APP

# Prendre en charge atomiquement avec propriété de fichiers déclarée (avec option de création d'un worktree frère), commenter, rembobiner, libérer, promouvoir des éléments du backlog et poser un point de contrôle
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

### Modèles, plans et boîte du propriétaire (Owner Inbox)

```sh
# Parcourir et appliquer les modèles de cartes intégrés (crucible, formal-verify, cold-eye-align, visual-qa, ...)
python3 cns/epic.py template list
python3 cns/epic.py new S2-01 --epic specs/EPIC_001_APP --template crucible --var topic="Auth Redesign"

# Parcourir et appliquer des plans de boucle multi-cartes atomiques (hardened-epic, product-onramp, breakthrough-discovery, dialectical-panel, ...)
python3 cns/epic.py blueprint list
python3 cns/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP --var feature="Billing API"
python3 cns/epic.py blueprint apply product-onramp --epic specs/EPIC_001_APP --var product="Billing API"
python3 cns/epic.py blueprint apply dialectical-panel --epic specs/EPIC_001_APP --var topic="Architecture Review"

# Activer en option des workflows composables, équipes d'agents nommées, panels dialectiques avec sièges humains, boucles bornées et recommandations méthodologiques à $0
python3 cns/epic.py teams list
python3 cns/epic.py workflow list
python3 cns/epic.py workflow plan research-to-spec --var topic="Architecture Review"
python3 cns/epic.py panel formats --json
python3 cns/epic.py methodology list --json
python3 cns/epic.py methodology recommend "stalled after 2 rewinds" --json
python3 cns/epic.py loop evaluate S1-03 --epic specs/EPIC_001_APP --passed --reason "Rubric >= 0.85"

# Mettre en file, trier ou acquitter les directives humaines et l'ingestion externe (_cns/OWNER_INBOX.md + Stream #1 Inbox)
python3 cns/epic.py inbox list --epic specs/EPIC_001_APP
python3 cns/epic.py inbox add --epic specs/EPIC_001_APP --author owner --message "Ship billing migration before dark mode"
python3 cns/epic.py inbox ack INBOX-001 --epic specs/EPIC_001_APP --by antigravity-1
python3 cns/epic.py intake add --source-channel email_gmail --title "Urgent billing fix" --body "..."
python3 cns/epic.py intake sync-email --dry-run --stdin
python3 cns/epic.py intake routes --json
python3 cns/epic.py intake render-worker --domain example.com
python3 cns/epic.py board watch --agent coordinator --wake-on-message --watch-inbox --inbox-poll-seconds 60
```

### Tableau Metaswarm, réservations, Pause / Reprise et récupération après crash

```sh
# Vérifier la présence en direct, lire/rechercher des fils du tableau et publier des messages inter-IDE ou directs vers un epic
python3 cns/epic.py board status
python3 cns/epic.py board presence
python3 cns/epic.py board read --limit 20
python3 cns/epic.py board search "schema"
python3 cns/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-02 --message "Ready for S2?"
python3 cns/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_APP --kind directive --priority high --message "Prioritize auth fix"
python3 cns/epic.py board watch --agent program-lead --wake-on-message --timeout 300
python3 cns/epic.py wait-card S1-01 --epic specs/EPIC_001_APP --timeout 120

# Réserver atomiquement des numéros d'epic, des ID de cartes ou des chemins de fichiers pas encore créés
python3 cns/epic.py board reserve epic --agent antigravity-coord
python3 cns/epic.py board reserve path src/api/auth.py --agent antigravity-coord
python3 cns/epic.py board reservations
python3 cns/epic.py board unreserve path:src/api/auth.py --agent antigravity-coord

# Pause / Reprise d'urgence, attente réactive de pause, archivage non destructif du tableau et synchro Git
python3 cns/epic.py board pause --message "Hold for schema review"
python3 cns/epic.py board watch --agent antigravity-1 --timeout 60
python3 cns/epic.py board resume --message "Schema approved"
python3 cns/epic.py board archive --confirm --reason "End of Wave 1"
python3 cns/epic.py board sync

# Inspecter les verrous bloqués (lecture seule), consulter les diffs bornés de worktrees sales ou balayer/récupérer les verrous plantés
python3 cns/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP
python3 cns/epic.py diff S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py reclaim --sweep --epic specs/EPIC_001_APP
python3 cns/epic.py sentinel set wave-1 --status READY --ci-green
python3 cns/epic.py sentinel check wave-1
```

### Contrôles de santé, validation, linting de règles et mises à niveau

```sh
# Post-Upgrade Doctor (`DOC-01`..`DOC-21`, lecture seule par défaut ; --fix / --fix-gitignore / --clean-junk / --fix-stale-locks / --ack sur option), GC non destructif des cartes livrées et auto-entretien en option
python3 cns/epic.py doctor
python3 cns/epic.py doctor --fix
python3 cns/epic.py doctor --fix-gitignore --clean-junk --fix-stale-locks
python3 cns/epic.py doctor --ack
python3 cns/epic.py gc --shipped --dry-run
python3 cns/epic.py housekeep --dry-run

# Automatisation du Release Playbook (lorsque modules/releases est installé)
python3 cns/epic.py rel init-playbook --profile standard --json
python3 cns/epic.py rel gate-check REL-01 --epic specs/EPIC_001_REL

# Policy Studio, Constitution IA Couche 0.5, Décisions bloquantes, Usine de connaissance, Wait-Human et Archive réversible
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

# Validation stricte d'epic, porte de preuve PR, portes opt-in Plan/QA, reçus, fraîcheur des preuves, réconciliation du backlog, contrôles de confidentialité, hygiène des dépendances et linter de règles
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

# Prise en main en 10 secondes, installer/mettre à niveau en sécurité ou actualiser votre CLI globale de confiance (~/.cns/trusted/)
python3 cns/epic.py init --dry-run
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade
python3 /path/to/swarmcns/scripts/install_global.py --upgrade
```

### Sécurité zéro-confiance, budgets d'appareil, bac à sable et gouvernance d'équipe

```sh
# Vérifier tout dépôt externe depuis votre CLI globale de confiance en lecture seule AVANT de l'ouvrir dans un IDE IA
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# Inspecter la politique de confiance, le profil matériel de l'appareil, la Salle de contrôle terminal en direct, le classement et l'ingestion FinOps et le bac à sable Docker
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

# Baux Git CAS distants optionnels (désactivés par défaut ; à activer via leases.remote_enabled: true)
python3 cns/epic.py lease status S1-01 --epic specs/EPIC_001_APP

# Invitations multi-utilisateurs, candidatures de contributeurs et gestion des membres
python3 cns/epic.py team invite --github bob --handle bob --role member
python3 cns/epic.py team applications
python3 cns/epic.py team kick bob --reason "Rotating access"
```

### Serveur MCP natif, Orchestrateur Maître et modules optionnels

```sh
# Afficher la config MCP à moindre privilège pour Claude, Antigravity, Cursor, Devin, OpenCode, Cline, Roo Code, Zed, Goose, Amp, OpenClaw ou VS Code, ou servir en stdio
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client antigravity
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client zed
~/.cns/bin/cns mcp serve --repo /path/to/your-repo --profile cos
~/.cns/bin/cns mcp serve --repo /path/to/your-repo --transport http --host 127.0.0.1 --port 8768 --profile owner_readonly

# Boucle externe de l'Orchestrateur Maître (statut, plafond de politique, tick de veille, arbitrage, Skeptic QA)
python3 cns/epic.py orchestrator status
python3 cns/epic.py orchestrator policy
python3 cns/epic.py orchestrator tick --json
python3 cns/epic.py orchestrator skeptic --solo --json

# Modules optionnels (si activés via --with-module), webhooks signés, plugins IDE et decks de présentation UI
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

[↑ Haut de page](#table-des-matières)

---

## Documentation et exemples

- **[docs/FAQ.md](../../docs/FAQ.md)** — Foire aux questions (`106` Q&R) couvrant l'installation, la coordination multi-IDE, les postures de confidentialité, la gouvernance Autopilot, les profils MCP, le routage des modèles, le dépannage et la licence Fair Source.
- **[docs/handbooks/README.md](../../docs/handbooks/README.md)** — **46 manuels opérationnels pas à pas :**

| Domaine | Manuels opérationnels |
| :--- | :--- |
| **Coordination, cycle de vie, Autopilot et mémoire** | [Workflows, équipes, personas et panels dialectiques](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md) · [Portes de qualité, baux distants et mode fork contributeur](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md) · [Découverte de percée et panels dialectiques](../../docs/handbooks/BREAKTHROUGH_DISCOVERY_HANDBOOK.md) · [Routage des modèles et clés API](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md) · [Services d'arrière-plan et démarrage automatique (`cns service`)](../../docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md) · [Cycle de Vie Autonome du Projet](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md) · [Plan de Contrôle Communauté et Support](../../docs/handbooks/COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md) · [Usine de Connaissance Git-Native](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md) · [Metaswarm local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [Boîte de réception et passerelle e-mail](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) · [Pilote automatique, Réflexes et ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md) · [Worktrees et `cns rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md) · [Salle de contrôle terminal et FinOps](../../docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md) · [Recall, Triggers et Bake-offs](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md) · [Power Workflows (`v1.5.0`)](../../docs/handbooks/POWER_WORKFLOWS_HANDBOOK.md) · [Program Orchestrator](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md) · [Administration multi-utilisateurs](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md) · [Orchestrateur Maître](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md) · [Chef de cabinet MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Workers cloud et bac à sable](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [Portail d'essaim communautaire](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md) |
| **Passerelles d'écosystème, trackers et plugins** | [Webhooks et passerelles d'automatisation](../../docs/handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md) · [Plugins IDE et passerelle GitHub](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md) · [Passerelle trackers et CRM](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md) · [OpenResearch et essaims scientifiques](../../docs/handbooks/OPENRESEARCH_AND_SCIENTIFIC_SWARMS_HANDBOOK.md) |
| **Ingénierie, design, SRE et qualité** | [Paquets de preuve PR et confiance](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md) · [Vérification inter-modèles et Skeptic](../../docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md) · [Méthodologie de conception rigoureuse (`/cns-design`)](../../docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md) · [Profilage des chemins critiques](../../docs/handbooks/HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md) · [Ops SRE et incidents](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md) · [Bonnes pratiques et Crucibles](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md) · [Vérification formelle](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) · [Incident et récupération](../../docs/handbooks/INCIDENT_AND_RECOVERY_RUNBOOK.md) · [Adopter un dépôt existant](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md) · [Règles et linter de conflits](../../docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md) · [Demo Project et Collision Lab](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md) |
| **Modèles, modules et domaines** | [Modèles, plans et decks](../../docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) · [Modules personnalisés](../../docs/handbooks/CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md) · [Releases et post-mortems](../../docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md) · [Recherche et théorie](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md) · [Expériences et AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md) · [Essaims de preuves Lean 4](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md) · [CRM et opérations commerciales](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md) · [Base de connaissances et dépôts non-code](../../docs/handbooks/KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md) · [Flotte de bots autonomes et ops d'entreprise](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md) |

- **Documents de référence principaux :** [QUICKSTART.fr.md](QUICKSTART.fr.md) · [Carte d'Architecture de Plateforme](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [Matrice Comparative](../../docs/COMPARISON_MATRIX.md) · [Permissions des agents et Grok Bot](../../docs/AGENT_PERMISSIONS.md) · [Prompt d'essai à blanc](../../instructions/DRY_RUN_PROMPT.md) · [Prompt de démarrage](../../instructions/GET_STARTED_PROMPT.md) · [Vocabulaire](../../docs/VOCABULARY.md) · [Installation](../../docs/INSTALLATION.md) · [Guide utilisateur](../../docs/USER_GUIDE.md) · [Architecture](../../docs/ARCHITECTURE.md) · [Modèle de sécurité](../../SECURITY.md) · [Vérification](../../docs/VERIFICATION.md) · [Guide de style documentaire](../../docs/DOCS_STYLE_GUIDE.md) · [Guide des licences en langage clair](../../docs/LICENSING.md) · [CLA](../../CLA.md) · [CHANGELOG.md](../../CHANGELOG.md) (`v0.1.0` → `v2.2.1`)
- **Exemples et terrains de jeu :**
  - *Terrains de jeu, bacs à sable et CI :* [Demo Project](../../examples/showcase-demo/README.md) · [Advanced Test Lab](../../examples/advanced-test-lab/README.md) · [Collision Lab](../../examples/collision-lab/README.md) · [Bac à sable zéro-confiance](../../examples/zero-trust-sandbox/README.md) · [Worktrees](../../examples/worktrees/README.md) · [Modules](../../modules/README.md) · [Modèles CI GitHub Actions](../../examples/ci/README.md) · [Workflow CI formelle](../../.github/workflows/formal.yml)
  - *Recettes IDE, graphes de code et automatisation :* [Formulaire de contact Cloudflare Turnstile](../../examples/integrations/cloudflare-turnstile-contact-form/README.md) · [SuperPlane × Verified by SwarmCNS](../../examples/integrations/superplane-verified-by-cns.md) · [Guide d'intégration Devin](../../examples/integrations/devin-cns-integration.md) · [OpenCode](../../examples/integrations/opencode-cns-integration.md) · [OpenHands](../../examples/integrations/openhands-cns-integration.md) · [Cline & Roo Code](../../examples/integrations/cline-roo-cns-integration.md) · [Factory et Jules](../../examples/integrations/factory-and-jules.md) · [Repomix, DeepWiki et LangGraph](../../examples/integrations/code-graph-repomix-deepwiki-langgraph.md) · [Alook et Discord Factory](../../examples/integrations/alook-and-discord-factory.md) · [The Harness et ACP](../../examples/integrations/the-harness-and-acp.md) · [Ingestion de bugs Sentry & CI](../../examples/integrations/sentry-ci-bug-intake.md) · [Passerelles Code-Graph](../../examples/integrations/code-graph-cns-bridges.md) · [Autres clients (recettes Vague 2)](../../examples/integrations/wave2-clients-cns-setup.md) · [Recettes de synchronisation de trackers](../../examples/integrations/trello-linear-salesforce-sync.md) · [Recettes d'intégration](../../examples/integrations/mobile-approval-relay.md)

[↑ Haut de page](#table-des-matières)

---

## Limites opérationnelles

SwarmCNS est un outil local de workflow, de preuve et de coordination natif Git — pas un SaaS multi-locataire hébergé ni un ordonnanceur de tâches distribué. Les écritures d'état individuelles sont atomiques face aux crashs sous verrous de fichiers POSIX, tandis que les points de contrôle multi-fichiers restent des mises à jour coordonnées à rédacteur unique. Le tableau de bord local se lie strictement à la boucle locale (`127.0.0.1` / `localhost` / `::1`) et fonctionne en lecture seule par défaut, sauf si vous passez `--writable` pour activer le plan de contrôle humain protégé contre le CSRF ([Architecture](../../docs/ARCHITECTURE.md) · [Modèle de sécurité](../../SECURITY.md)).

[↑ Haut de page](#table-des-matières)

---

## Comment SwarmCNS a été conçu

SwarmCNS n'a pas été dessiné sur un tableau blanc — il est né d'environ un an de développement agentique intensif et pratique, représentant quelque **15 millions de lignes de code** écrites entre **Cursor, Claude Code, Codex** et **Antigravity** sur des applications d'entreprise, des produits grand public et des projets de recherche personnels. En chemin, je me suis heurté de plein fouet à tous les murs que rencontrent les équipes travaillant avec des agents de code IA : érosion du contexte, décisions oubliées, déclarations « terminé » périmées, fils perdus d'une session à l'autre et agents parallèles empiétant sur le travail des autres.

J'ai d'abord conçu le système de cartes de SwarmCNS pour maintenir la discipline du développement piloté par specs au fil de longues sessions d'agents, puis j'ai formalisé ces schémas dans ce dépôt SwarmCNS autonome. Une fois le dépôt central créé, j'ai commencé à **utiliser SwarmCNS pour construire et améliorer SwarmCNS lui-même**. C'est de cette boucle d'auto-utilisation (*dogfooding*) que sont nées les capacités Metaswarm pilotées par Git de SwarmCNS — transformant des essaims distincts tournant dans des chats séparés au sein d'Antigravity (aux côtés de sessions inter-IDE dans Claude Code, Codex et Cursor) en équipes coordonnées partageant verrous en direct, décisions en ajout seul, preuves liées par empreinte et portes de revue automatisées sur la même base de code.

[↑ Haut de page](#table-des-matières)

---

## Contribution, sécurité et crédits multi-agents

Une idée, une demande de fonctionnalité ou un bug à signaler ? Rejoignez les [Discussions GitHub](https://github.com/swarmcns/swarmcns/discussions), ouvrez un ticket dans les [GitHub Issues](https://github.com/swarmcns/swarmcns/issues) ou envoyez vos demandes privées de support/sécurité à **[support@swarmcns.ai](mailto:support@swarmcns.ai)** (acheminé vers le back-office privé `support_public_quarantined` de SwarmCNS). Les PR de la communauté sont chaleureusement accueillies — consultez **[CONTRIBUTING.md](../../CONTRIBUTING.md)** et **[SECURITY.md](../../SECURITY.md)**.

### Provenance multi-agents

SwarmCNS est créé et maintenu par **Nova Spivack**, et activement **utilisé en interne (*dogfooded*)** avec SwarmCNS lui-même à travers des workflows multi-agents et inter-IDE. Aux côtés de l'architecture, de la conception et des revues humaines assurées par Nova Spivack, SwarmCNS a été construit de façon collaborative à travers plusieurs agents et IDE de code IA :

1. **Antigravity** — Bâtisseur principal et orchestrateur Metaswarm multi-agents de SwarmCNS `v0.1` à `v2.2.1`, pilotant la CLI centrale native Git, le serveur MCP, le tableau de bord local, les modules optionnels et la suite de vérification formelle.
2. **Claude Code** — Co-développement inter-IDE, contributions au module optionnel Théorie et raisonnement, et tests multi-sessions.
3. **Codex** — Tests de coordination inter-IDE, affinage de la CLI et revues de code.
4. **Grok Build (anciennement Cursor)** — Tests de coordination inter-IDE, intégration dans l'espace de travail et itérations UI.

[↑ Haut de page](#table-des-matières)

---

## Licence

Le cœur de SwarmCNS est **Fair Source (`FSL-1.1-Apache-2.0`)** (`Copyright (c) 2026 Nova Spivack`) — gratuit pour un usage interne commercial et personnel illimité, avec conversion automatique vers **`Apache-2.0`** après 2 ans (voir [fsl.software](https://fsl.software), [fair.io](https://fair.io) et le **[Guide des licences en langage clair (`docs/LICENSING.md`)](../../docs/LICENSING.md)**).

Nous prévoyons de développer à l'avenir des produits commerciaux et premium optionnels au-dessus du cœur Fair Source, tout en gardant le cœur gratuit pour un usage personnel, de recherche et interne en entreprise.

- **Usage interne commercial et personnel gratuit et illimité :** Particuliers, chercheurs, startups et entreprises peuvent librement installer et utiliser SwarmCNS comme outil de développement et de workflow au sein de dépôts personnels ou commerciaux.
- **Composants Edge sous `Apache-2.0` :** Les actions CI interagissant avec le dépôt (`actions/cns-proof-check/`), les plugins IDE (`plugins/`), les skills et les modèles CI (`examples/ci/`) sont sous licence **`Apache-2.0`**.
- **Versions historiques (`<= v1.10.x`) :** Les versions `<= v1.10.x` publiées sous l'ancien nom (`novaspivack/eos`) restent irrévocablement sous **`AGPL-3.0-only`**.
- **Licences commerciales :** Des licences commerciales distinctes (pour l'intégration OEM, des dérivés propriétaires, des offres commerciales/premium concurrentes ou des services commerciaux hébergés pendant la fenêtre FSL de 2 ans) sont disponibles auprès de Nova Spivack — contactez **[support@swarmcns.ai](mailto:support@swarmcns.ai)**.
- **Contributions externes (`CLA.md`) :** Les pull requests externes nécessitent d'accepter l'**[Accord de licence de contributeur (`CLA.md`)](../../CLA.md)** rédigé en langage clair. Consultez **[CONTRIBUTING.md](../../CONTRIBUTING.md)** pour plus de détails.

[↑ Haut de page](#table-des-matières)
