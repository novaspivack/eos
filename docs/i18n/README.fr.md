<!-- eos-i18n-source: README.md -->
<!-- eos-i18n-source-sha256: 0f6bd52e62c70a10c78bc2fc31912636fd59e775521443be4fc895d13388cb9f -->

# EOS : le plan de contrôle open source et natif Git pour les usines logicielles d'IA

[![CI](https://github.com/novaspivack/eos/actions/workflows/ci.yml/badge.svg)](https://github.com/novaspivack/eos/actions/workflows/ci.yml)
[![Verified by EOS](https://github.com/novaspivack/eos/actions/workflows/eos-pr-proof.yml/badge.svg)](https://github.com/novaspivack/eos/actions/workflows/eos-pr-proof.yml)
[![Release](https://img.shields.io/github/v/release/novaspivack/eos)](https://github.com/novaspivack/eos/releases/latest)
[![License: AGPL-3.0](https://img.shields.io/badge/License-AGPL--3.0-blue.svg)](../../LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](../../requirements.txt)

**Pilotez une usine logicielle sur tout son cycle de vie avec les agents de code IA que vous utilisez déjà — 100 % gratuit et open source (AGPL-3.0), sans serveur, sans base de données, sans clés API et sans enfermement fournisseur.** EOS transforme de simples fichiers Markdown et YAML versionnés sous Git dans votre dépôt en un plan de contrôle partagé pour les agents de code IA et les humains — combinant un tableau de bord multi-dépôts en direct, des prises en charge atomiques de cartes, des verrous de fichiers, une mémoire persistante, des reçus de vérification, des portes de preuve PR, un Pilote automatique activable sur option avec coupe-circuit en <= 5s et des garde-fous formellement vérifiés — nativement connecté à Claude Code, Codex, Antigravity, Cursor, OpenClaw, Gemini CLI, Zed et à votre pile via MCP, ACP, GitHub, e-mail et trackers de tickets afin que les agents puissent planifier, construire, vérifier et livrer en parallèle sans jamais se gêner.

[Démarrage rapide](QUICKSTART.fr.md) · [Carte de la plateforme](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [Matrice comparative](../../docs/COMPARISON_MATRIX.md) · [**Aide-mémoire CLI**](#aide-mémoire-cli) · [**FAQ (72 Q&R)**](../../docs/FAQ.md) · [**Manuels (37 guides)**](../../docs/handbooks/README.md) · [Permissions des agents](../../docs/AGENT_PERMISSIONS.md) · [Vocabulaire](../../docs/VOCABULARY.md) · [Modèle de sécurité](../../SECURITY.md) · [Vérification](../../docs/VERIFICATION.md)

![EOS — Epic Operating System](../../docs/images/eos-cover.png)

### Pourquoi EOS

Les agents de code IA excellent dans une seule fenêtre de contexte et échouent entre sessions : ils perdent la mémoire lors de la compaction du contexte, s'écrasent mutuellement leurs fichiers et déclarent « terminé » sans preuve d'exécution.

EOS transforme votre propre dépôt Git en plan de contrôle — état en pur Markdown + verrous atomiques + reçus de commandes SHA-256 + budgets FinOps + tableau de bord humain local — sans base de données, sans hébergement cloud et sans enfermement fournisseur.

### Fonctionne avec

- **IDE et éditeurs IA :** Claude Code · OpenAI Codex · Grok Build (Cursor) · Antigravity · Gemini CLI · VS Code / GitHub Copilot · Windsurf · Zed · OpenCode · Cline · Roo Code · Goose · Amp
- **Agents autonomes et distants :** OpenHands · Cognition Devin · OpenClaw · Nous Hermes · runners cloud headless (`superplane`, GitHub Actions) · Google Workspace Gemini (`@gmail.com`) + Cloudflare Email Worker
- **Protocoles ouverts :** MCP (`43` outils sur `readonly`/`inbox_only`/`cos`/`full`) · Agent Client Protocol (ACP) · OTLP FinOps

### Démarrage rapide (environ 60 secondes)

```sh
# 1. Installer dans n'importe quel dépôt Git existant (sans npm, Node ni base de données)
uvx epic-operating-system init

# 2. Ou installer directement depuis la source
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo

# 3. Ouvrir le tableau de bord local en boucle locale uniquement
python3 eos/epic.py site serve --writable --port 8765
```

> [!NOTE]
> **Nouveautés dans `v1.8.0` — Boîte de réception en direct, double passerelle e-mail et Pilote automatique durci (100 % Open Source / AGPL-3.0)**
>
> EOS `v1.8.0` ajoute une **boîte de réception universelle et une double passerelle e-mail** pour capturer des idées ou incidents depuis n'importe où, un profil MCP isolé pour le triage sans accès au dépôt, le score de confiance de merge, la remédiation automatique des verrous périmés et une boucle formelle complète pour le design et les workflows d'usine — le tout en pur stdlib Python 3.10+ + PyYAML.
>
> - **Boîte de réception universelle, passerelle e-mail et alerte Push-on-Intake ([Manuel Boîte de réception et passerelle e-mail](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) · [`v1.8.0`](../../CHANGELOG.md#180--2026-12-09)) :** Capturez idées, bugs et approbations en déplacement via `eos intake add|triage`, le profil MCP blind write-only `inbox_only` (`eos_intake_add`), ou le double routage `<mailbox>+eos-inbox[-<repo>]@<domain>` via Google Workspace Gemini ou Cloudflare Email Worker — avec avis Push-on-Intake `.eos-board/` et observateur `$0` `eos board watch --watch-inbox`.
> - **Confiance de merge, remédiation `DOC-18` et porte du playbook de release ([Manuel Releases et post-mortems](../../docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md) · [`v1.8.0`](../../CHANGELOG.md#180--2026-12-09)) :** Calculez le score de confiance de merge (`framework/eos_proof.py`) combinant couverture de preuves, dérive post-vérification et chevauchement de fichiers ; nettoyez en toute sécurité les verrous expirés via `eos doctor --fix-stale-locks` (`DOC-18`) et validez les check-lists de sortie avec `eos rel init-playbook` et `eos rel gate-check`.
> - **`/eos-design` en 4 modes, `20` modèles de cartes, `13` plans et `eos_factory.yaml` ([Manuel Méthodologie de conception rigoureuse](../../docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md) · [`v1.8.0`](../../CHANGELOG.md#180--2026-12-09)) :** Nouvelle 13e commande slash `/eos-design` pour des revues d'architecture/UI rigoureuses, manifeste déclaratif d'usine `eos_factory.yaml`, guide de profilage des chemins critiques et gestion d'incidents SRE — portant le total à **37 manuels opérationnels** (`20` modèles YAML, `13` plans et **15 préréglages `--client`** avec `--client gemini-cli`).
> - **41 modules Lean 4 (`325` théorèmes publics / `297` `decide`), 7 modèles TLA+ et 43 outils MCP ([Manuel de vérification formelle](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) · [`v1.8.0`](../../CHANGELOG.md#180--2026-12-09)) :** Nouveaux modules Lean pour quarantaine boîte de réception, e-mail, verrous périmés, dérive de release et politique d'usine (`359` théorèmes au total, `0 sorry`, `0 axiom`), nouveau modèle TLA+ `EOSStaleLockRace.tla` (`7` modèles / `14` configs, `2,978,644` états Fixed validés), **18 contrôles Doctor (`DOC-01`..`DOC-18`)** et **43 outils MCP** (`23` `readonly` / `1` `inbox_only` / `41` `cos` / `43` `full`).
>
> <details>
> <summary>Versions précédentes (`v1.7.0` → `v1.0.0`) — Usine Autonome, Mémoire hybride, Bake-offs, Worktrees natifs, `eos rewind`, `eos top` et plus</summary>
>
> - **La couche Usine Autonome (`v1.7.0`, [`v1.7.0`](../../CHANGELOG.md#170--2026-12-09)) :** Module `autopilot` plafonné par budget, moteur réactif sans daemon `eos reflex eval`, kill-switch à 4 niveaux (`eos kill-switch`), interopérabilité ACP à 3 niveaux (`eos acp serve`), `eos skills` portables, `eos dispatch` + recette SuperPlane × Verified by EOS, dogfooding `.github/workflows/eos-pr-proof.yml` et `DOC-17` ([Manuel Pilote automatique, Réflexes et ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)).
>
> - **Mémoire hybride (`eos recall`), déclencheurs `wake_on:` + `DOC-16`, `eos bakeoff`, salles `#epic` en direct, FinOps OTLP et Sim-Lab `$0` ([`v1.6.0`](../../CHANGELOG.md#160--2026-12-09)) :** Recherche hybride locale en pur stdlib (BM25 + symboles + récence + embeddings sémantiques) et outil MCP `eos_recall_related` ; déclencheurs déclaratifs sans polling `wake_on:` ; bancs d'essai par pile de rôles (`eos bakeoff compare`) + vérification holdout (`verify --holdout`) + Typed Personas ; salles collaboratives `#epic` + `eos top --portfolio` + récepteur local OTLP (`usage otlp-listen`) + Devin ACUs ; simulateur `$0` `eos sim-lab` et préréglages `--client` pour Zed, Goose et Amp ([Manuel Recall, Triggers et Bake-offs](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md)).
> - **Audit de sécurité complet, durcissement transversal de confidentialité et correctifs ([`v1.5.2`](../../CHANGELOG.md#152--2026-12-09)) :** Clôture plus de 35 constats transversaux vérifiés à `0 P0, 0 P1, 0 P2` sur 8 rondes de vérification à froid — unifiant la parité `exclude_private` à travers les outils/ressources MCP, HTTP/chronologie/archives du tableau de bord et passerelles, renforçant le cloisonnement multi-utilisateurs, les montages `.eos-local` en lecture seule dans DevContainer, les chemins protégés insensibles à la casse/jokers, les dérogations `Owned Files SHA-256` sur 1 commit, l'orchestration Skeptic multi-épiques, les lecteurs sans verrou du tableau, `doctor --no-global --strict`, le cache/RTL du tableau de bord et la tarification d'écriture en cache FinOps ([Modèle de sécurité](../../SECURITY.md) · [Vérification](../../docs/VERIFICATION.md)).
> - **Badges universels `Verified by EOS` pour les pushes directs, GitHub Releases et `README.md` ([`v1.5.1`](../../CHANGELOG.md#151--2026-12-09)) :** La porte de preuve en 5 lignes vérifie désormais les pushes directs sur `main` en plus des pull requests (publiant les paquets de preuve complets dans le résumé du job Actions et échouant de manière fermée en cas de dérive ou de commits non liés), appose un badge `Verified by EOS` sur chaque GitHub Release automatisée et affiche hors ligne un badge `README.md` en direct prêt à copier lors d'`eos init` ([Manuel des paquets de preuve PR et de la confiance](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md)).
> - **Worktrees Git natifs et découverte automatique d'IDE ([`v1.5.0`](../../CHANGELOG.md#150--2026-12-09)) :** Prenez des cartes en charge sur des worktrees frères isolés (`epic.py claim --worktree`, `epic.py worktree`), détectez automatiquement les worktrees créés par **Antigravity, Claude Code, Cursor et Devin**, gardez `_eos/` unifié sur le checkout principal (`--git-common-dir`), vérifiez les squash-merges en toute sécurité et exécutez `worktree gc` sans destruction ([Manuel Worktrees et `eos rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md)).
> - **Retour arrière temporel et mémoire négative (`eos rewind`) ([`v1.5.0`](../../CHANGELOG.md#150--2026-12-09)) :** Archivez les patchs sales et les reçus de tests en échec avant de réinitialiser les tentatives ratées vers leur instantané d'avant prise en charge — tout en préservant les fichiers non suivis préexistants et en ajoutant une entrée expurgée des secrets `## Prior Attempt Summary (Do Not Repeat)` afin que l'agent suivant ne répète jamais l'erreur.
> - **Salle de contrôle terminal en direct (`eos top`) et FinOps empirique ([`v1.5.0`](../../CHANGELOG.md#150--2026-12-09)) :** Supervisez essaims actifs et worktrees dans un cockpit terminal en pur stdlib (`eos top`), ingérez en option les journaux locaux Claude Code / Codex (`eos usage ingest`), surchargez les tarifs ou modes abonnement/local et comparez les modèles sur le **coût par carte vérifiée** et le **gaspillage de reprise** ([Manuel Salle de contrôle terminal et FinOps](../../docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md)).
> - **12 commandes slash natives `/eos*`, commits signés sur option, UX Power Fleet du tableau de bord et manuels précédents ([`v1.5.0`](../../CHANGELOG.md#150--2026-12-09)) :** Ajoute un **pack natif de 12 commandes slash `/eos*`** (`/eos`, `/eos-status`, `/eos-next`, `/eos-card`, `/eos-bug`, `/eos-ship`, `/eos-rewind`, `/eos-top`, `/eos-plan`, `/eos-crucible`, `/eos-audit`, `/eos-harden`) dans Antigravity, Claude Code, Cursor et OpenCode, la vérification optionnelle des commits GPG/SSH (`require_signed_commits`), les diffstats par comptage seul, les vues Worktree Health, Rewind Timeline et FinOps Leaderboard du tableau de bord, les bannières de mise à niveau/rechargement, les Releases GitHub automatisées + étiquette flottante `@v1` et les manuels avancés ([Manuel Power Workflows](../../docs/handbooks/POWER_WORKFLOWS_HANDBOOK.md) · [Manuel Paquets de preuve PR et confiance](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md) · [Manuel Vérification inter-modèles et Skeptic](../../docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md)).
> - **Paquets de preuve PR, `eos init`, `eos replay`, porte inter-modèles et clients Vague 1 ([`v1.4.0`](../../CHANGELOG.md#140--2026-12-09)) :** Vérifiez les PR localement ou avec une GitHub Action en 5 lignes (`actions/eos-proof-check`), démarrez en 10 secondes (`uvx epic-operating-system init`), exportez des films de build zéro-CDN (`eos replay`), activez la vérification `Writer != Auditor` et connectez OpenCode, Cline, Roo Code, OpenHands ainsi que l'ingestion Sentry/Datadog/CI-log ([Manuel Paquets de preuve PR et confiance](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md) · [Manuel Vérification inter-modèles et Skeptic](../../docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md)).
> - **Garde-fous anti-fuite de confidentialité, diffs de worktrees sales, Cognition Devin et promotion de cartes ([`v1.3.2`](../../CHANGELOG.md#132--2026-12-08)) :** Appliquez des flux privés ignorés par Git et des hooks pre-commit (`epic.py check-privacy`), inspectez localement des diffs expurgés des secrets issus de worktrees récupérés (`epic.py diff`), connectez Cognition Devin (`--client devin`) et promouvez atomiquement des idées différées (`epic.py promote`).
> - **Paquet officiel PyPI et conformité multi-marketplaces ([`v1.3.1`](../../CHANGELOG.md#131--2026-12-08)) :** Installez les CLI autonomes `eos` et `eos-mcp` partout via `pip install epic-operating-system`, avec prise en charge vérifiée du **Registre Officiel MCP** (`registryType: "pypi"`), du format **Portable Agent Plugins v1.0.0** (`plugins/agent-plugin/` pour **Nous Research Hermes Agent**) et conformité stricte pour **Antigravity Marketplace** ([Manuel plugins IDE et passerelle GitHub](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)).
> - **Passerelle trackers/CRM, sécurité du forking et détection des boucles de réessai ([`v1.3.0`](../../CHANGELOG.md#130--2026-12-08)) :** Synchronisez des tranches actives filtrées depuis Jira, Linear, Trello, Notion, Salesforce/HubSpot et des trackers JSON personnalisés (`epic.py sync`), cloisonnez les sessions `/fork` (`ForkedSessionError`), repérez les boucles d'échec de réessai d'outils (`reclaim.retry_loop_threshold`) et poussez automatiquement les directives en direct du tableau Antigravity ([Manuel passerelle trackers et CRM](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md) · [Manuel Metaswarm local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
> - **Documentation d'accueil en 8 langues, tableau de bord RTL 14 langues et passerelles d'écosystème ([`v1.0.0`](../../CHANGELOG.md#100--2026-12-06)–[`v1.2.1`](../../CHANGELOG.md#121--2026-12-08)) :** Consultez `README.md` et `QUICKSTART.md` en **8 langues**, basculez le tableau de bord entre **14 langues** (avec RTL arabe/hébreu et onglets détachables multi-écrans), configurez des webhooks signés (`epic.py notify`) et `--with-module github_bridge`, et appuyez-vous sur l'épinglage de preuves SHA-256 + reçus `epic.py verify`.
>
> </details>
>
> Détails techniques complets, options CLI et historique des versions : **[CHANGELOG.md](../../CHANGELOG.md)** · **[Dernière release](https://github.com/novaspivack/eos/releases/latest)**

### Comparaison d'EOS avec les usines logicielles, harnais d'agents et frameworks

Les usines logicielles hébergées exécutent des agents sur des serveurs distants, les harnais d'agents encapsulent une seule boucle de codage et les frameworks SDK vous demandent de bâtir votre propre couche d'orchestration. **EOS est le plan de contrôle 100 % gratuit, local-first et natif Git qui coordonne, mémorise et vérifie *tous* les agents de codage IA que vous utilisez déjà (`Claude Code`, `Codex`, `Antigravity`, `Cursor`, `Gemini CLI`, `OpenClaw`, etc.) dans votre propre dépôt** — sans serveur, sans base de données et sans qu'aucune donnée ne quitte votre machine.

Consultez la comparaison détaillée face aux usines logicielles hébergées/auto-hébergées, harnais d'agents et frameworks multi-agents (et comment EOS s'y associe) : **[Matrice Comparative EOS (`docs/COMPARISON_MATRIX.md`)](../../docs/COMPARISON_MATRIX.md)**.

---

### Mettez une étoile au dépôt, suivez les sorties

Si EOS facilite votre workflow multi-agents, laissez une **Étoile**, activez **Watch → Custom → Releases** (ou abonnez-vous au [flux Atom des releases](https://github.com/novaspivack/eos/releases.atom)) et échangez dans **[GitHub Discussions](https://github.com/novaspivack/eos/discussions)**.

> [!TIP]
> **🌐 Langues d'accueil (8) :** 🇺🇸 [English](../../README.md) · 🇨🇳 [简体中文](README.zh-CN.md) · 🇯🇵 [日本語](README.ja.md) · 🇰🇷 [한국어](README.ko.md) · 🇪🇸 [Español](README.es.md) · 🇧🇷 [Português](README.pt-BR.md) · 🇩🇪 [Deutsch](README.de.md) · 🇫🇷 **Français**
>
> *Ces 8 pages constituent la porte d'entrée multilingue pour démarrer rapidement — l'**interface interactive du tableau de bord EOS** prend quant à elle en charge **14 langues** (dont l'arabe et l'hébreu en RTL) via **Paramètres → Langue**.*
>
> La version [anglaise (`README.md`)](../../README.md) fait foi en tant que source canonique ; les améliorations par PR de locuteurs natifs sont les bienvenues.

---

## Table des matières

> **Arborescence complète de la plateforme (`1.` – `11.3`) :** Vous cherchez une carte hiérarchique numérotée de tous les sous-systèmes, intégrations, garde-fous, modules optionnels, méthodologies et manuels d'EOS ? Accédez directement à la **[Carte d'Architecture et de Capacités EOS (`docs/PLATFORM_ARCHITECTURE_MAP.md`)](../../docs/PLATFORM_ARCHITECTURE_MAP.md)**.

1. [Pourquoi EOS existe](#pourquoi-eos-existe)
2. [Démarrage rapide (2 minutes)](#démarrage-rapide-2-minutes)
3. [Vocabulaire de base et modèle opérationnel](#vocabulaire-de-base-et-modèle-opérationnel)
4. [Metaswarms, multi-IDE et sécurité multi-utilisateurs](#metaswarms-multi-ide-et-sécurité-multi-utilisateurs)
5. [Serveur MCP natif, Orchestrateur Maître et passerelles d'alertes](#serveur-mcp-natif-orchestrateur-maître-et-passerelles-dalertes)
6. [Visite du tableau de bord et démonstration interactive en direct](#visite-du-tableau-de-bord-et-démonstration-interactive-en-direct)
7. [Vérification formelle et garde-fous d'ingénierie](#vérification-formelle-et-garde-fous-dingénierie)
8. [Instructions pour les agents, règles de fonctionnement et chat du tableau de bord](#instructions-pour-les-agents-règles-de-fonctionnement-et-chat-du-tableau-de-bord)
9. [Modules optionnels composables et plans YAML purs](#modules-optionnels-composables-et-plans-yaml-purs)
10. [Aide-mémoire CLI](#aide-mémoire-cli)
11. [Documentation et exemples](#documentation-et-exemples)
12. [Limites opérationnelles](#limites-opérationnelles)
13. [Comment EOS a été conçu](#comment-eos-a-été-conçu)
14. [Contribution, sécurité et crédits multi-agents](#contribution-sécurité-et-crédits-multi-agents)
15. [Licence](#licence)

---

## Pourquoi EOS existe

Quiconque développe de vrais logiciels ou mène des projets de recherche avec des agents de code IA (**Antigravity, Claude Code, Codex, Grok Build (anciennement Cursor)** ou des essaims multi-agents) se heurte rapidement aux mêmes limites :

- **Érosion du contexte et amnésie de session :** Les longues conversations sont compactées ou réinitialisées, et les agents oublient les décisions d'architecture, les bugs ouverts ou la raison d'être d'une contrainte établie la veille.
- **Dérive d'état :** Les plans vivent dans un fichier Markdown, les cases à cocher dans un autre et les résumés de conversation dans un troisième — jusqu'à ce que personne ne sache plus ce qui est réellement terminé, bloqué ou sûr à entreprendre ensuite.
- **Déclarations « terminé » non vérifiées :** Les agents marquent des tâches comme achevées alors que le code a changé ensuite ou que les tests n'ont jamais été relancés.
- **Collisions multi-agents et humaines :** Un humain repriorise ou modifie une tâche pendant qu'un worker d'essaim y travaille activement, ou des agents en parallèle écrasent les mêmes fichiers.
- **Chats isolés et essaims cloisonnés :** Même au sein d'une seule application de code — ou entre différents outils et postes de coéquipiers — des conversations et des essaims distincts n'ont aucun moyen natif de se parler, de négocier la propriété des fichiers ou de se mettre en pause proprement sans se marcher dessus.
- **Lourdeur des outils externes :** Les outils de gestion de projet externes, les bases de données cloud et les démons de synchronisation SaaS cassent les workflows hors ligne et enferment l'état de votre projet hors de Git.

**EOS résout ce problème en transformant de simples fichiers Markdown et YAML versionnés sous Git dans votre dépôt en un système nerveux strict et auto-vérifiant.**

[↑ Haut de page](#table-des-matières)

---

## Démarrage rapide (2 minutes)

> Vous voulez le guide complet pas à pas ? Consultez **[QUICKSTART.fr.md](QUICKSTART.fr.md)** ou le **[Guide d'installation](../../docs/INSTALLATION.md)**.

### Prérequis

- **Git (obligatoire) :** EOS est conçu spécifiquement pour les dépôts Git — Git fournit la piste d'audit immuable des décisions, la sécurité de retour arrière, l'isolation via `.gitignore` pour l'état local/privé et la coordination entre appareils.
- **Python 3.10+** et `PyYAML` sur macOS ou Linux.

### Option A : Configuration automatisée avec votre agent de code (Recommandé — 1 prompt)

Choisissez votre niveau d'engagement — d'un **essai à blanc sans risque** sur une copie isolée de votre dépôt à une installation complète dans un dépôt **nouveau** ou **existant**. Ouvrez **n'importe quel** agent de code (**Antigravity, Claude Code, Codex, Grok Build (anciennement Cursor), Windsurf ou Gemini CLI**) dans votre dépôt Git et collez une ligne :

- **Vous voulez d'abord tester EOS sur votre propre dépôt ? (Essai à blanc 100 % réversible)** — Clone votre dépôt dans un dossier frère isolé (`../<repo>-eos-trial`), déploie le runtime complet `eos/` et les règles d'agent locales dans cette copie d'essai, lance le tableau de bord en direct sur *votre* base de code, et **ne touche jamais à votre vrai dépôt, à votre branche `main` ni aux fichiers globaux de votre IDE** (playbook complet : **[DRY_RUN_PROMPT.md](../../instructions/DRY_RUN_PROMPT.md)**) :

```markdown
Do a zero-risk, reversible EOS dry run on this repo by reading and following https://raw.githubusercontent.com/novaspivack/eos/main/instructions/DRY_RUN_PROMPT.md (or `instructions/DRY_RUN_PROMPT.md` in my local EOS checkout).
```

- **Prêt à installer dans votre dépôt (nouveau dépôt, existant ou mise à niveau) ?** — Lit la documentation d'EOS, audite les conflits de règles (`check-rules` / `doctor`), demande votre approbation avant toute modification, encadre les règles ajoutées entre des balises réversibles `<!-- eos:start --> ... <!-- eos:end -->` (installation propre en un seul commit), vérifie l'ensemble, affiche la commande du tableau de bord et se termine par un menu interactif à 5 options pour la suite (playbook complet : **[GET_STARTED_PROMPT.md](../../instructions/GET_STARTED_PROMPT.md)**) :

```markdown
Set up this repo to use EOS by reading and following https://raw.githubusercontent.com/novaspivack/eos/main/instructions/GET_STARTED_PROMPT.md (or `instructions/GET_STARTED_PROMPT.md` in my local EOS checkout).
```

> Vous voulez simplement jeter un œil à EOS sans toucher à votre propre dépôt ? Rendez-vous directement à **[Essayer EOS directement dans ce dépôt (Projet de démonstration)](#essayer-eos-directement-dans-ce-dépôt-projet-de-démonstration)** ci-dessous.

### Option B : Configuration manuelle (CLI pas à pas)

#### 1. Installer EOS dans votre projet (`eos init` en 10 secondes ou PyPI / `install.py`)

Initialisez n'importe quel dépôt Git en 10 secondes avec `uvx epic-operating-system init` (`eos init` — X-Ray sûr en lecture seule du dépôt, balises réversibles `<!-- eos:start -->` sur 13 clients dont `gemini-cli` et `--uninstall`), installez `eos` et `eos-mcp` globalement depuis PyPI (`pip install epic-operating-system`), ou copiez le **runtime complet et autonome d'EOS** dans un dépôt sans jamais écraser votre `AGENTS.md` :

```sh
# Prise en main en 10 secondes (prévisualisez d'abord l'X-Ray en lecture seule, ou installez la CLI autonome depuis PyPI)
uvx epic-operating-system init --dry-run
pip install epic-operating-system
```

```sh
# Installation standard — runtime EOS complet, sans cartes d'exemple (recommandé pour les dépôts existants)
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo

# Installation de démarrage — ajoute un epic d'exemple de prise en main à 4 cartes (specs/EPIC_000_EOS + specs/EOS_HOME.md)
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --with-starter

# Modules métier optionnels (répétable : autopilot, experiments, github_bridge, lean, ops, releases, theory, trackers)
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --with-module experiments --with-module releases

# CLI globale de confiance optionnelle (~/.eos/bin/eos) et pack de plugin IDE (antigravity | claude | cursor | codex | opencode | cline | roo)
python3 /path/to/eos/scripts/install_global.py
python3 /path/to/eos/scripts/install_plugin.py --target antigravity
```

Ajoutez les fichiers générés localement par EOS à votre `.gitignore` (ou exécutez `python3 eos/epic.py doctor --fix-gitignore`) :

```gitignore
.eos-site/
.eos-chat/
.eos-board/
.eos-local/
**/.eos.lock
eos/eos_local_streams.yaml
```

#### 2. Workflow essentiel du jour 1 (une fois installé)

Vous ne pilotez pas EOS en tapant des commandes de cartes bas niveau à la main — vos agents de code exécutent `claim`, `release`, `comment` et `validate` automatiquement dès que `eos/EOS_AGENT_RULES.md` est relié à votre outil (`AGENTS.md`, `CLAUDE.md` ou `.cursor/rules/eos.mdc`) :

1. **Adoptez un dépôt existant — ou planifiez un nouveau projet avec votre agent :**
   - **Code base existante :** Collez **[instructions/ADOPT_EXISTING_REPO_PROMPT.md](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md)** dans votre agent de code afin qu'il lise vos PRD, votre feuille de route et votre code existants et organise le travail actif en epics EOS sans renommer vos documents existants ([Manuel d'adoption d'un dépôt existant](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md)).
   - **Nouveau projet :** Décrivez à votre agent ce que vous construisez et faites-lui rédiger votre premier epic, vos specs et vos cartes de travail — en invoquant un **Crucible** (revue parallèle par des spécialistes sécurité/architecture/UX) ou le plan intégré `hardened-epic` d'EOS dès qu'une conception présente des enjeux élevés ([Manuel des bonnes pratiques et Crucibles](../../docs/handbooks/EOS_BEST_PRACTICES_HANDBOOK.md)).
2. **Ouvrez le tableau de bord en direct :** Lancez le tableau de bord local en écriture (ou le mode Portfolio multi-dépôts via `~/.eos/bin/eos` après avoir exécuté `scripts/install_global.py`) pour inspecter la carte Métro, prioriser votre file Kanban par glisser-déposer et approuver les décisions ouvertes :

```sh
# Tableau de bord pour un seul dépôt (boucle locale 127.0.0.1 uniquement)
python3 eos/epic.py site serve --writable --port 8765

# Tableau de bord Portfolio multi-dépôts (nécessite scripts/install_global.py)
~/.eos/bin/eos site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765
```

3. **Démarrez votre agent de code ou des agents en parallèle :** Demandez à votre agent de code — ou lancez une tâche multi-agents parallèle (comme des sous-agents Claude Code / Codex / Cursor, Antigravity `/swarm` ou un Metaswarm multi-IDE) — de prendre le travail prêt depuis `specs/EOS_HOME.md`. EOS gère automatiquement en arrière-plan les verrous atomiques de cartes, les périmètres de fichiers déclarés, les décisions en ajout seul, les preuves liées par empreinte et la validation stricte.

> Vous voulez voir les commandes CLI exactes que vos agents exécutent en coulisses — ou lancer vous-même des contrôles avancés, commandes pause/reprise, analyses de sécurité et commandes de modules ? Rendez-vous à l'**[Aide-mémoire CLI](#aide-mémoire-cli)**.

### Essayer EOS directement dans ce dépôt (Projet de démonstration)

Envie de tester l'outil avant de toucher à votre propre dépôt ? Exécutez la suite de tests et explorez le **Demo Project** synthétique de 16 epics directement depuis votre copie locale d'EOS :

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

EOS préserve la configuration de votre dépôt, vos pieds de page personnalisés et votre `AGENTS.md`, bloque les mises à niveau dangereuses en présence de prises en charge actives et exécute automatiquement le **Post-Upgrade Doctor** en lecture seule pour signaler toute dérive ([Guide d'installation](../../docs/INSTALLATION.md)) :

```sh
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --upgrade
python3 /path/to/eos/scripts/install_global.py --upgrade --upgrade-plugins
```

### Plugins officiels d'IDE vs installation par dépôt (zéro conflit)

EOS repose sur trois couches distinctes et non chevauchantes — installer le plugin IDE et mettre à jour directement depuis le dépôt **n'entre donc jamais en conflit** :

| Couche | Emplacement | Ce qu'elle vous apporte | Comment mettre à jour |
| :--- | :--- | :--- | :--- |
| **1. Runtime par dépôt** | `<repo>/eos/` | CLI locale au dépôt, règles (`eos/EOS_AGENT_RULES.md`), modèles, plans et tableau de bord local | `scripts/install.py --destination <repo> --upgrade` |
| **2. CLI globale de confiance** | `~/.eos/trusted/` & `~/.eos/bin/eos` | Tableau de bord Portfolio multi-dépôts, vérification zéro-confiance des dépôts externes et binaire serveur MCP en direct | `scripts/install_global.py --upgrade` |
| **3. Plugin officiel d'IDE** *(optionnel, recommandé)* | `~/.gemini/config/plugins/eos/` (ou `~/.claude/`, `~/.cursor/`, `~/.codex/`, `~/.config/opencode/`, `~/.cline/`, `~/.roo/`, `~/.config/zed/`, `~/.config/goose/`, `~/.config/amp/`) | Enregistre automatiquement le serveur **Chief of Staff MCP** de `41`/`43` outils dans chaque espace de travail, installe les **13 commandes slash natives `/eos*`** + la **skill `eos-workflow`** à la demande (zéro surcharge de contexte permanent) et ajoute une règle pointeur de 8 lignes | `scripts/install_plugin.py --target all --upgrade` *(ou ajoutez `--upgrade-plugins` à `install_global.py`)* |

- **Pourquoi installer le plugin si vous installez déjà EOS par dépôt ?** L'installation par dépôt fournit aux agents les fichiers locaux `eos/` dans ce projet ; le plugin branche automatiquement `~/.eos/bin/eos mcp serve --profile cos` dans **Antigravity, Claude Code, Cursor (Grok Build), Codex, OpenCode, Cline, Roo Code ou Hermes** sur *tous* vos dépôts, pousse automatiquement les directives non lues du tableau Antigravity avant chaque tour et charge les check-lists EOS détaillées à la demande plutôt que de consommer votre budget global de règles permanentes.
- **Prise en charge des marketplaces et registres sur 6 écosystèmes :** Aux côtés de l'installateur local (`scripts/install_plugin.py`), EOS fournit des manifestes natifs pour **Antigravity**, **Claude Code** (`/plugin marketplace add novaspivack/eos`), **Cursor / Grok Build** ([.cursor-plugin/plugin.json](../../.cursor-plugin/plugin.json)), **OpenAI Codex / `skills.sh`** (`npx skills add novaspivack/eos`), **Nous Research Hermes** ([plugins/hermes-eos/README.md](../../plugins/hermes-eos/README.md)) et le **Registre Officiel MCP** ([server.json](../../server.json)).
- **Que se passe-t-il si vous mettez à jour la CLI du dépôt ou la CLI globale avant d'actualiser le plugin ?** Rien ne casse — la configuration MCP du plugin exécute `~/.eos/bin/eos` en direct et sa règle pointeur de 8 lignes renvoie directement vers le fichier `eos/EOS_AGENT_RULES.md` propre à chaque dépôt. Seule la copie optionnelle de la skill `eos-workflow` peut prendre du retard, et **`DOC-10`** dans `epic.py doctor` (ainsi que `install_global.py --upgrade`) vous alerte automatiquement sur les IDE installés lorsqu'une actualisation est disponible ([Manuel des plugins IDE et de la passerelle GitHub](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)).

```sh
# 1. Installer la CLI globale de confiance (~/.eos/bin/eos) une seule fois
python3 /path/to/eos/scripts/install_global.py

# 2. Installer le plugin IDE pour votre outil (antigravity | claude | cursor | codex)
python3 /path/to/eos/scripts/install_plugin.py --target antigravity

# 3. Plus tard, actualiser en une commande tous les plugins IDE déjà installés (ne touche jamais aux IDE non utilisés)
python3 /path/to/eos/scripts/install_plugin.py --target all --upgrade
```

### Choisissez votre workflow (7 guides de démarrage rapide)

Les commandes complètes prêtes à copier-coller se trouvent dans **[QUICKSTART.fr.md](QUICKSTART.fr.md)** et dans les **[37 manuels opérationnels](../../docs/handbooks/README.md)** :

1. **Développement solo :** Pilotez un agent de code avec specs persistantes, cartes atomiques, preuves liées par empreinte et tableau de bord local en direct ([Guide utilisateur](../../docs/USER_GUIDE.md)).
2. **Essaim multi-IDE local :** Faites travailler Antigravity `/swarm`, Claude Code, Codex et Cursor ensemble sur le même dépôt sans collision de fichiers ([Manuel Metaswarm local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
3. **Essaim d'équipe communautaire et portail public :** Invitez des coéquipiers ou contributeurs externes avec vérification zéro-confiance, exécution en bac à sable et widgets d'avancement publics intégrables ([Manuel du portail d'essaim communautaire](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)).
4. **Essaim de preuves Lean 4 :** Coordonnez des agents en parallèle prouvant des théorèmes sur des définitions verrouillées et des fichiers feuilles disjoints avec vérification automatique des axiomes ([Manuel des essaims de preuves Lean 4](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)).
5. **AutoResearch / cliquet d'évaluation :** Exécutez des boucles autonomes de benchmark ou d'optimisation avec scripts d'évaluation verrouillés et classement en ajout seul ([Manuel Expériences et AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).
6. **Orchestrateur Maître / Chef de cabinet :** Connectez un assistant exécutif permanent (OpenClaw, Claude Desktop, Antigravity, Cursor, VS Code) via MCP natif pour superviser, trier et piloter plusieurs dépôts ([Manuel Chef de cabinet MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Manuel Orchestrateur Maître](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).
7. **Demo Project et Collision Lab :** Explorez le **Demo Project** de 16 epics fourni ou mettez à l'épreuve la coordination multi-IDE en direct dans un **Collision Lab** jetable en 30 secondes ([Manuel Demo et Collision Lab](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)).

[↑ Haut de page](#table-des-matières)

---

## Vocabulaire de base et modèle opérationnel

EOS s'appuie sur un petit vocabulaire partagé entre humains et agents (voir **[docs/VOCABULARY.md](../../docs/VOCABULARY.md)** pour le dictionnaire complet et le guide de formulation de prompts) :

- **Epic :** Une initiative cohérente, vague de fonctionnalités ou piste de recherche dotée de sa propre charte, de son graphe de dépendances et de son journal de décisions en ajout seul.
- **Spec :** La vérité de conception (*quoi* construire ou vérifier). Les specs restent épurées et ne dupliquent jamais de cases à cocher d'état en direct.
- **Carte :** La source unique de vérité pour l'état en direct — statut, dépendances, verrou d'agent actif, périmètre de fichiers déclaré, historique, commentaires et preuves liées par empreinte.
- **Flux (Stream) :** Toute file nommée de cartes affichée dans le tableau de bord — epics d'ingénierie, bugs, idées différées, listes de veille, notes de recherche ou pistes privées CRM/ops ignorées par Git.
- **Swarm (Essaim) :** Un coordinateur et ses sous-agents s'exécutant dans une même session de chat sur une seule machine.
- **Metaswarm :** Un essaim d'essaims couvrant plusieurs chats, outils de code, postes de coéquipiers ou conteneurs workers cloud — tous coordonnés via un seul état EOS partagé.
- **« Mettre en carte » (« Card it ») :** Transformer toute idée, bug, décision ou suivi en une carte durable afin que rien ne se perde dans l'historique d'un chat.
- **Pratiques de rigueur nommées :** Invoquez des workflows structurés à la demande — **Crucibles** (revues parallèles par spécialistes), audits **Cold-Eye & Align**, **chasses aux bugs inter-coutures (Cross-Seam Bug Hunts)** et **durcissement architectural (Architectural Hardening)** ([Manuel des bonnes pratiques](../../docs/handbooks/EOS_BEST_PRACTICES_HANDBOOK.md)).

### Ce qui distingue EOS

| Capacité | Pourquoi c'est important | Pour aller plus loin |
| :--- | :--- | :--- |
| **Zéro base de données, zéro enfermement** | Pur Python 3.10+ stdlib + `PyYAML`. Tout vit dans de simples fichiers Git juste à côté de votre code. | [Architecture](../../docs/ARCHITECTURE.md) |
| **Indépendant des modèles, zéro taxe API** | Le cœur d'EOS n'appelle jamais de LLM et n'exige aucune clé API — vos agents de code existants opèrent directement sur les fichiers EOS. | [FAQ](../../docs/FAQ.md) |
| **Metaswarms multi-IDE et multi-appareils en direct** | Des chats séparés, différents outils IA et les machines de vos coéquipiers se coordonnent en direct via des verrous atomiques, des périmètres de fichiers et un tableau synchronisé par Git — sans backend cloud. | [Metaswarm local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) |
| **Sécurité zéro-confiance et bac à sable pour les nouveaux arrivants** | Zéro friction sur votre propre dépôt solo ; lorsque vous rejoignez le dépôt d'un tiers, EOS détecte les pièges cachés, impose l'isolation en conteneur et plafonne votre dépense quotidienne en calcul/tokens. | [Modèle de sécurité](../../SECURITY.md) |
| **Serveur MCP natif et Orchestrateur Maître** | Connectez Claude Desktop, OpenClaw, Antigravity, Cursor, Codex ou VS Code en tant que Chef de cabinet sur un ou plusieurs dépôts — avec des profils d'outils à moindre privilège et des garde-fous réservés à l'humain. | [Chef de cabinet MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) |
| **Immutabilité des cartes prises en charge et résistance aux crashs** | Les cartes activement prises en charge se verrouillent en vol afin que ni les humains ni les agents parallèles ne puissent écraser un travail en cours, avec écritures atomiques et sûreté de verrou unique. | [Guide utilisateur](../../docs/USER_GUIDE.md) |
| **Tableau de bord visuel et carte d'avancement en direct** | Tableau de bord local en fichier unique sans CDN, doté d'un plan Métro interactif, d'une grille de complétion, d'une frise Gantt, d'un tableau Kanban, d'un graphe de connaissances, de la santé des règles et d'un sélecteur Portfolio multi-dépôts. | [Visite du tableau de bord](#visite-du-tableau-de-bord-et-démonstration-interactive-en-direct) |
| **Garde-fous formellement vérifiés** | Les règles critiques de concurrence et de sécurité sont vérifiées mécaniquement par TLA+, Lean 4, cliquets AST rapides et simulations de chaos multi-processus — sans aucune dépendance d'exécution supplémentaire. | [Vérification formelle](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) |

[↑ Haut de page](#table-des-matières)

---

## Metaswarms, multi-IDE et sécurité multi-utilisateurs

Parce qu'EOS repose sur de simples fichiers Git, vous pouvez exécuter **Antigravity, Claude Code, Codex et Grok Build (anciennement Cursor)** sur le même dépôt en même temps — dans des chats distincts d'une même application, entre différents IDE sur un même portable, ou entre les machines de vos coéquipiers et des nœuds workers cloud.

```sh
# 1. Réserver atomiquement un numéro d'epic ou un chemin de fichier pas encore créé
python eos/epic.py board reserve epic --agent antigravity-1 --role coordinator --note "Next telemetry epic"
python eos/epic.py board reserve path src/telemetry/ring_buffer.py --agent antigravity-1 --note "Ring buffer"

# 2. Prendre en charge des cartes atomiquement avec des périmètres de fichiers déclarés
python eos/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_001_APP --owns-paths src/a.py --branch feat/s1-01
python eos/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP --owns-paths src/b.py --branch feat/s1-02

# 3. Se coordonner entre chats ou IDE avec des messages en fil de discussion
python eos/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-01 --message "Freeze OTLP v2.1 payload?"
python eos/epic.py board post --from claude-code-1 --to @antigravity-1 --kind answer --reply-to MSG-... --message "Yes — frozen on feat/s1-02."
python eos/epic.py board read --for antigravity-1 --unread --kind answer

# 4. Synchroniser présence et messages entre ordinateurs sans toucher à main
python eos/epic.py board sync

# 5. Libérer proprement une fois terminé
python eos/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP
```

### Comment la coordination parallèle reste sûre

- **Mode solo discret, visibilité multi-agents instantanée :** Les exécutions à un seul agent restent totalement silencieuses ; dès qu'au moins deux sessions ou essaims sont actifs, EOS affiche automatiquement la présence en direct, les réservations et les messages en fil ([Manuel Metaswarm local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
- **Protection stricte des périmètres de fichiers :** Les agents déclarent les fichiers qu'ils possèdent lors de la prise en charge d'une carte, de sorte que les prises en charge concurrentes sur un même fichier sont refusées en amont avant tout conflit de fusion.
- **Discipline de file et cloisonnement des verrous obsolètes :** Les agents ne peuvent pas doubler des travaux plus prioritaires ni des directives approuvées du propriétaire, et les sessions évincées ne peuvent pas écraser accidentellement une prise en charge plus récente.
- **Sécurité du forking de conversation et reprise après crash :** Le cloisonnement mécanique des sessions (`ForkedSessionError`) empêche les chats IDE ou CLI forkés d'entrer en collision avec la carte active de la conversation parente ou de la libérer ([Manuel Metaswarm local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md#conversation-forking-safety-fork--forkedsessionerror)). Cliquez une fois sur **Pause** pour stopper tous les essaims actifs entre chats et portables jusqu'à votre reprise ; si un ordinateur se met en veille, qu'un agent plante en cours de tâche ou qu'une session reste coincée dans une boucle d'échec de réessai d'outils (`reclaim.retry_loop_threshold`), EOS inspecte 4 signaux de vivacité — incluant la fin bornée des transcriptions JSONL locales — et récupère les verrous bloqués sans danger ([Runbook incident et récupération](../../docs/handbooks/INCIDENT_AND_RECOVERY_RUNBOOK.md)).
- **Pilotage direct d'essaim en cours et Program Orchestrator :** Acheminez des directives en plein vol directement vers l'essaim actif d'un epic (`epic.py board post --to-epic`), réveillez les superviseurs à chaque nouveau message avec zéro token LLM (`epic.py board watch --wake-on-message`), et synchronisez les mises à jour entre le chat et le tableau de bord via le Program Orchestrator interactif optionnel ([Manuel Program Orchestrator](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md)).
- **Listes d'autorisation terminal sûres et accès Grok Bot :** Configurez des préréglages éprouvés Allow/Deny pour Antigravity, Claude Code, Codex CLI, Cursor / Grok Build et Windsurf — ou connectez Grok Bot en lecture seule à votre tableau EOS en direct — dans le [Guide des permissions des agents](../../docs/AGENT_PERMISSIONS.md).
- **Testez-le en 30 secondes :** Générez un dépôt jetable de test de charge multi-IDE dans [examples/collision-lab/README.md](../../examples/collision-lab/README.md).

### Équipes multi-utilisateurs et souveraineté locale

- **Vous gardez toujours le contrôle de votre machine :** Les politiques locales, approbations et limites matérielles résident hors de Git sur votre propre disque — aucun coéquipier distant ni agent pair ne peut contourner vos règles locales de sécurité ([Modèle de sécurité](../../SECURITY.md)).
- **Cloisonnement anti-injection de prompt et consentement explicite par carte :** Les cartes et messages rédigés par des pairs sont nettoyés des séquences cachées de terminal/Unicode, explicitement balisés comme données non fiables, et exigent votre approbation locale avant exécution en mode multi-utilisateurs.
- **Plafonds matériels et budgétaires contrôlés par l'utilisateur :** Chaque contributeur décide de la part de CPU, RAM, disque, GPU ou de budget quotidien en tokens/dollars qu'il souhaite allouer à un Metaswarm partagé — directement depuis le tableau de bord ou la CLI ([Manuel d'administration multi-utilisateurs](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)).
- **Gouvernance d'équipe sans serveur :** Gérez les rôles, les invitations à usage unique de 10 minutes, les références Git par utilisateur signées par SSH, les files de modération et la révocation des membres sans aucun serveur central.

### Chaîne logistique zéro-confiance et bac à sable pour nouveaux arrivants

Les dépôts solo et le Chef d'équipe sur son propre dépôt fonctionnent sans aucune friction supplémentaire. Lorsque vous rejoignez un Metaswarm externe ou partagé, EOS protège automatiquement votre machine hôte, vos secrets et votre budget de tokens :

```sh
# 1. Installer une fois la CLI globale de confiance hors dépôt depuis l'officiel novaspivack/eos
python3 scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# 2. Vérifier tout dépôt externe AVANT de l'ouvrir dans un IDE IA ou de rejoindre son Metaswarm
~/.eos/bin/eos verify-repo --strict --repo /path/to/external-repo

# 3. Rejoindre via l'invitation du Leader (active des plafonds prudents + bac à sable conteneur) et travailler isolé
~/.eos/bin/eos team join "eos-invite://v1/..." --repo /path/to/external-repo
~/.eos/bin/eos sandbox init-devcontainer --repo /path/to/external-repo
~/.eos/bin/eos sandbox shell --repo /path/to/external-repo

# 4. Vérifier la consommation glissante sur 24h et les budgets
~/.eos/bin/eos usage show --repo /path/to/external-repo
```

- **N'exécutez jamais de code issu d'un dépôt non fiable :** Exécutez `~/.eos/bin/eos` depuis votre installation globale en lecture seule afin qu'EOS vérifie les empreintes du manifeste du dépôt et analyse les hooks Git, tâches IDE, DevContainers, configurations MCP et fichiers de règles à la recherche de pièges cachés avant ouverture ([Modèle de sécurité](../../SECURITY.md)).
- **Isolation en conteneur activée par défaut pour les nouveaux arrivants :** Les tâches des collaborateurs s'exécutent dans des bacs à sable Docker/DevContainer durcis et limités en ressources (avec détection native pour Cognition Devin, OpenHands, Cursor Cloud Agents, Codex Cloud, GitHub Codespaces et pods GPU cloud) sauf dérogation explicite d'un humain ([Manuel Workers cloud et bac à sable](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [Exemples de bac à sable](../../examples/zero-trust-sandbox/README.md)).
- **Protection intégrée contre le parasitisme et budgets par carte :** Appliquez des plafonds glissants sur 24 heures portant sur le nombre d'agents simultanés, de cartes, de tokens et de dépenses en dollars, complétés par des budgets par carte pour qu'un essaim partagé ne puisse jamais épuiser votre compte à votre insu.

[↑ Haut de page](#table-des-matières)

---

## Serveur MCP natif, Orchestrateur Maître et passerelles d'alertes

EOS embarque un **serveur Model Context Protocol (MCP) sans dépendance** (`eos mcp serve`) couplé à un **Orchestrateur Maître de Metaswarm** optionnel. Connectez n'importe quel assistant ou hub d'agents compatible MCP — **OpenClaw**, **Claude Desktop / Cowork**, **Antigravity**, **Claude Code**, **OpenAI Codex**, **Gemini CLI**, **Grok Build (Cursor)**, **OpenCode**, **Cline**, **Roo Code**, **VS Code / GitHub Copilot**, **Windsurf**, **Zed**, **Goose**, **Amp** ou des frameworks personnalisés (**LangGraph**, **CrewAI**, **PydanticAI**, **Repomix**, **DeepWiki**, **Agent Beacon**, **Factory**, **Jules**, **Alook/Discord**, **The Harness / Ghost Bot**) — comme **Chef de cabinet (CoS)** sur un ou plusieurs dépôts, sans Node ni SDK tiers requis. Les `43` outils déclarent des contrats typés `effect_class` et `outcome_state` à 5 états.

- **Alertes temps réel sur bureau, webhook et mobile :** Activez **`🔔 Alerts`** dans l'en-tête du tableau de bord pour recevoir des notifications de bureau dans le navigateur, configurez des webhooks sortants locaux signés (`epic.py notify`) pour Zapier/IFTTT/n8n/Make/Slack/Discord/PagerDuty, ou associez les relais Telegram/WhatsApp/Slack/Discord d'OpenClaw à EOS MCP pour des approbations mobiles bidirectionnelles ([Manuel des webhooks et passerelles d'automatisation](../../docs/handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md) · [Manuel Chef de cabinet MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)).

### Clients MCP et orchestrateurs pris en charge

| Catégorie | Clients et hubs compatibles | Préréglage / cible de config |
| :--- | :--- | :--- |
| **Hubs Chef de cabinet permanents** | **OpenClaw** *(pilotez EOS 24/7 via Telegram, WhatsApp, Slack, Discord ou interface web)* | `--client openclaw` → `~/.openclaw/openclaw.json` (`mcp.servers`) |
| **Assistants exécutifs de bureau** | **Claude Desktop / Claude Cowork**, **Antigravity** *(chat ops + `/schedule`)* | `--client claude` ou `--client antigravity` (`mcpServers`) |
| **IDE et CLI de code agentique** | **Claude Code**, **Cognition Devin** *(Cloud/Desktop/CLI/Outposts)*, **Gemini CLI**, **Grok Build (Cursor)**, **OpenCode**, **Cline**, **Roo Code**, **Windsurf**, **Zed**, **Goose**, **Amp**, **VS Code / GitHub Copilot**, **OpenAI Codex** | `--client claude\|devin\|gemini-cli\|cursor\|opencode\|cline\|roo\|windsurf\|zed\|goose\|amp\|vscode` (`15` préréglages ; `servers` pour VS Code ; `[mcp_servers.eos]` dans `~/.codex/config.toml` pour Codex) |
| **Frameworks d'agents personnalisés** | **LangGraph**, **CrewAI**, **PydanticAI**, **SDK Agents OpenAI / Anthropic**, orchestrateurs internes | `--client generic` (`stdio` JSON-RPC 2.0 local standard) |

> [!TIP]
> **Plan de contrôle Chef de cabinet multi-dépôts :** Enregistrez plusieurs entrées MCP nommées dans le même client (p. ex. `eos-app`, `eos-api`, `eos-research`) pour qu'un seul assistant exécutif suive l'avancement, signale des bugs et coordonne les essaims sur l'ensemble de votre portefeuille depuis une unique conversation.

### Ce que votre Chef de cabinet et l'Orchestrateur Maître peuvent faire

- **Conscience situationnelle instantanée :** Consultez en un appel l'avancement en direct des epics, les blocages, les sessions actives, l'état de confiance et les dépenses sur tous les dépôts.
- **« Mettre en carte » depuis n'importe quel chat :** Déclarez bugs, suivis, idées ou nouvelles cartes de travail sans jamais toucher au YAML brut.
- **Piloter les essaims en toute sécurité :** Déposez des directives dans la boîte du propriétaire (Owner Inbox), écrivez aux coordinateurs actifs ou mettez en pause / reprenez l'ensemble du Metaswarm sans corrompre les verrous.
- **Orchestrateur Maître en boucle externe :** Activez-le en option (`solo`) ou automatiquement (`multi_user`) pour des plafonds hiérarchiques de politique, des arbres d'escalade récursifs aboutissant toujours au propriétaire humain, l'arbitrage automatisé de conflits et des audits Skeptic QA ([Manuel Orchestrateur Maître](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).

### Configuration client en 1 commande

```sh
# JSON mcpServers standard (Claude Desktop, Antigravity, Claude Code, Cursor, Windsurf, generic)
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos

# Cognition Devin, OpenCode, Cline, Roo Code, Zed, Goose ou Amp
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client devin
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client opencode
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client cline
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client roo
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client zed
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client goose
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client amp

# OpenClaw (~/.openclaw/openclaw.json -> mcp.servers avec transport: "stdio")
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client openclaw

# VS Code / GitHub Copilot (mcp.json utilisateur -> servers avec type: "stdio")
~/.eos/bin/eos mcp config --repo /path/to/repo --profile cos --client vscode
```

Collez le bloc généré dans la configuration utilisateur de votre client MCP :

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

### Profils à moindre privilège et frontières de sécurité

Chaque appel d'outil MCP passe par une porte de profil vérifiée sous Lean 4 ([Manuel Chef de cabinet MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)) :

| Profil | Niveaux d'outils autorisés | Rôle prévu |
| :--- | :--- | :--- |
| **`readonly`** | `read` (`eos_overview`, `eos_ready`, `eos_card_read`, `eos_search`, `eos_board_snapshot`, `eos_verify_repo`, `eos_trust_status`, `eos_usage_show`, `eos_validate`, `eos_check_rules`, `eos_sentinel_check`, `eos_orchestrator_tick`, `eos_ops_due`, `eos_notify_status`, `eos_get_card_dirty_diff`, `eos_check_pr_proof`, `eos_list_worktrees`, `eos_worktree_status`, `eos_finops_leaderboard`, `eos_recall_related`, `eos_autopilot_status`, `eos_kill_switch_status`, `eos_skills_list`) plus `8` ressources `eos://` filtrées par confidentialité | Tableaux de bord d'état, mémoire hybride, statut pilote automatique/kill-switch/skills, préparation des preuves PR, inspection des worktrees liés, classement FinOps, inspection des diffs de worktrees sales, état des webhooks, chiens de garde règles/sentinelles/orchestrateur et audits en lecture seule (`23` outils) |
| **`inbox_only`** | `inbox_write` (`eos_intake_add` ; zéro outil de lecture, zéro accès `eos://`) | Passerelles d'ingestion blind write-only (Cloudflare Email Worker, relais mobiles, webhooks sans accès au dépôt ; `1` outil) |
| **`cos`** *(par défaut)* | `read` + `cos_write` (`eos_new_card`, `eos_bug`, `eos_comment`, `eos_inbox_add`, `eos_inbox_ack`, `eos_intake_add`, `eos_board_post`, `eos_pause`, `eos_resume`, `eos_checkpoint`, `eos_usage_record`, `eos_sentinel_set`, `eos_adjudicate_conflict`, `eos_skeptic_audit`, `eos_promote_card`, `eos_worktree_gc`, `eos_rewind_card`, `eos_reflex_eval`) | Orchestration Chef de cabinet — création de cartes, ingestion blind/triage, promotion atomique de backlog, évaluation réactive des réflexes, GC de worktrees, retour arrière avec archivage avant réinitialisation, directives en boîte de réception, messages sur le tableau, pause/reprise, sentinelles, arbitrage de conflits et Skeptic QA (`41` outils) |
| **`full`** | `read` + `cos_write` + `execution_claim` (`eos_claim`, `eos_release`) | Agents d'exécution au sein d'un espace de travail autorisé (`43` outils ; tous les garde-fous de sécurité et de quota restent appliqués) |

- **Enregistrement côté utilisateur uniquement :** Enregistrez toujours EOS MCP dans votre configuration client personnelle pointant vers `~/.eos/bin/eos` — n'exécutez jamais automatiquement un `.mcp.json` provenant d'un dépôt non fiable.
- **Les contournements réservés à l'humain restent inaccessibles :** Les sorties de bac à sable, dérogations de quota, approbations de cartes dangereuses et exclusions de membres d'équipe ne sont jamais exposés via MCP, et l'ensemble du cloisonnement anti-injection de prompt comme les contrôles de prise en charge demeurent strictement appliqués.

[↑ Haut de page](#table-des-matières)

---

## Visite du tableau de bord et démonstration interactive en direct

*Toutes les captures d'écran ci-dessous proviennent du **Demo Project** synthétique fourni (`examples/showcase-demo/` — 16 epics, 152 cartes, 38 décisions et 353 nœuds du graphe de connaissances reliés par 947 arêtes). Rien dans `examples/` n'est jamais copié dans votre dépôt.*

- **Localisation en 14 langues et RTL complet :** Basculez le tableau de bord entre anglais, espagnol, français, allemand, portugais, japonais, chinois simplifié et traditionnel, arabe (RTL), coréen, hindi, italien, néerlandais et hébreu (RTL) depuis **Paramètres (Settings)** sur les builds en écriture, en lecture seule et statiques hors ligne — y compris pour les widgets publics `<eos-progress-map>` localisés.
- **Onglets détachables multi-écrans et réancrage :** Cliquez sur **`↗ Pop Out`** à côté de **Tout replier (Collapse All)** pour détacher n'importe quel onglet actif (y compris **Modules**) dans sa propre fenêtre compacte avec **`↙ Dock Back`** et synchronisation en direct entre fenêtres pour les thèmes, langues et mises à jour de cartes ou du tableau.

Lancez la démonstration interactive complète en local avec une seule commande (voir **[Manuel Demo Project et Collision Lab](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)**) :

```sh
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

*(Ajoutez `--writable` pour essayer le plan de contrôle humain, le réordonnancement Kanban par glisser-déposer et les actions en direct sur les cartes.)*

### Vue d'ensemble et carte d'avancement en direct à 3 modes
![EOS Dashboard Overview — Dark Mode](../../docs/images/dashboard-overview.png)

<details>
<summary>Aperçu de la Vue d'ensemble en mode clair, Grille de complétion, Frise Gantt, fenêtre d'intégration en 1 clic et Widget autonome</summary>

![EOS Dashboard Overview — Light Mode](../../docs/images/dashboard-overview-light.png)
![EOS Dashboard Progress Map — Completion Grid](../../docs/images/dashboard-progress-grid.png)
![EOS Dashboard Progress Map — Gantt Timeline](../../docs/images/dashboard-progress-gantt.png)
![EOS Dashboard 1-Click Embed Dialog](../../docs/images/dashboard-embed-dialog.png)
![EOS Standalone Embed Widget](../../docs/images/dashboard-embed-standalone.png)

</details>

### Sélecteur Portfolio multi-dépôts et menu dynamique `Modules ▾`
<details>
<summary>Aperçu du tiroir Portfolio multi-dépôts et du menu déroulant Modules</summary>

![EOS Dashboard Multi-Repo Portfolio](../../docs/images/dashboard-portfolio.png)
![EOS Dashboard Modules Dropdown](../../docs/images/dashboard-modules-dropdown.png)

</details>

### Tableau Kanban et actions universelles sur les cartes
![EOS Dashboard Kanban](../../docs/images/dashboard-kanban.png)

<details>
<summary>Aperçu du tiroir de détail universel d'une carte (Message @agent, Discuter sur le tableau, Commentaires et Libération forcée)</summary>

![EOS Dashboard Card Detail Drawer](../../docs/images/dashboard-card-actions.png)

</details>

### Lecteur d'Epics et de Specs
![EOS Dashboard Epics and Specs](../../docs/images/dashboard-epics.png)

### Graphes — DAG des dépendances
![EOS Dashboard Dependency Graph — Latest Epic](../../docs/images/dashboard-dag-latest.png)

![EOS Dashboard Dependency Graph — All Epics Cluster Atlas](../../docs/images/dashboard-dag.png)

### Graphes — Graphe de connaissances et recherche universelle (353 nœuds · 947 arêtes)
![EOS Dashboard Knowledge Graph](../../docs/images/dashboard-knowledge.png)

### Audit et règles — Décisions, audit des preuves et santé des règles à 4 couches
![EOS Dashboard Decisions and Audit — Dark Mode](../../docs/images/dashboard-audit.png)

<details>
<summary>Aperçu de Décisions et Audit en mode clair</summary>

![EOS Dashboard Decisions and Audit — Light Mode](../../docs/images/dashboard-audit-light.png)

</details>

### Frise chronologique
![EOS Dashboard Chronology Timeline](../../docs/images/dashboard-chronology.png)

### Tableau et essaims — Présence en direct, sentinelles, Orchestrateur Maître et boîte de réception
![EOS Dashboard Board and Swarms](../../docs/images/dashboard-board.png)

### Boîte de réception humaine et plateau de lecture des messages
![EOS Dashboard Human Inbox Reader Tray](../../docs/images/dashboard-inbox-tray.png)

### Gouvernance d'équipe, confiance de la chaîne logistique et plafonds matériel/budget
Depuis **Identité et gouvernance d'équipe**, le Chef d'équipe peut émettre des liens d'invitation à usage unique valables 10 minutes, approuver les nouveaux arrivants, gérer les politiques de messagerie et de récupération des blocages, et inspecter en direct l'état de confiance de la chaîne logistique. Chaque collaborateur peut également plafonner en un clic ses propres limites locales de CPU, RAM, GPU ainsi que ses budgets quotidiens et par carte en tokens et en dollars ([Manuel d'administration multi-utilisateurs](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)).

![EOS Dashboard Identity and Team Governance](../../docs/images/dashboard-governance.png)

<details>
<summary>Aperçu des limites de capacité locale de l'appareil et des quotas de contribution</summary>

![EOS Dashboard Local Device Capacity](../../docs/images/dashboard-device-capacity.png)

</details>

### Paramètres et modèles du chat du tableau de bord
Utilisez le mode local hors ligne intégré à `$0` d'EOS, ou connectez Ollama, LM Studio (avec détection de modèles en 1 clic), OpenRouter, OpenAI, Anthropic ou Gemini via des noms de variables d'environnement — jamais avec des clés API en clair ([Guide utilisateur](../../docs/USER_GUIDE.md)).

![EOS Dashboard Settings and Model Configuration](../../docs/images/dashboard-settings.png)

<details>
<summary>Aperçu du menu d'export zéro-CDN (capture PNG, JSON, Markdown et PDF)</summary>

![EOS Dashboard Export Menu](../../docs/images/dashboard-export-menu.png)

</details>

<details>
<summary>Voir une véritable négociation Metaswarm à 2 essaims sans consigne préalable (deux chats Antigravity /swarm collaborant en direct)</summary>

Deux sessions Antigravity `/swarm` indépendantes (`S4-01` et `S4-02`) lancées sans aucune mention du tableau de messages dans l'un ou l'autre prompt — toutes deux se sont découvertes via `AGENTS.md`, ont verrouillé leurs périmètres de fichiers, ont négocié leur contrat partagé en 5 messages en fil, ont réussi 107/107 tests combinés et ont posé leurs commits séquentiels proprement :

![Live 2-Swarm Metaswarm Negotiation on EOS Board](../../docs/images/metaswarm-live-negotiation.jpg)

</details>

### Palette de commandes instantanée `⌘K` / `Ctrl+K`
![EOS Dashboard Command Palette](../../docs/images/dashboard-cmd-palette.png)

[↑ Haut de page](#table-des-matières)

---

## Vérification formelle et garde-fous d'ingénierie

**Les copies `eos/` installées dans les projets consommateurs restent strictement sans dépendance (Python 3.10+ stdlib + `PyYAML` uniquement).** Au sein du dépôt source d'EOS, chaque verrou critique, protocole de concurrence et barrière de sécurité est vérifié mécaniquement sur quatre couches en CI ([.github/workflows/formal.yml](../../.github/workflows/formal.yml) · [Manuel de vérification formelle](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md)) :

- **Modèles de concurrence TLA+ (`formal/tla/`) :** Sept modèles TLC exhaustifs vérifient le verrouillage sans interblocage, l'immutabilité des prises en charge, la dominance causale pause/reprise, la révocation d'invitations, l'isolation CSRF inter-dépôts, la sûreté d'époque pré-prise en charge pour worktree/rewind, la sûreté contre les courses de verrous périmés et l'annulation immédiate du pilote automatique via kill-switch — chacun apparié à un contre-exemple `_Buggy` volontairement défectueux prouvant que les vérifications détectent de vrais bugs (`2,978,644` états Fixed validés + `7` Buggy attrapés).
- **Preuves de matrices de décision Lean 4 (`formal/lean/`) :** Les tables Python de sécurité et d'autorisation en production sont exportées automatiquement vers 41 modules Lean 4 comptant **297 théorèmes publics vérifiés par machine via `decide`** (`325` théorèmes publics, `359` théorèmes au total, `0 sorry`, `0 axiom`, zéro Mathlib) et contrôlés contre toute dérive à chaque PR.
- **Cliquets statiques AST et d'hygiène sécuritaire (`scripts/check_eos_invariants.py`) :** Des vérifications en moins d'une seconde imposent la pureté stdlib+PyYAML, l'isolation stricte des modules, la liste blanche `spec_from_file_location`, l'interdiction des API dangereuses, l'absence d'imbrication `epic_lock`+`board_lock`, les barrières de sécurité obligatoires sur toute route HTTP `POST`, le cliquet d'ouverture de webhooks sûrs contre le SSRF, la pureté sans réseau de `modules/github_bridge/`, `modules/trackers/`, `modules/autopilot/` et des modules centraux inbox / factory / worktree / rewind / top / finops / preuve PR / prise en main / replay / confidentialité / diff / backlog / réflexes / ACP / kill-switch, zéro `git clean` / `git worktree remove --force`, le nettoyage ANSI obligatoire via `sanitize_terminal_text()` dans `eos_top.py`, les contrôles `DOC-13` de tags d'action autoréférencés, `DOC-17` d'intégrité kill-switch/pilote automatique et `DOC-18` de remédiation des verrous périmés, l'isolation des exports de dirty diffs bruts et flux privés, l'hygiène de sécurité des workflows GitHub, la protection anti-usurpation des bacs à sable cloud Devin/OpenHands, la parité dynamique de localisation multilingue sur les `14` langues (`1,954` clés par locale) de `locales.json` et `KNOWN_MODULES`, l'hygiène des assets sans CDN/XSS et la protection contre le commit de PII/secrets.
- **Fuzzing de chaos et simulateur Metaswarm à 6 processus :** Fuzzers de traces déterministes, fuzzers de chaos `v1.8.0` (boîte de réception / passerelle e-mail / verrous périmés / dérive de release / usine), pilote automatique / réflexes / ACP / kill-switch, worktree/rewind et top/finops, fuzzers de chaos preuve PR / replay / init / inter-modèles / ressources MCP, fuzzers de chaos confidentialité/diff/Devin/backlog, fuzzers de chaos trackers/fork/boucle de réessai, fuzzers de chaos SSRF/HMAC webhook et de cloisonnement de prompts pour passerelles, fuzzing XSS/réducteur navigateur, simulateur de courses OS à 6 processus en direct (`623` opérations concurrentes, `0` violation) et benchmark de montée en charge sur 50 epics / 1 500 cartes.

<details>
<summary>Voir l'inventaire détaillé des preuves formelles et benchmarks (états TLA+, tous les 41 modules Lean 4 et résultats d'échelle)</summary>

| Couche | Périmètre et artefact de preuve | Résultat vérifié |
| :--- | :--- | :--- |
| **Modèles de concurrence TLA+ / TLC** | [`formal/tla/`](../../formal/tla/) + [`scripts/run_tlc.py`](../../scripts/run_tlc.py) (`EOSClaimReorder.tla`, `EOSControlSync.tla`, `EOSCommunityApplicationFlow.tla`, `EOSPortfolioCsrfIsolation.tla`, `EOSWorktreeRewind.tla`, `EOSAutopilotCancel.tla`, `EOSStaleLockRace.tla`) | **`EOSClaimReorder_Fixed.cfg` :** `11,448` états **PASS** (`NoDoubleClaim`, `NoOverlappingActivePaths`, `ClaimedCardImmutable`, `PrecedenceRespected`, `NoNestedLockDeadlock`, `ClaimEpochFencing`) ; `_Buggy` attrape `NoNestedLockDeadlock` en `22` états.<br>**`EOSControlSync_Fixed.cfg` :** `2,922,408` états **PASS** (`PauseBeatsConcurrentResume`, `PausedBlocksNewClaims`, `SingleWinnerReservation`, `NoCrossUserMessageTamper`) ; `_Buggy` attrape `PauseBeatsConcurrentResume` en `1,824` états.<br>**`EOSCommunityApplicationFlow_Fixed.cfg` :** `401` états **PASS** ; `_Buggy` attrape `RevokedNeverReplaysInvite` en `192` états.<br>**`EOSPortfolioCsrfIsolation_Fixed.cfg` :** `270` états **PASS** ; `_Buggy` attrape `NoCrossRepoCsrfMutation` en `39` états.<br>**`EOSWorktreeRewind_Fixed.cfg` :** `42,847` états **PASS** (archivage avant réinitialisation, cloisonnement d'époque obsolète, autorité primaire de `_eos/`) ; `_Buggy` attrape la violation de course en `12` états.<br>**`EOSAutopilotCancel_Fixed.cfg` :** `1,092` états **PASS** (annulation immédiate via kill-switch et cloisonnement de génération) ; `_Buggy` attrape une génération obsolète en `11` états.<br>**`EOSStaleLockRace_Fixed.cfg` :** `178` états **PASS** (cloisonnement atomique lors de la remédiation d'un verrou périmé) ; `_Buggy` attrape une course de suppression sans vérification. |
| **Preuves Lean 4 de matrices de décision finies** | [`formal/lean/`](../../formal/lean/) + [`scripts/export_eos_tables_to_lean.py`](../../scripts/export_eos_tables_to_lean.py) (`41` modules, `lake build`) | Auto-exporté depuis les tables Python en direct (`0` dérive) avec **297 théorèmes publics vérifiés par machine via `decide`** (`325` publics, `359` au total, `0 sorry`, `0 axiom`, zéro Mathlib) : `GovernanceMatrix.lean` (`10`), `ControlLattice.lean` (`14`), `ZeroTrustClaimMatrix.lean` (`9`, `384` états), `McpProfileMatrix.lean` (`6`, `12` états), `CommunityMembershipMatrix.lean` (`7`, `288` états), `PublicExportFilterMatrix.lean` (`8`, `216` états), `PortfolioHttpGateMatrix.lean` (`5`, `144` états), `LeanProofAuditMatrix.lean` (`5`, `48` états), `OrchestratorAuthorityMatrix.lean` (`10` publics + `9` lemmes passerelles, `1,296` états), `WebhookSsrfMatrix.lean` (`6`, `140` états), `SkepticDoneGateMatrix.lean` (`6`, `32` états), `TrackerImportGateMatrix.lean` (`9`, `64` états), `ForkedSessionGateMatrix.lean` (`7`, `64` états), `RetryLoopStallGateMatrix.lean` (`5`, `16` états), `CardPrivacyGateMatrix.lean` (`8`, `32` états), `DirtyDiffGateMatrix.lean` (`8`, `32` états), `BacklogPromotionGateMatrix.lean` (`8`, `64` états), `CrossModelAuditGateMatrix.lean` (`8` publics + `2` lemmes passerelles), `PrProofGateMatrix.lean` (`9` publics + `4` lemmes passerelles, `256` états), `InitSafetyGateMatrix.lean` (`7`), `ReplayExportFilterMatrix.lean` (`12` publics + `3` lemmes passerelles), `McpResourcePrivacyMatrix.lean` (`7`), `WorktreeReleaseGateMatrix.lean` (`6`), `RewindGateMatrix.lean` (`6`), `TopControlGateMatrix.lean` (`8` publics + `8` privés), `FinopsAttributionGateMatrix.lean` (`6`), `RecallPrivacyBridgeMatrix.lean` (`6`), `RecallEmbeddingSsrfMatrix.lean` (`6`), `WakeOnTriggerGateMatrix.lean` (`6`), `BakeoffDispatchGateMatrix.lean` (`6`), `OtlpReceiverGateMatrix.lean` (`6`), `AutopilotBudgetGateMatrix.lean` (`14`), `ReflexRoutingMatrix.lean` (`7` publics + `7` privés), `KillSwitchHierarchyMatrix.lean` (`8`), `AcpPermissionMatrix.lean` (`7`), `SkillPackageSafetyMatrix.lean` (`8`), `InboxQuarantineGateMatrix.lean` (`8`), `EmailIntakeGateMatrix.lean` (`7`), `StaleLockRemediationGateMatrix.lean` (`7`), `ReleaseGateDriftMatrix.lean` (`9`) et `FactoryApplyPolicyMatrix.lean` (`8`). |
| **Cliquets statiques AST et d'hygiène** | [`scripts/check_eos_invariants.py`](../../scripts/check_eos_invariants.py) | Vérifications en `<1s` imposant la pureté stdlib+PyYAML, l'isolation stricte des modules, la liste blanche `spec_from_file_location`, l'interdiction des API dangereuses, zéro imbrication `epic_lock`+`board_lock`, les barrières de sécurité HTTP `POST` obligatoires, le cliquet d'ouverture webhook sûr contre le SSRF, les modules centraux sans réseau, zéro `git clean` / `git worktree remove --force`, le nettoyage ANSI obligatoire dans `eos_top.py`, les contrôles `DOC-13` de tags d'action autoréférencés, `DOC-17` d'intégrité kill-switch/pilote automatique et `DOC-18` de verrous périmés, l'isolation des exports de dirty diffs bruts et FinOps, l'anti-usurpation de bac à sable Devin, `check_dashboard_i18n_parity()` dynamique sur les `14` langues (`1,954` clés/locale) de `locales.json` + `KNOWN_MODULES`, zéro `webhooks.yaml` / `usage_ledger.json` suivi sous Git, l'hygiène widget zéro CDN/XSS, les garde-fous PII pour `ops` et la synchronisation TLA+/Lean. |
| **Fuzzing de chaos et simulation à 6 processus** | [`tests/test_chaos_and_sim.py`](../../tests/test_chaos_and_sim.py) + [`tests/test_v120_formal_and_fuzz.py`](../../tests/test_v120_formal_and_fuzz.py) + [`tests/test_v130_formal_and_chaos.py`](../../tests/test_v130_formal_and_chaos.py) + [`tests/test_v140_chaos_fuzz.py`](../../tests/test_v140_chaos_fuzz.py) + [`tests/test_worktree_rewind_chaos.py`](../../tests/test_worktree_rewind_chaos.py) + [`tests/test_top_finops_chaos.py`](../../tests/test_top_finops_chaos.py) + [`tests/test_v160_formal_and_chaos.py`](../../tests/test_v160_formal_and_chaos.py) + [`tests/test_v170_formal_and_chaos.py`](../../tests/test_v170_formal_and_chaos.py) + [`tests/test_v18_chaos_fuzz.py`](../../tests/test_v18_chaos_fuzz.py) + [`examples/collision-lab/metaswarm_sim.py`](../../examples/collision-lab/metaswarm_sim.py) | Fuzzer de traces déterministe à `256` ops + `1,670+` essais chaos SSRF/HMAC webhook et cloisonnement de prompt passerelle + fuzzers de chaos `v1.8.0` (boîte de réception / passerelle e-mail / verrous périmés / dérive de release / usine) + fuzzers de chaos pilote automatique / réflexes / ACP / kill-switch, worktree/rewind et top/finops + fuzzers de chaos recall/triggers/bakeoff/OTLP + fuzzers de chaos confidentialité/dirty-diff/Devin/backlog et trackers/fork/boucle de réessai + fuzzer XSS/réducteur UI Node (`120` charges XSS) + **6 processus workers OS** (`623` ops, `0` violation) + **`--scale-bench` 50 epics / 1 500 cartes** (`claim p95 19.6ms`, `warm snapshot p95 25.8ms`, `board poll p95 0.36ms`). |

</details>

Exécutez la suite de vérification localement (voir [docs/VERIFICATION.md](../../docs/VERIFICATION.md)) :

```sh
python3 scripts/check_eos_invariants.py
python3 scripts/export_eos_tables_to_lean.py --check
python3 scripts/run_tlc.py --jar /path/to/tla2tools.jar --workers auto
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json
python3 examples/collision-lab/metaswarm_sim.py --scale-bench --json
python3 -m pytest -q tests/test_formal_tla.py tests/test_formal_lean.py tests/test_chaos_and_sim.py
```

[↑ Haut de page](#table-des-matières)

---

## Instructions pour les agents, règles de fonctionnement et chat du tableau de bord

Installer la CLI Python seule ne suffit pas — EOS est un **contrat partagé entre humains et agents de code**. Sans règles claires chargées dans les instructions de votre agent, les agents retombent sur la mémoire du chat, sautent les points de contrôle ou entrent en collision lors des modifications.

EOS fournit quatre fichiers d'instructions propres et indépendants du dépôt sous [`instructions/`](../../instructions/) :

| Fichier | Rôle | Comment l'utiliser |
| :--- | :--- | :--- |
| **[`instructions/EOS_AGENT_RULES.md`](../../instructions/EOS_AGENT_RULES.md)** | Contrat EOS central **obligatoire** | À câbler dans chaque dépôt EOS ; définit la réhydratation, les cartes, les points de contrôle, les verrous atomiques et la discipline de l'Owner Inbox. |
| **[`instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`](../../instructions/EPIC_DEVELOPMENT_DISCIPLINE.md)** | Playbook d'ingénierie **optionnel** | Installé passivement sans coût de contexte ; couvre la conception orientée spec, les Crucibles, la vérification formelle et la stratification allégée des règles. |
| **[`instructions/AGENTS.example.md`](../../instructions/AGENTS.example.md)** | Modèle de règles de démarrage du dépôt | À fusionner dans votre `AGENTS.md`, `CLAUDE.md` ou `.cursor/rules/eos.mdc`. |
| **[`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md)** | Prompt d'intégration d'un dépôt existant | À coller dans votre agent de code pour adopter EOS proprement sans déplacer vos documents existants. |

### Préséance des règles et linter de conflits (`epic.py check-rules`)

EOS n'écrase jamais votre `AGENTS.md`, votre `CLAUDE.md` ni vos règles d'IDE personnelles. Il applique une **pile de préséance claire à 4 couches** (`Sécurité hôte locale` → `Invariants mécaniques EOS` → `Contrat partagé du dépôt` → `Règles utilisateur personnelles`) et intègre un linter en lecture seule pour détecter les règles conflictuelles, les fichiers permanents trop volumineux ou les noms de specs en double avant qu'ils ne provoquent une dérive ([Manuel des règles et du linter de conflits](../../docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md)) :

```sh
# Auditer les règles du dépôt et le nommage des epics/specs (ajoutez --strict pour la CI, --include-global pour les règles d'IDE personnelles)
python3 eos/epic.py check-rules
~/.eos/bin/eos check-rules --repo /path/to/repo --include-global --strict
```

### Chat du tableau de bord et mémoire glissante

- **Fonctionne hors ligne pour `0 $` dès le départ :** Le mode local répond aux questions et prépare des propositions `[Approve & Apply]` directement à partir de l'état EOS en direct, sans aucune clé API.
- **Apportez votre propre modèle :** Pointez éventuellement **Paramètres** vers Ollama, LM Studio, OpenRouter, OpenAI, Anthropic ou Gemini via des noms de variables d'environnement (jamais de clés API brutes stockées dans Git).
- **Historique glissant par phases :** Les longues conversations restent rapides et consultables en scellant les phases terminées dans des résumés locaux de passation compacts ([Guide utilisateur](../../docs/USER_GUIDE.md)).

[↑ Haut de page](#table-des-matières)

---

## Modules optionnels composables et plans YAML purs

EOS fonctionne immédiatement pour les projets logiciels classiques sans aucun module optionnel activé. Lorsque vous avez besoin de workflows spécialisés, enfichez l'un des huit modules optionnels sans dépendance (tous **désactivés par défaut** et vérifiés par SHA-256) :

- **`autopilot`** — Activez des cadences déclaratives de dispatch en pilote automatique ainsi que des plafonds stricts de budget API et des coupe-circuits d'échecs ([Manuel Pilote automatique, Réflexes et ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)).

- **`theory`** — Suivez hypothèses, preuves, réfutations et prémisses obsolètes dans les dépôts de recherche théorique ([Manuel Recherche et théorie](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md)).
- **`lean`** — Coordonnez 5 à 100+ agents prouvant des théorèmes Lean 4 avec définitions verrouillées, fichiers feuilles disjoints et audit automatisé des axiomes ([Manuel des essaims de preuves Lean 4](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)).
- **`experiments`** — Exécutez des boucles d'optimisation AutoResearch à la Karpathy avec scripts d'évaluation verrouillés, stratégies greedy/beam et classement en ajout seul ([Manuel Expériences et AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).
- **`releases`** — Gérez trains de livraison, journaux des changements automatisés, jalons de sévérité et post-mortems constructifs ([Manuel Releases et post-mortems](../../docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md)).
- **`ops`** — Pilotez des cadences structurées de CRM et de relances avec un garde-fou strict empêchant le commit de PII dans Git ([Manuel CRM, prospection et ops](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md)).
- **`github_bridge`** — Synchronisez de façon idempotente les GitHub Issues étiquetées vers des cartes EOS et publiez des commentaires de synthèse de vérification sur les PR appuyés par des empreintes de preuve SHA-256 et des reçus `epic.py verify` ([Manuel des plugins IDE et de la passerelle GitHub](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)).
- **`trackers`** — Synchronisez des lots actifs filtrés depuis Jira (y compris ADF), Linear, Trello, Notion, CRM Salesforce/HubSpot et JSON générique vers des cartes EOS légères, cloisonnées et protégées contre les PII, et exportez des reçus de vérification compacts ([Manuel passerelle trackers et CRM](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md)).

EOS embarque également **20 modèles de cartes réutilisables** et **13 plans de boucle multi-cartes** (disponibles depuis la CLI et le menu **`+ Quick Add`** du tableau de bord), ainsi qu'un générateur optionnel de **UI Highlight Deck** sans CDN ([Manuel des modèles, plans et decks](../../docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) · [modules/README.md](../../modules/README.md)).

```sh
# Installer ou mettre à niveau avec des modules optionnels
python /path/to/eos/scripts/install.py --destination /path/to/your-repo --with-module theory --with-module lean
python /path/to/eos/scripts/install.py --destination /path/to/your-repo --upgrade --with-module experiments

# Appliquer un plan de boucle multi-cartes ou interroger les relations de théorie
python eos/epic.py blueprint apply autoresearch --epic specs/EPIC_001_EXP --var metric_name=val_loss
REL="python eos/modules/theory/relations.py"
$REL relate S2-L2 derives_from S2-L1 --epic specs/EPIC_001_THY --note "uses Lemma 1"
$REL contested
```

[↑ Haut de page](#table-des-matières)

---

## Aide-mémoire CLI

Vos agents de code exécutent automatiquement la plupart des commandes du cycle de vie des cartes ci-dessous une fois reliés à `eos/EOS_AGENT_RULES.md`. Gardez cette référence sous la main lorsque vous souhaitez lancer des tableaux de bord, inspecter ou orienter le travail directement, effectuer des contrôles de santé/sécurité, piloter des Metaswarms ou scripter des automatisations.

### Tableau de bord, Portfolio multi-dépôts et export public

```sh
# Lancer le tableau de bord local en lecture seule ou en écriture (strictement boucle locale 127.0.0.1)
python3 eos/epic.py site serve --port 8765
python3 eos/epic.py site serve --writable --port 8765

# Servir plusieurs dépôts dans un unique sélecteur Portfolio multi-dépôts
~/.eos/bin/eos site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765

# Générer un instantané HTML statique autonome, un replay de build zéro-CDN + carte SVG ou un portail d'avancement public filtré par liste blanche
python3 eos/epic.py site build --out .eos-site/index.html
python3 eos/epic.py replay --out .eos-site/build-replay.html --svg-out .eos-site/build-replay.svg
python3 eos/epic.py site export-public --out ./public-status --with-embed
```

### Cycle de vie des epics et des cartes (exécuté automatiquement par les agents)

```sh
# Initialiser un nouvel epic ou inspecter ce qui est prêt dès maintenant
python3 eos/epic.py init --epic specs/EPIC_001_APP --id EPIC_001_APP --title "Core App Launch"
python3 eos/epic.py ready --epic specs/EPIC_001_APP
python3 eos/epic.py brief S1-01 --epic specs/EPIC_001_APP

# Créer des cartes de travail, des bugs de premier plan ou renuméroter des ID dupliqués hors ligne
python3 eos/epic.py new S1-02 --epic specs/EPIC_001_APP --title "Implement auth middleware" --depends-on S1-01
python3 eos/epic.py bug --epic specs/EPIC_001_APP --title "Token refresh race" --severity P1
python3 eos/epic.py renumber S1-02 S1-09 --epic specs/EPIC_001_APP

# Prendre en charge atomiquement avec propriété de fichiers déclarée (avec option de création d'un worktree frère), commenter, rembobiner, libérer, promouvoir des éléments du backlog et poser un point de contrôle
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

### Modèles, plans et boîte du propriétaire (Owner Inbox)

```sh
# Parcourir et appliquer les modèles de cartes intégrés (crucible, formal-verify, cold-eye-align, visual-qa, ...)
python3 eos/epic.py template list
python3 eos/epic.py new S2-01 --epic specs/EPIC_001_APP --template crucible --var topic="Auth Redesign"

# Parcourir et appliquer des plans de boucle multi-cartes atomiques (hardened-epic, autoresearch, lean-proof-campaign, ...)
python3 eos/epic.py blueprint list
python3 eos/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP --var feature="Billing API"

# Mettre en file ou acquitter les directives humaines dans _eos/OWNER_INBOX.md
python3 eos/epic.py inbox list --epic specs/EPIC_001_APP
python3 eos/epic.py inbox add --epic specs/EPIC_001_APP --author owner --message "Ship billing migration before dark mode"
python3 eos/epic.py inbox ack INBOX-001 --epic specs/EPIC_001_APP --by antigravity-1
```

### Tableau Metaswarm, réservations, Pause / Reprise et récupération après crash

```sh
# Vérifier la présence en direct, lire/rechercher des fils du tableau et publier des messages inter-IDE ou directs vers un epic
python3 eos/epic.py board status
python3 eos/epic.py board presence
python3 eos/epic.py board read --limit 20
python3 eos/epic.py board search "schema"
python3 eos/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-02 --message "Ready for S2?"
python3 eos/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_APP --kind directive --priority high --message "Prioritize auth fix"
python3 eos/epic.py board watch --agent program-lead --wake-on-message --timeout 300

# Réserver atomiquement des numéros d'epic, des ID de cartes ou des chemins de fichiers pas encore créés
python3 eos/epic.py board reserve epic --agent antigravity-coord
python3 eos/epic.py board reserve path src/api/auth.py --agent antigravity-coord
python3 eos/epic.py board reservations
python3 eos/epic.py board unreserve path:src/api/auth.py --agent antigravity-coord

# Pause / Reprise d'urgence, attente réactive de pause, archivage non destructif du tableau et synchro Git
python3 eos/epic.py board pause --message "Hold for schema review"
python3 eos/epic.py board watch --agent antigravity-1 --timeout 60
python3 eos/epic.py board resume --message "Schema approved"
python3 eos/epic.py board archive --confirm --reason "End of Wave 1"
python3 eos/epic.py board sync

# Inspecter les verrous bloqués (lecture seule), consulter les diffs bornés de worktrees sales ou balayer/récupérer les verrous plantés
python3 eos/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP
python3 eos/epic.py diff S1-01 --epic specs/EPIC_001_APP
python3 eos/epic.py reclaim --sweep --epic specs/EPIC_001_APP
python3 eos/epic.py sentinel set wave-1 --status READY --ci-green
python3 eos/epic.py sentinel check wave-1
```

### Contrôles de santé, validation, linting de règles et mises à niveau

```sh
# Post-Upgrade Doctor (lecture seule par défaut ; --fix-gitignore / --clean-junk / --ack sur option)
python3 eos/epic.py doctor
python3 eos/epic.py doctor --fix-gitignore --clean-junk
python3 eos/epic.py doctor --ack

# Validation stricte d'epic, porte de preuve PR, reçus, fraîcheur des preuves, réconciliation du backlog, contrôles de confidentialité et linter de règles
python3 eos/epic.py validate --strict --epic specs/EPIC_001_APP
python3 eos/epic.py check-pr --strict
python3 eos/epic.py verify S1-01 --epic specs/EPIC_001_APP -- pytest -q
python3 eos/epic.py stale --strict --check-backlog
python3 eos/epic.py stale --backfill
python3 eos/epic.py check-privacy --strict
python3 eos/epic.py privacy install-hook --pre-commit --pre-push
python3 eos/epic.py snapshot api-rates --epic specs/EPIC_001_APP --from-file /tmp/rates.json --format json --card S1-01
python3 eos/epic.py check-rules --strict
python3 eos/epic.py sim-lab --json

# Prise en main en 10 secondes, installer/mettre à niveau en sécurité ou actualiser votre CLI globale de confiance (~/.eos/trusted/)
python3 eos/epic.py init --dry-run
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo
python3 /path/to/eos/scripts/install.py --destination /path/to/your-repo --upgrade
python3 /path/to/eos/scripts/install_global.py --upgrade
```

### Sécurité zéro-confiance, budgets d'appareil, bac à sable et gouvernance d'équipe

```sh
# Vérifier tout dépôt externe depuis votre CLI globale de confiance en lecture seule AVANT de l'ouvrir dans un IDE IA
~/.eos/bin/eos verify-repo --strict --repo /path/to/external-repo

# Inspecter la politique de confiance, le profil matériel de l'appareil, la Salle de contrôle terminal en direct, le classement et l'ingestion FinOps et le bac à sable Docker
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

# Invitations multi-utilisateurs, candidatures de contributeurs et gestion des membres
python3 eos/epic.py team invite --github bob --handle bob --role member
python3 eos/epic.py team applications
python3 eos/epic.py team kick bob --reason "Rotating access"
```

### Serveur MCP natif, Orchestrateur Maître et modules optionnels

```sh
# Afficher la config MCP à moindre privilège pour Claude, Antigravity, Cursor, Devin, OpenCode, Cline, Roo Code, Zed, Goose, Amp, OpenClaw ou VS Code, ou servir en stdio
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client antigravity
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client devin
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client opencode
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile cos --client zed
~/.eos/bin/eos mcp serve --repo /path/to/your-repo --profile cos

# Boucle externe de l'Orchestrateur Maître (statut, plafond de politique, tick de veille, arbitrage, Skeptic QA)
python3 eos/epic.py orchestrator status
python3 eos/epic.py orchestrator policy
python3 eos/epic.py orchestrator tick --json
python3 eos/epic.py orchestrator skeptic --solo --json

# Modules optionnels (si activés via --with-module), webhooks signés, plugins IDE et decks de présentation UI
python3 eos/epic.py autopilot status --json
python3 eos/epic.py autopilot budget --json
python3 eos/epic.py reflex eval --dry-run --json
python3 eos/epic.py skills list --json
python3 eos/epic.py kill-switch status --json
python3 eos/epic.py acp serve --mode readonly --exclude-private
python3 eos/epic.py dispatch --epic specs/EPIC_001_APP --dry-run --json
python3 eos/epic.py notify status
python3 eos/epic.py notify test --dry-run
python3 eos/epic.py gh format-pr-comment --epic specs/EPIC_001_APP --cards S1-01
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

[↑ Haut de page](#table-des-matières)

---

## Documentation et exemples

- **[docs/FAQ.md](../../docs/FAQ.md)** — Foire aux questions couvrant collisions, Metaswarms, localisation, orchestration, permissions, crashs, sécurité, MCP, budgets, synchronisation de trackers, forking de conversation, coût et licence
- **[docs/handbooks/README.md](../../docs/handbooks/README.md)** — **37 manuels opérationnels pas à pas :**
  - *Coordination, worktrees, salle de contrôle et essaims :* [Metaswarm local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [Boîte de réception et passerelle e-mail (`v1.8.0`)](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) · [Pilote automatique, Réflexes et ACP (`v1.7.0`)](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md) · [Worktrees et `eos rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md) · [Salle de contrôle terminal et FinOps](../../docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md) · [Recall, Triggers et Bake-offs (`v1.6.0`)](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md) · [Power Workflows (`v1.5.0`)](../../docs/handbooks/POWER_WORKFLOWS_HANDBOOK.md) · [Program Orchestrator](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md) · [Administration multi-utilisateurs](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md) · [Orchestrateur Maître](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md) · [Chef de cabinet MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Workers cloud et bac à sable](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [Portail d'essaim communautaire](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)
  - *Passerelles d'écosystème, trackers et plugins :* [Webhooks et passerelles d'automatisation](../../docs/handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md) · [Plugins IDE et passerelle GitHub](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md) · [Passerelle trackers et CRM](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md) · [OpenResearch et essaims scientifiques](../../docs/handbooks/OPENRESEARCH_AND_SCIENTIFIC_SWARMS_HANDBOOK.md)
  - *Ingénierie, confiance et qualité :* [Paquets de preuve PR et confiance](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md) · [Vérification inter-modèles et Skeptic](../../docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md) · [Méthodologie de conception rigoureuse (`v1.8.0`)](../../docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md) · [Profilage des chemins critiques (`v1.8.0`)](../../docs/handbooks/HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md) · [Ops SRE et incidents (`v1.8.0`)](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md) · [Bonnes pratiques et Crucibles](../../docs/handbooks/EOS_BEST_PRACTICES_HANDBOOK.md) · [Vérification formelle](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) · [Incident et récupération](../../docs/handbooks/INCIDENT_AND_RECOVERY_RUNBOOK.md) · [Adopter un dépôt existant](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md) · [Règles et linter de conflits](../../docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md) · [Demo Project et Collision Lab](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)
  - *Modèles, modules et domaines :* [Modèles, plans et decks](../../docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) · [Modules personnalisés](../../docs/handbooks/CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md) · [Releases et post-mortems](../../docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md) · [Recherche et théorie](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md) · [Expériences et AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md) · [Essaims de preuves Lean 4](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md) · [CRM, prospection et ops](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md) · [Base de connaissances et dépôts non-code](../../docs/handbooks/KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md) · [Flotte de bots autonomes et ops d'entreprise](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)
- **Documents de référence principaux :** [QUICKSTART.fr.md](QUICKSTART.fr.md) · [Permissions des agents et Grok Bot](../../docs/AGENT_PERMISSIONS.md) · [Prompt d'essai à blanc](../../instructions/DRY_RUN_PROMPT.md) · [Prompt de démarrage](../../instructions/GET_STARTED_PROMPT.md) · [Vocabulaire](../../docs/VOCABULARY.md) · [Installation](../../docs/INSTALLATION.md) · [Guide utilisateur](../../docs/USER_GUIDE.md) · [Architecture](../../docs/ARCHITECTURE.md) · [Modèle de sécurité](../../SECURITY.md) · [Vérification](../../docs/VERIFICATION.md) · [Guide de style documentaire](../../docs/DOCS_STYLE_GUIDE.md) · [CLA](../../CLA.md) · [CHANGELOG.md](../../CHANGELOG.md) (`v0.1.0` → `v1.8.0`)
- **Exemples et terrains de jeu :** [Demo Project](../../examples/showcase-demo/README.md) · [Collision Lab](../../examples/collision-lab/README.md) · [SuperPlane × Verified by EOS](../../examples/integrations/superplane-verified-by-eos.md) · [Guide d'intégration Devin](../../examples/integrations/devin-eos-integration.md) · [OpenCode](../../examples/integrations/opencode-eos-integration.md) · [OpenHands](../../examples/integrations/openhands-eos-integration.md) · [Cline & Roo Code](../../examples/integrations/cline-roo-eos-integration.md) · [Ingestion de bugs Sentry & CI](../../examples/integrations/sentry-ci-bug-intake.md) · [Passerelles Code-Graph](../../examples/integrations/code-graph-eos-bridges.md) · [Autres clients (recettes Vague 2)](../../examples/integrations/wave2-clients-eos-setup.md) · [Bac à sable zéro-confiance](../../examples/zero-trust-sandbox/README.md) · [Modèles CI GitHub Actions](../../examples/ci/README.md) · [Recettes de synchronisation de trackers](../../examples/integrations/trello-linear-salesforce-sync.md) · [Recettes d'intégration](../../examples/integrations/mobile-approval-relay.md) · [Worktrees](../../examples/worktrees/README.md) · [Modules](../../modules/README.md) · [Workflow CI formelle](../../.github/workflows/formal.yml)

[↑ Haut de page](#table-des-matières)

---

## Limites opérationnelles

EOS est un outil local de workflow, de preuve et de coordination natif Git — pas un SaaS multi-locataire hébergé ni un ordonnanceur de tâches distribué. Les écritures d'état individuelles sont atomiques face aux crashs sous verrous de fichiers POSIX, tandis que les points de contrôle multi-fichiers restent des mises à jour coordonnées à rédacteur unique. Le tableau de bord local se lie strictement à la boucle locale (`127.0.0.1` / `localhost` / `::1`) et fonctionne en lecture seule par défaut, sauf si vous passez `--writable` pour activer le plan de contrôle humain protégé contre le CSRF ([Architecture](../../docs/ARCHITECTURE.md) · [Modèle de sécurité](../../SECURITY.md)).

[↑ Haut de page](#table-des-matières)

---

## Comment EOS a été conçu

EOS n'a pas été dessiné sur un tableau blanc — il est né d'environ un an de développement agentique intensif et pratique, représentant quelque **15 millions de lignes de code** écrites entre **Cursor, Claude Code, Codex** et **Antigravity** sur des applications d'entreprise, des produits grand public et des projets de recherche personnels. En chemin, je me suis heurté de plein fouet à tous les murs que rencontrent les équipes travaillant avec des agents de code IA : érosion du contexte, décisions oubliées, déclarations « terminé » périmées, fils perdus d'une session à l'autre et agents parallèles empiétant sur le travail des autres.

J'ai d'abord conçu le système de cartes d'EOS pour maintenir la discipline du développement piloté par specs au fil de longues sessions d'agents, puis j'ai formalisé ces schémas dans ce dépôt EOS autonome. Une fois le dépôt central créé, j'ai commencé à **utiliser EOS pour construire et améliorer EOS lui-même**. C'est de cette boucle d'auto-utilisation (*dogfooding*) que sont nées les capacités Metaswarm pilotées par Git d'EOS — transformant des essaims distincts tournant dans des chats séparés au sein d'Antigravity (aux côtés de sessions inter-IDE dans Claude Code, Codex et Cursor) en équipes coordonnées partageant verrous en direct, décisions en ajout seul, preuves liées par empreinte et portes de revue automatisées sur la même base de code.

[↑ Haut de page](#table-des-matières)

---

## Contribution, sécurité et crédits multi-agents

Une idée, une demande de fonctionnalité ou un bug à signaler ? Rejoignez les [Discussions GitHub](https://github.com/novaspivack/eos/discussions) ou ouvrez un ticket dans les [GitHub Issues](https://github.com/novaspivack/eos/issues). Les PR de la communauté sont chaleureusement accueillies — consultez **[CONTRIBUTING.md](../../CONTRIBUTING.md)** et **[SECURITY.md](../../SECURITY.md)**.

### Provenance multi-agents

EOS est créé et maintenu par **Nova Spivack**, et activement **utilisé en interne (*dogfooded*)** avec EOS lui-même à travers des workflows multi-agents et inter-IDE. Aux côtés de l'architecture, de la conception et des revues humaines assurées par Nova Spivack, EOS a été construit de façon collaborative à travers plusieurs agents et IDE de code IA :

1. **Antigravity** — Bâtisseur principal et orchestrateur Metaswarm multi-agents d'EOS `v0.1` → `v1.8.0` (Boîte de réception universelle et double passerelle e-mail `<mailbox>+eos-inbox[-<repo>]@<domain>` avec Google Workspace Gemini et Cloudflare Email Worker, profil MCP blind write-only `inbox_only`/`eos_intake_add`, avis Push-on-Intake + observateur `--watch-inbox`, score de confiance de merge, remédiation automatique `DOC-18 --fix-stale-locks`, `rel init-playbook`/`gate-check`, 13e commande slash `/eos-design`, `20` modèles de cartes, `13` plans, manifeste `eos_factory.yaml`, `--client gemini-cli`, `43` outils MCP, `41` modules Lean 4, `7` modèles TLA+ avec `EOSStaleLockRace.tla` et `37` manuels ; La couche Usine Autonome : module `autopilot`, moteur réactif `eos reflex`, kill-switch à 4 niveaux `eos kill-switch`, interopérabilité ACP à 3 niveaux `eos acp serve`, `eos skills` portables, dispatch portable `eos dispatch` + recette SuperPlane × Verified by EOS, dogfooding `.github/workflows/eos-pr-proof.yml`, `DOC-17`, simulateur `$0` `6/6`, règle universelle d'invalidation pour dérive post-vérification ; Plan de contrôle open source pour usine logicielle IA : mémoire hybride `eos recall` + `eos_recall_related`, déclencheurs `wake_on:` + `DOC-16`, `eos bakeoff`, Scénarios Holdout et Typed Personas, salles `#epic` en direct, `eos top --portfolio`, FinOps OTLP/OpenCode/Devin ACUs, préréglages `--client`, moteur central, tableau de bord et carte d'avancement en direct, interface 14 langues et RTL, documentation d'accueil 8 langues, onglets détachables, durcissement sécurité, worktrees Git natifs et découverte automatique d'IDE, `eos rewind` avec archivage avant réinitialisation + mémoire négative, salle de contrôle terminal `eos top` en pur stdlib et classement FinOps empirique, commits signés sur option et diffstats par comptage seul, paquets de preuve universels `Verified by EOS` pour les PR, pushes directs, GitHub Releases et badges `README.md` en direct avec automatisation de release sur tag flottant `@v1`, prise en main `eos init` en 10 secondes, films de build `eos replay` zéro-CDN, vérification optionnelle inter-modèles `Writer != Auditor`, écosystème Vague 1 OpenCode/Cline/Roo/OpenHands, ressources MCP `eos://` filtrées par confidentialité, ingestion Sentry/Datadog/CI-log, garde-fous anti-fuite de confidentialité, visionneuse de diff de worktrees sales récupérés, intégration Cognition Devin, promotion atomique de cartes, synchro de file, vérification formelle, bac à sable pour nouveaux arrivants, budgets par carte, Post-Upgrade Doctor `DOC-01`..`DOC-18`, modules composables incluant `autopilot`, `github_bridge` et `trackers`, sécurité du forking de conversation, détection de blocage en boucle de réessai par transcription, portail communautaire, Program et Master Orchestrators, webhooks signés, plugins IDE et serveur MCP natif).
2. **Claude Code** — Co-développement inter-IDE, contributions au module optionnel Théorie et raisonnement, et tests multi-sessions.
3. **Codex** — Tests de coordination inter-IDE, affinage de la CLI et revues de code.
4. **Grok Build (anciennement Cursor)** — Tests de coordination inter-IDE, intégration dans l'espace de travail et itérations UI.

[↑ Haut de page](#table-des-matières)

---

## Licence

EOS est distribué sous **double licence** (`Copyright (c) 2026 Nova Spivack`) : open source sous la **[GNU Affero General Public License v3.0 (AGPL-3.0)](../../LICENSE)**, avec des **licences commerciales** disponibles pour les organisations nécessitant des conditions non-AGPL, OEM ou entreprise.

- **Gratuit pour les projets personnels et commerciaux :** Particuliers, chercheurs, startups et entreprises peuvent librement installer et utiliser EOS comme outil de développement/workflow au sein de dépôts personnels ou commerciaux — exécuter `eos/epic.py` pour gérer votre dépôt ne rend **pas** votre propre code applicatif soumis à l'AGPL.
- **Protection copyleft contre les forks fermés et le SaaS hébergé :** Quiconque distribue une version modifiée d'EOS ou exploite une version réseau/SaaS modifiée d'EOS sous la licence open source doit publier le code source complet de ses modifications sous AGPL-3.0.
- **Licences commerciales :** Des licences commerciales distinctes (pour des clauses entreprise non-AGPL, l'intégration OEM, des dérivés propriétaires ou des offres commerciales hébergées) sont disponibles auprès de Nova Spivack.
- **Contributions externes (`CLA.md`) :** Les pull requests externes requièrent l'acceptation du **[Contributor License Agreement (`CLA.md`)](../../CLA.md)** rédigé en langage clair (vous conservez le droit d'auteur sur votre contribution tout en accordant les droits d'auteur et de brevet sous les termes de la double licence AGPL-3.0 et commerciale). Voir **[CONTRIBUTING.md](../../CONTRIBUTING.md)** pour plus de détails.

[↑ Haut de page](#table-des-matières)
