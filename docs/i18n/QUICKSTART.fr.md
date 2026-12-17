<!-- cns-i18n-source: QUICKSTART.md -->
<!-- cns-i18n-source-sha256: 40841380aa1fdc360a3f1b18f8272b27ee4391c794f9f9356a1aeab866fedc54 -->

# Démarrage rapide SwarmCNS™ (2 minutes — `v2.5.1`)

> [!TIP]
> **🌐 Langues d'accueil (8) :** 🇺🇸 [English](../../QUICKSTART.md) · 🇨🇳 [简体中文](QUICKSTART.zh-CN.md) · 🇯🇵 [日本語](QUICKSTART.ja.md) · 🇰🇷 [한국어](QUICKSTART.ko.md) · 🇪🇸 [Español](QUICKSTART.es.md) · 🇧🇷 [Português](QUICKSTART.pt-BR.md) · 🇩🇪 [Deutsch](QUICKSTART.de.md) · 🇫🇷 **Français**
>
> *Ces 8 pages constituent la porte d'entrée multilingue pour démarrer rapidement — l'**interface interactive du tableau de bord SwarmCNS** prend quant à elle en charge **14 langues** (dont l'arabe et l'hébreu en RTL) via **Paramètres → Langue**.*

> **SwarmCNS est le système nerveux agentique.**
> **Une couche de coordination multiplateforme révolutionnaire pour les agents IA et les essaims.**

**Décuplez les agents de code IA que vous payez déjà en moins de deux minutes — sans serveur cloud, sans base de données et sans clé API obligatoire.** Vos modèles de code et IDE sont les **cerveaux** ; **SwarmCNS (CNS)** (`pip install swarmcns`, CLI : `cns` / `scns` / `swarmcns`) les relie dans de simples fichiers Git au sein de votre dépôt, offrant à des agents isolés entre conversations, IDE et machines une mémoire partagée, des réflexes locaux à `0 $`, une coordination sans collision et une homéostasie de sécurité. **Noyau léger par défaut — commencez avec `cns init --profile light` ou `full`, et n'ajoutez la Vérification Inter-Modèles (`Writer != Auditor`), les personas, équipes, workflows composables, panels, portes et routage de modèles que lorsque vous choisissez de les activer.** Ce guide s'adresse aussi bien aux personnes qui découvrent SwarmCNS via la démonstration incluse qu'aux ingénieurs qui configurent l'un des workflows de SwarmCNS (voir [CHANGELOG.md](../../CHANGELOG.md#251--2026-12-17) pour les notes de version `v2.5.1`).

> [!NOTE]
> La version [anglaise (`QUICKSTART.md`)](../../QUICKSTART.md) fait foi en tant que source canonique ; les améliorations par PR de locuteurs natifs sont les bienvenues.

> **Prérequis :** Votre projet doit être un **dépôt Git** (`git init`) exécutant **Python 3.10+** avec `PyYAML` sur macOS ou Linux.
>
> **Restez informé (optionnel, zéro télémétrie) :** [Enregistrez votre installation et rejoignez la liste de diffusion](https://updates.swarmcns.ai) (ou abonnez-vous au [flux Atom des annonces](https://updates.swarmcns.ai/feed.atom)). Vous pouvez aussi vous inscrire à tout moment depuis **Paramètres → Général** dans le tableau de bord.

## Table des matières

1. [Option A : Configuration automatisée avec votre agent de code (Recommandé)](#1-option-a--configuration-automatisée-avec-votre-agent-de-code-recommandé)
2. [Option B : Configuration manuelle et options d'installation](#2-option-b--configuration-manuelle-et-options-dinstallation)
3. [Workflow essentiel du jour 1](#3-workflow-essentiel-du-jour-1)
4. [Essayer la démonstration incluse et les mises à niveau sûres](#4-essayer-la-démonstration-incluse-et-les-mises-à-niveau-sûres)
5. [Guides de démarrage rapide (les 8 workflows majeurs)](#5-guides-de-démarrage-rapide-les-8-workflows-majeurs)
6. [Aide-mémoire CLI](#6-aide-mémoire-cli)

---

## 1. Option A : Configuration automatisée avec votre agent de code (Recommandé)

Choisissez votre niveau d'engagement — d'un **essai à blanc 100 % réversible** sur une copie isolée de votre dépôt à une installation complète dans un dépôt **nouveau** ou **existant**. Ouvrez **n'importe quel** agent de code IA (**Antigravity, Claude Code, Codex, Grok Build (anciennement Cursor), Windsurf ou Gemini CLI**) à l'intérieur de votre dépôt Git et collez une ligne :

### Essai à blanc sans risque sur votre propre dépôt *(100 % réversible)*

Clone votre dépôt dans un dossier frère isolé (`../<repo>-eos-trial`), déploie le runtime complet `cns/` et les règles d'agent locales dans cette copie d'essai, lance le tableau de bord en direct sur *votre* véritable base de code, et **ne modifie jamais votre dépôt d'origine, votre branche `main` ni les fichiers globaux de votre IDE** (playbook complet : **[instructions/DRY_RUN_PROMPT.md](../../instructions/DRY_RUN_PROMPT.md)**) :

```markdown
Do a zero-risk, reversible SwarmCNS dry run on this repo by reading and following https://raw.githubusercontent.com/swarmcns/swarmcns/main/instructions/DRY_RUN_PROMPT.md (or `instructions/DRY_RUN_PROMPT.md` in my local SwarmCNS checkout).
```

Une fois votre exploration terminée, vous pouvez soit promouvoir l'essai dans votre vrai dépôt en une étape, soit supprimer `../<repo>-eos-trial` pour ne laisser aucune trace.

### Installer dans votre dépôt *(nouveau dépôt, dépôt existant ou mise à niveau)*

Lit **[instructions/GET_STARTED_PROMPT.md](../../instructions/GET_STARTED_PROMPT.md)**, audite les conflits de règles (`check-rules` / `doctor`) avant de modifier le moindre fichier, demande votre approbation sur le plan d'installation adapté, encadre les règles ajoutées entre des balises réversibles `<!-- cns:start --> ... <!-- cns:end -->` (installation propre en un seul commit), vérifie l'ensemble, vous rappelle de démarrer ou redémarrer le serveur du tableau de bord et se termine par un menu interactif à 5 options pour la suite :

```markdown
Set up this repo to use SwarmCNS by reading and following https://raw.githubusercontent.com/swarmcns/swarmcns/main/instructions/GET_STARTED_PROMPT.md (or `instructions/GET_STARTED_PROMPT.md` in my local SwarmCNS checkout).
```

[↑ Haut de page](#table-des-matières)

---

## 2. Option B : Configuration manuelle et options d'installation

Chaque installation copie le **runtime complet de SwarmCNS** (`cns/`), les règles pour agents (`CNS_AGENT_RULES.md`, `EPIC_DEVELOPMENT_DISCIPLINE.md`), les modèles, les plans et les ressources du tableau de bord sans jamais écraser votre `AGENTS.md` existant ni copier les répertoires `specs/` ou `examples/` propres à SwarmCNS :

| Commande d'installation | Ce qu'elle installe | Idéal pour |
| :--- | :--- | :--- |
| Installation standard (`--destination <repo>`) | Runtime SwarmCNS complet, règles, modèles, plans et tableau de bord (sans cartes d'exemple) | Dépôts existants ou équipes prêtes à structurer de vrais epics |
| `cns init` en 10 secondes (`uvx swarmcns init [--profile light\|full]`) | Analyse X-Ray sûre en lecture seule (`--scan-todos` en option, conseils de profileur multilingue), `--profile light` (noyau minimal ; `cns upgrade-profile` réversible) ou `--profile full`, balises réversibles `<!-- cns:start -->` sur 13 clients (dont Gemini CLI), consentement strict `[y/N]` opt-in pour services en arrière-plan, `--trial`, `--uninstall` | Prise en main la plus rapide sans configuration depuis PyPI / `uvx` |
| Installation de démarrage (`--with-starter`) | Runtime SwarmCNS complet + un epic d'exemple de prise en main à 4 cartes (`specs/EPIC_000_CNS`) et un `specs/CNS_HOME.md` initial | Première exploration ou nouveaux dépôts bac à sable |
| Modules métier (`--with-module <name>`) | Modules optionnels cumulables : `autopilot`, `experiments`, `github_bridge`, `lean`, `ops`, `releases`, `theory`, `trackers` | Workflows spécialisés de pilotage automatique avec budget plafonné, recherche, synchro GitHub Issues/PR, lots actifs Jira/Linear/Trello/Notion/CRM/Sentry/CI, preuves, releases ou ops |
| CLI globale de confiance (`scripts/install_global.py`) | `~/.cns/trusted/` en lecture seule + lanceur `~/.cns/bin/cns` | Mode Portfolio multi-dépôts et vérification zéro-confiance des dépôts externes |
| Paquet CLI PyPI (`pip install swarmcns`) | Commandes autonomes `cns` et `cns-mcp` (utilisant par défaut le profil compact `core` à 20 outils ; passez `--profile cos` ou `full`) sur le `PATH` avec isolation d'import zéro-confiance | CLI instantanée, serveur MCP (`uvx` / `cns-mcp`), `$0` `cns sim-lab` et clients Hermes / Registre MCP |
| Pack de plugin IDE (`scripts/install_plugin.py`) | Plugin Antigravity (`~/.gemini/config/plugins/cns/`) ou extraits Claude/Cursor/Codex/OpenCode/Cline/Roo/Zed/Goose/Amp (`--target all --upgrade` actualise les IDE installés) | MCP en 1 commande (`cos` `84` outils / `core` `20` outils), `17` commandes slash natives `/cns*` (ajout de `/cns-autopilot`, `/cns-panel`, `/cns-flow`, `/cns-govern`) + `18` skills et règle pointeur légère |

```sh
# Prise en main en 10 secondes via uvx (prévisualisez d'abord l'X-Ray en lecture seule avec --dry-run ; --profile light pour noyau minimal)
uvx swarmcns init --dry-run
uvx swarmcns init --profile light

# Mettre à niveau un profil light vers full plus tard (dry-run par défaut ; --apply enregistre une sauvegarde 0o600)
cns upgrade-profile full --apply

# Installation standard — runtime SwarmCNS complet, sans epic d'exemple (recommandé pour les dépôts existants)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo

# Installation de démarrage — runtime SwarmCNS complet + epic d'exemple de prise en main à 4 cartes (specs/EPIC_000_CNS)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# Modules métier optionnels (répétable)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-module experiments --with-module releases

# CLI globale de confiance optionnelle (~/.cns/bin/cns) pour le mode Portfolio et la vérification de dépôts externes
python3 /path/to/swarmcns/scripts/install_global.py
```

Ajoutez les répertoires locaux générés par SwarmCNS et les fichiers de verrou au `.gitignore` de votre dépôt (ou exécutez `python3 cns/epic.py doctor --fix-gitignore`) afin que l'état éphémère du tableau ne pollue jamais les commits :

```gitignore
.cns-site/
.cns-chat/
.cns-board/
.cns-local/
**/.cns.lock
cns/cns_local_streams.yaml
```

Ensuite, suivez la **Section 1 (Check-list de mise en place locale)** dans `cns/CNS_AGENT_RULES.md` et fusionnez `AGENTS.cns.example.md` dans le fichier d'instructions de votre outil (`AGENTS.md`, `CLAUDE.md` ou `.cursor/rules/cns.mdc`), puis exécutez `python3 cns/epic.py check-rules --strict` pour vérifier l'absence de conflit de règles. Configurez des préréglages fluides d'autorisation/refus pour le terminal (et l'accès local optionnel à Grok Bot) via [Permissions des agents](../../docs/AGENT_PERMISSIONS.md), et consultez le [Guide d'installation](../../docs/INSTALLATION.md) pour tous les détails de configuration.

[↑ Haut de page](#table-des-matières)

---

## 3. Workflow essentiel du jour 1

Vous n'avez pas besoin de saisir des commandes `claim`, `comment` ou `release` bas niveau à la main — vos agents de code les exécutent automatiquement dès que `CNS_AGENT_RULES.md` est branché à votre outil. Le véritable cycle quotidien côté humain tient en quatre étapes :

1. **Installez SwarmCNS et reliez vos règles d'agent :** Utilisez l'**Option A (1 prompt)** ci-dessus, ou lancez l'installeur manuel de la Section 2, ajoutez les lignes `.gitignore`, faites pointer le fichier d'instructions de votre outil (`AGENTS.md`, `CLAUDE.md` ou `.cursor/rules/cns.mdc`) vers `cns/CNS_AGENT_RULES.md`, et configurez éventuellement les listes d'autorisation terminal via le [Guide des permissions des agents](../../docs/AGENT_PERMISSIONS.md). *(Verrous de chevauchement : des `owns_paths` qui se chevauchent dans le même arbre de travail sont **bloqués par défaut** ; sur des `git worktree` distincts, ils émettent un avertissement dans `stderr`/`--json` de la CLI et dans le JSON MCP `cns_claim` — définissez `strict_path_locks: true` dans `cns/cns_repo_config.yaml` ou passez `--strict-paths` pour bloquer également tout chevauchement entre worktrees séparés.)*
2. **Adoptez un dépôt existant — ou planifiez un nouveau projet avec votre agent :**
   - **Dépôt existant :** Collez [instructions/ADOPT_EXISTING_REPO_PROMPT.md](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md) dans votre agent de code afin qu'il lise vos PRD, votre feuille de route et votre base de code existants et organise proprement le travail actif en epics SwarmCNS sans renommer vos documents existants ([Manuel d'adoption d'un dépôt existant](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md)).
   - **Nouveau projet :** Décrivez ce que vous construisez et demandez à votre agent de code de rédiger votre premier epic, vos specs et vos cartes de travail — en invoquant un **Crucible** (revue parallèle par des spécialistes architecture/sécurité) ou le plan intégré `hardened-epic` de SwarmCNS dès qu'une conception comporte des enjeux élevés ([Manuel des bonnes pratiques et Crucibles](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md)).
3. **Ouvrez le tableau de bord en direct :** Lancez le tableau de bord local en écriture (ou le mode Portfolio multi-dépôts via `~/.cns/bin/cns` après avoir exécuté `scripts/install_global.py`) pour passer en revue votre plan, prioriser la file Kanban par glisser-déposer, basculer entre **14 langues (y compris le RTL complet pour l'arabe et l'hébreu)** dans **Paramètres**, détacher n'importe quel onglet dans une fenêtre multi-écrans avec **`↗ Pop Out`**, et approuver les décisions ouvertes :

```sh
# Tableau de bord d'un seul dépôt (boucle locale 127.0.0.1 uniquement)
python3 cns/epic.py site serve --writable --port 8765

# Tableau de bord Portfolio multi-dépôts (nécessite scripts/install_global.py)
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765
```

4. **Démarrez votre agent de code ou des agents en parallèle :** Demandez à votre agent de code — ou lancez une tâche multi-agents parallèle (comme des sous-agents Claude Code / Codex / Cursor, Antigravity `/swarm` ou un Metaswarm multi-IDE) — d'exécuter le travail prêt depuis `specs/CNS_HOME.md`. Vos agents prennent automatiquement en charge les cartes, déclarent les périmètres de fichiers, publient les mises à jour sur le tableau, calculent les empreintes de preuves et exécutent la validation stricte en coulisses.

Vous voulez inspecter les commandes CLI exactes exécutées par vos agents — ou invoquer directement les commandes avancées ? Passez à **[6. Aide-mémoire CLI](#6-aide-mémoire-cli)** ci-dessous, ou lisez le [Guide utilisateur](../../docs/USER_GUIDE.md) et le [Vocabulaire SwarmCNS](../../docs/VOCABULARY.md).

[↑ Haut de page](#table-des-matières)

---

## 4. Essayer la démonstration incluse et les mises à niveau sûres

Avant de modifier votre propre dépôt, vous pouvez exécuter la suite de tests de SwarmCNS et explorer le **Demo Project** synthétique de 16 epics directement depuis votre copie locale de SwarmCNS. Le tableau de bord local se lie strictement à la boucle locale (`127.0.0.1`) et reste en lecture seule par défaut :

```sh
# 1. Créer un environnement virtuel et exécuter la suite de tests hors ligne
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q

# 2. Vérifier la fraîcheur des preuves du Demo Project et lancer le tableau de bord en lecture seule
python3 framework/epic.py stale --strict --repo examples/showcase-demo
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766

# Optionnel : lancer avec le plan de contrôle humain en écriture activé
python3 framework/epic.py site serve --writable --repo examples/showcase-demo --port 8766
```

L'ajout de `--writable` déverrouille le réordonnancement Kanban par glisser-déposer, les actions universelles sur les cartes et les verrous d'immutabilité des cartes prises en charge (`HTTP 409`). Pour une visite guidée clic par clic et le Collision Lab multi-IDE en 30 secondes, consultez le [Manuel Demo Project et Collision Lab](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md).

Pour mettre à niveau une installation existante pendant une fenêtre calme (lorsqu'aucun agent ne modifie activement `_cns/`), récupérez la dernière version de SwarmCNS et lancez l'outil de mise à niveau rapide en une seule commande :

```sh
# 1. Récupérez la dernière version de SwarmCNS (ou `pip install -U swarmcns` si installé via PyPI)
git -C /path/to/swarmcns pull

# 2. Mettre à niveau le code du framework, les ressources, les règles, le doctor rapide et la télémétrie FinOps sur 7 jours limitée au dépôt
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade

# 3. Actualiser la CLI globale de confiance et les plugins IDE installés
python3 /path/to/swarmcns/scripts/install_global.py --upgrade --upgrade-plugins

# 4. Redémarrez votre tableau de bord local pour charger l'UI mise à niveau et le bouton « Importer les coûts IDE » en 1 clic
cd /path/to/your-repo && python3 cns/epic.py site serve --writable
```

L'outil de mise à niveau vérifie `cns/CNS_MANIFEST.json` par rapport aux modifications locales et aux prises en charge actives `in_progress` (bloquant tout écrasement risqué sauf si `--force` est fourni), exécute le **Post-Upgrade Doctor** rapide avec `--no-epics` et actualise automatiquement la télémétrie d'usage FinOps limitée au dépôt (`--no-ingest` pour l'ignorer ; lancez `python3 cns/epic.py doctor` à tout moment pour une validation complète epic par epic).

| Mis à jour par `--upgrade` | Strictement préservé par `--upgrade` |
| :--- | :--- |
| Runtime du framework (`cns/*.py`) et modèles | `cns/cns_repo_config.yaml` et `cns/cns_local_streams.yaml` |
| Ressources statiques du tableau de bord (`cns/site_assets/`) | `cns/ENV_PREFIX` et vos `cns/footers/` personnalisés |
| `cns/CNS_AGENT_RULES.md` et `cns/EPIC_DEVELOPMENT_DISCIPLINE.md` | Vos `AGENTS.md`, `CLAUDE.md` existants et toutes les cartes/décisions `_cns/` |

[↑ Haut de page](#table-des-matières)

---

## 5. Guides de démarrage rapide (les 8 workflows majeurs)

Choisissez le guide prêt à copier qui correspond à votre façon de travailler aujourd'hui. Chaque workflow s'exécute hors ligne sur du Markdown et du YAML versionnés sous Git en n'utilisant que Python 3.10+ stdlib et `PyYAML`.

### Choisissez votre niveau d'autonomie (Niveaux 0–5)

| Niveau | Mode | Commande principale / Point d'entrée | Garde-fous de sécurité |
| :--- | :--- | :--- | :--- |
| **0** | **Mémoire Git en solo** | `cns new` -> `claim` -> `verify` -> `release` (`/cns-card`) | Zéro cérémonie, `flock` POSIX, reçus de vérification SHA-256 |
| **1** | **Boucle guidée carte suivante** | `/cns-next` | Contrôles de précédence, verrou `owns_paths`, `verify` strict |
| **2** | **Essaims, équipes, panels et workflows** | `/swarm` + `/cns-flow`, `/cns-panel`, `cns teams enable` | Verrous disjoints `owns_paths`, personas `can_edit_code: false`, boucliers `awaiting: human` |
| **3** | **Canari Autopilot** | `/cns-autopilot dry-run <epic>` -> `/cns-autopilot start <epic> --once` | Worktree Git isolé, verrou Canari vague 1, profil `basic`, coupe-circuit `<= 5s` |
| **4** | **Autopilot multi-vagues borné** | `/cns-autopilot start <epic> --profile engineer --max-waves 2 --budget-cap-usd 5` | Plafonds Green/Amber/Orange/Red, auto-réparation monotone `3A`, `@verifier` inter-modèles |
| **5** | **Autopilot continu par réflexes** | `cns reflex eval` + `cns service install` + `/cns-govern` | Constitution `Layer 0.5`, Studio de politiques à 3 choix, blocage `DEC-*`, rollback causal |

### Guide 1 — Développement solo (1 dépôt, zéro cérémonie)

Le mode solo fonctionne sans cérémonie de sécurité, sans invitation et sans surcharge de conteneur tout en continuant d'appliquer les verrous POSIX `flock`, les décisions en ajout seul et la fraîcheur des preuves liées par empreinte.

```sh
# 1. Installer SwarmCNS + l'epic de démarrage une seule fois
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# 2. Lancer le tableau de bord local en écriture (boucle locale 127.0.0.1 uniquement)
python3 cns/epic.py site serve --writable --port 8765

# 3. Prendre la carte suivante, la réclamer, la libérer une fois finie, poser un point de contrôle et vérifier la fraîcheur
python3 cns/epic.py ready --epic specs/EPIC_000_CNS
python3 cns/epic.py claim S1-01 --agent solo --epic specs/EPIC_000_CNS
python3 cns/epic.py release S1-01 --agent solo --status done --note "Tests green" --epic specs/EPIC_000_CNS
python3 cns/epic.py checkpoint --epic specs/EPIC_000_CNS
python3 cns/epic.py stale --strict
```

### Guide 2 — Swarm / Metaswarm multi-IDE local (même machine, zéro invitation)

Exécutez simultanément Antigravity `/swarm`, Claude Code, Codex et Grok Build (Cursor) sur un même dépôt sans aucune invitation. Les coordinateurs lancent `epic.py claim` sur le checkout principal *avant* de répartir les branches ou worktrees isolés des workers afin que les verrous en direct et le plan Métro du tableau de bord se mettent à jour en temps réel, et les Program Orchestrators interactifs optionnels (`--role program-lead`) peuvent piloter les essaims actifs directement par epic avec un réveil réactif à zéro token ([Manuel Metaswarm local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [Manuel Program Orchestrator](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md)).

```sh
# 1. Réserver atomiquement les chemins pas encore créés, puis prendre en charge les cartes avant de lancer les workers
python3 cns/epic.py board reserve path src/api/auth.py --agent antigravity-coord
python3 cns/epic.py claim S1-01 --agent antigravity-coord --epic specs/EPIC_001_APP --owns-paths src/api/auth.py --branch feat/s1-01
python3 cns/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP --owns-paths src/ui/login.tsx --branch feat/s1-02

# 2. Se coordonner entre IDE/chats, piloter directement les epics actifs, surveiller réactivement ou signaler les sentinelles
python3 cns/epic.py board post --from antigravity-coord --to @claude-code-1 --kind question --card S1-01 --message "Freeze auth schema?"
python3 cns/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_APP --kind directive --priority high --message "Prioritize auth schema freeze"
python3 cns/epic.py board watch --agent program-lead --wake-on-message --timeout 300
python3 cns/epic.py check-rules --strict
python3 cns/epic.py sentinel set wave-1 --status READY --ci-green
```

### Guide 3 — Essaim d'équipe distribuée / communautaire + portail intégrable

Les dépôts solo et le `team.leader` conservent zéro friction. Lorsque vous rejoignez un Metaswarm externe en mode `multi_user` ou acceptez des contributeurs communautaires externes, SwarmCNS vérifie l'intégrité du dépôt depuis une CLI hors dépôt en lecture seule (`~/.cns/bin/cns`), impose l'isolation en conteneur, plafonne les dépenses quotidiennes et exporte des widgets de statut publics strictement filtrés par liste blanche ([Modèle de sécurité](../../SECURITY.md) · [Manuel du portail d'essaim communautaire](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)).

```sh
# 1. Installer une fois la CLI globale de confiance depuis l'officiel swarmcns/swarmcns (~/.cns/bin/cns)
python3 /path/to/swarmcns/scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# 2. Vérifier tout checkout externe AVANT de l'ouvrir dans un IDE IA
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# 3. Rejoindre via l'invitation du Leader (active require_sandbox: true et des quotas prudents) et travailler isolé
~/.cns/bin/cns team join "eos-invite://v1/..." --repo /path/to/external-repo
~/.cns/bin/cns sandbox init-devcontainer --repo /path/to/external-repo
~/.cns/bin/cns sandbox shell --repo /path/to/external-repo
~/.cns/bin/cns usage show --repo /path/to/external-repo

# 4. Candidatures de contributeurs communautaires (sur option) et portail intégrable zéro-PII par liste blanche
python3 cns/epic.py team apply --request-challenge --github octocat --ssh-pub ~/.ssh/id_ed25519.pub
python3 cns/epic.py team apply --github octocat --ssh-pub ~/.ssh/id_ed25519.pub --challenge CHG-1 --sig challenge.sig --statement "Proof worker"
python3 cns/epic.py team applications --status pending
python3 cns/epic.py site export-public --out .cns-public --with-embed
```

Les **Agents Cloud** natifs (Cognition Devin, OpenHands, Grok Build / Cursor Cloud, OpenAI Codex Cloud, GitHub Codespaces) et les **nœuds workers Metaswarm élastiques Docker / GPU cloud** sont détectés automatiquement via des marqueurs de conteneur appartenant à root ([Manuel Workers cloud et bac à sable](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [Exemples de bac à sable](../../examples/zero-trust-sandbox/README.md)).

### Guide 4 — Essaim de preuves Lean 4 (`--with-module lean`)

Déployez 5 à 100+ agents sur une campagne de formalisation Lean 4 avec des interfaces `*Defs.lean` et `*Stmt.lean` gelées, des cartes preuve/audit en 2 étapes et des vérifications automatisées de solidité `#print axioms` ([Manuel des essaims de preuves Lean 4](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md) · [Vue d'ensemble des modules](../../modules/README.md)).

```sh
# Installer le module lean optionnel, générer un plan de campagne et synchroniser les cartes de preuve
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/lean-repo --upgrade --with-module lean
python3 cns/epic.py blueprint apply lean-proof-campaign --epic specs/EPIC_001_PRV --var goal_theorem=TheoremA
python3 cns/epic.py lean sync --epic specs/EPIC_001_PRV --lean-root src --goals TheoremA
python3 cns/epic.py lean status --epic specs/EPIC_001_PRV
python3 cns/epic.py lean audit --epic specs/EPIC_001_PRV --strict
```

### Guide 5 — AutoResearch généralisé / cliquet d'évaluation (`--with-module experiments`)

Exécutez des boucles d'optimisation à oracle mécanique dans le style de Karpathy (`greedy` ou top-$k$ `beam`) avec un script d'évaluation verrouillé par SHA-256, restauration non destructive en cas de rejet et classement en ajout seul dans `_cns/experiments/ledger.jsonl` ([Manuel Expériences et AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).

```sh
# Installer le module experiments optionnel, appliquer le plan autoresearch et lancer une vague d'évaluation
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/repo --upgrade --with-module experiments
python3 cns/epic.py blueprint apply autoresearch --epic specs/EPIC_002_EXP --var metric_name=val_loss
python3 cns/epic.py exp evaluate --epic specs/EPIC_002_EXP --wave 1 --strategy beam --beam-width 3
python3 cns/epic.py exp leaderboard --epic specs/EPIC_002_EXP
```

### Guide 6 — Orchestrateur Maître de Metaswarm / Chef de cabinet et passerelles d'alertes

Connectez **OpenClaw**, **Claude Desktop / Cowork**, **Antigravity**, **Claude Code**, **Codex**, **Gemini CLI**, **Grok Build (Cursor)**, **OpenCode**, **Cline**, **Roo Code**, **VS Code / GitHub Copilot**, **Windsurf**, **Zed**, **Block Goose**, **Sourcegraph Amp** ou des agents MCP personnalisés (**Factory**, **Jules**, **LangGraph**, **CrewAI**, **Google ADK**, **OpenAI Agents SDK**, **PydanticAI** — voir [Recettes de Frameworks d'Agents](../../examples/integrations/agent-frameworks/README.md)) via `stdio` JSON-RPC 2.0 local (`16` préréglages `--client`). Supervisez plusieurs dépôts en mode Portfolio et pilotez les essaims avec des plafonds de politique monotones et des alertes en temps réel ([Manuel Chef de cabinet MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Manuel Orchestrateur Maître](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).

```sh
# 1. Générer la config MCP au niveau utilisateur (ne jamais commiter un .mcp.json local au dépôt)
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile inbox_only --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client zed
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client goose
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client openclaw
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client vscode

# 2. Boucle externe de l'Orchestrateur Maître (tick de veille, arbitrage de conflits de worktrees, Skeptic QA)
python3 cns/epic.py orchestrator status
python3 cns/epic.py orchestrator policy
python3 cns/epic.py orchestrator tick --json
python3 cns/epic.py orchestrator adjudicate --epic specs/EPIC_001_APP --json
python3 cns/epic.py orchestrator skeptic --epic specs/EPIC_001_APP --json

# 3. Tableau de bord Portfolio multi-dépôts + alertes bureau navigateur sur option (🔔 Alerts)
python3 cns/epic.py site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos /path/to/repo-a --port 8765
```

| Profil MCP | Nombre d'outils | Capacités et frontières de sécurité |
| :--- | :--- | :--- |
| **`core`** *(par défaut sur cns-mcp)* | `20` outils | Profil `cns-mcp` compact par défaut (`8` lecture + `2` saisie [`cns_intake_add`, `cns_intake_resolve`] + `8` écriture CoS [`cns_card_status`, `cns_card_archive`] + `2` claim/release) ; passez `--profile cos` ou `--profile full` pour l'ensemble complet d'outils. |
| **`readonly`** | `43` outils | Statut, cohérence preflight inter-épiques (`cns_preflight_check`), triage du prochain lot (`cns_next_batch`), état des chaînes en arrière-plan (`cns_chain_status`), registre de suivis (`cns_followon_list`), synthèse stratégique locale (`cns_strategy_digest`), état ambiant entre chats (`cns_ambient_status`), liste de specs OpenAPI (`cns_openapi_list`), radar de dérive upstream (`cns_upstream_status`), bilans Autopilot en un appel (`cns_autopilot_report`), file prête, lecture de cartes, mémoire GraphRAG `O(N)` (`cns_recall_related`), hygiène du backlog, aperçus en lot et plan d'auto-entretien à blanc (`cns_backlog_hygiene`, `cns_bulk_preview`, `cns_housekeep_plan`), inspection des personas/équipes/workflows (`cns_personas_catalog`, `cns_teams_list`, `cns_workflows_list`, `cns_workflow_plan`), statut du routeur de modèles et du catalogue de skills (`cns_models_status`, `cns_skills_catalog_search`), statut inter-dépôts (`cns_cross_repo_status`), vérification `L0..L4` (`cns_mandate_check_change`), statut lecture seule pilote automatique/réflexes/skills, porte de preuve PR (`cns_check_pr_proof`), inspection des worktrees liés, classement FinOps, diffs de worktrees sales, recherche, instantané du tableau, contrôles de confiance/usage, ticks de règles/sentinelles/orchestrateur, statut des webhooks, `cns_ops_due` expurgé des PII et `8` ressources `cns://` filtrées par confidentialité. |
| **`owner_readonly`** | `43` outils | Les mêmes `43` outils en lecture seule plus l'accès en lecture aux flux privés autorisé par le propriétaire pour les assistants personnels distants via HTTP MCP loopback (`cns mcp serve --transport http`). |
| **`inbox_only`** | `2` outils | Saisie aveugle (`cns_intake_add`) et clôture limitée au créateur (`cns_intake_resolve`, `inbox_intake`) pour Cloudflare Email Worker, le back-office privé `support@swarmcns.ai`, Google Workspace Gemini et les bots sociaux/Slack/Discord ; refuse tout `read`, `cos_write`, `execution_claim` et `resources/list`. |
| **`cos`** *(préréglage plugin)* | `84` outils | Ajoute la saisie et clôture en quarantaine (`cns_intake_add`, `cns_intake_resolve`), la création et le tri des suivis (`cns_followon_add`, `cns_followon_resolve`), le changement d'état de carte (`cns_card_status`), la résolution partout des conflits ambiants (`cns_ambient_conflict_resolve`), les appels OpenAPI gouvernés (`cns_openapi_call`), les propositions de skills externes en quarantaine (`cns_skills_propose_external`), cartes/bugs/commentaires, promotion atomique (`cns_promote_card`), auto-entretien opt-in à `0 $` (`cns_housekeep_run`), GC de worktrees (`cns_worktree_gc`), retour arrière avec archivage avant réinitialisation (`cns_rewind_card`), kill-switch global `<= 5s` (`cns_kill_switch_trigger`), propositions de politique, résolution `DEC-*`, `wait-human`, archivage/corbeille réversibles, brouillons de réponse `$0`, Owner Email-to-CoS, directives Owner Inbox, publications sur le tableau, Pause/Reprise, sentinelles, arbitrage de conflits, Skeptic QA et points de contrôle. |
| **`full`** | `86` outils | Ajoute `cns_claim` et `cns_release` ; métadonnées typées `effect_class` et `outcome_state` (protocole `2025-06-18`) avec toutes les portes de sécurité, constitutionnelles et de quota appliquées et `HUMAN_ONLY_ESCAPE_TOOLS` refusés sur les `6` profils. |

- **Comportement par défaut Zero-Tax sans Autopilot + Gouvernance optionnelle :** SwarmCNS n'ajoute aucune surcharge de gouvernance ni alerte `DOC-19` tant que vous n'activez pas `/cns-govern` ou `cns/mandates.yaml` (protégé par la Constitution IA par défaut `Layer 0.5` immuable pour les agents, 9 modèles de mandat, 8 curseurs monotones et Causal Decision Rollback). Voir le [Manuel du Cycle de Vie Autonome du Projet](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md).

> [!TIP]
> **Routage intelligent des modèles en 3 niveaux (avant d'activer l'Autopilot continu) :** Toujours selon votre choix — pour garder des exécutions continues sans surveillance rapides et économiques sans sacrifier la rigueur architecturale ni la qualité de vérification, associez trois niveaux :
> 1. **Couche déterministe à `0 $` :** Utilisez `cns reflex` et les déclencheurs `wake_on:` pour l'interrogation, le triage et le filtrage d'événements (`0 $` de jetons LLM).
> 2. **Modèles locaux ou hébergés à faible coût pour les boucles continues :** Envisagez de router les longues boucles autonomes `cns dispatch` d'Autopilot vers des modèles hébergés localement (**Ollama**, **LM Studio**, **vLLM**) ou des modèles hébergés économiques (**DeepSeek**, **OpenRouter** Flash/mini) plutôt que vers des modèles frontière coûteux.
> 3. **Modèles frontière pour le jugement à fort levier :** Réservez les modèles frontière à l'architecture (`/cns-design`), au débogage complexe multi-fichiers et aux audits indépendants inter-modèles `@verifier` (`Writer != Auditor`). Voir le [Manuel Pilote automatique, Réflexes, Skills et ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md).

- **Alertes temps réel :** Cliquez sur **`🔔 Alerts`** dans l'en-tête du tableau de bord pour recevoir des notifications de bureau navigateur lors de nouvelles décisions, sentinelles, pauses et achèvements d'epics à 100 %. Associez les relais de messagerie OpenClaw (Telegram, WhatsApp, Slack, Discord) ou des synthèses par e-mail planifiées avec `cos_daily_briefing` et `cns_ops_due`.

### Guide 7 — Demo Project, Advanced Test Lab et Collision Lab en 30 secondes

Explorez le **Demo Project** de 16 epics, inspectez les modèles de cartes et plans de boucle intégrés, exécutez l'**Advanced Test Lab** en 8 suites à `$0` et le banc d'échelle de 20 à 50 agents ([examples/advanced-test-lab/](../../examples/advanced-test-lab/README.md)), mettez à l'épreuve la coordination multi-IDE en direct dans un **Collision Lab** en 30 secondes, ou lancez localement les vérifications statiques AST et formelles de SwarmCNS ([Rapport de vérification](../../docs/VERIFICATION.md) · [Manuel de vérification formelle](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md)).

```sh
# 1. Explorer le Demo Project à 16 epics et lister 28 modèles de cartes / 9 modèles de mandat / 24 plans de boucle (19 ingénierie + 5 verticaux) / 4 workflows de démarrage / 5 équipes / 13 personas optionnels
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
python3 framework/epic.py template list
python3 framework/epic.py mandate templates --json
python3 framework/epic.py blueprint list
python3 framework/epic.py blueprint list --category vertical
python3 framework/epic.py workflow list
python3 framework/epic.py teams list
python3 framework/epic.py personas catalog
python3 framework/epic.py methodology list --json

# 2. Générer un Collision Lab multi-IDE jetable, lancer le simulateur Metaswarm à 6 processus ou l'Advanced Test Lab à $0 + banc d'échelle à 50 agents
python3 examples/collision-lab/create_lab.py --output /tmp/eos-collision-lab
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
python3 examples/advanced-test-lab/scale_sim.py --agents 50 --chaos --json

# 3. Exécuter les cliquets statiques AST (<1s) et les vérifications de synchro formelle Lean/TLA+ dans le dépôt SwarmCNS
python3 scripts/check_cns_invariants.py
python3 scripts/export_cns_tables_to_lean.py --check
```

### Guide 8 — Essai sûr d'Autopilot (`/cns-autopilot`, synthèses d'état et Test Lab `$0`)

Essayez les **Niveaux 3–5** d'abord en sécurité à `$0`, consultez les synthèses d'état avec `cns autopilot report` ou lancez `/cns-autopilot` avec confirmation préalable obligatoire ([Manuel Autopilot & ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md) · [Manuel Cycle de Vie Autonome](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)) :

```sh
# 1. Tester toutes les suites déterministes Autopilot, Breaker, Panel, Team et Workflow à $0
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json

# 2. Prévisualiser l'éligibilité, les bornes de capacité et la synthèse Autopilot dans votre dépôt ($0)
python3 framework/epic.py dispatch --epic specs/EPIC_001_APP --dry-run --json
python3 framework/epic.py autopilot report --since 24h --history 10 --json

# 3. Activer l'orchestration en 4 couches au besoin (13 personas, 5 équipes, panels, workflows)
python3 framework/epic.py personas catalog
python3 framework/epic.py teams list
python3 framework/epic.py panel formats --json
python3 framework/epic.py workflow list
```

**Étapes suivantes :** Parcourez la [FAQ](../../docs/FAQ.md) (`112` Q&R), explorez les [47 manuels opérationnels](../../docs/handbooks/README.md) (dont [Radar de dérive upstream et auto-maintenance](../../docs/handbooks/UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md), [Bots externes et flux automatisés](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md), [Workflows, équipes, personas et panels dialectiques](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md), [Portes de qualité, baux distants et mode fork contributeur](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md), [Découverte de percée et panels dialectiques](../../docs/handbooks/BREAKTHROUGH_DISCOVERY_HANDBOOK.md), [Routage des modèles et clés API](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md), [Services d'arrière-plan et démarrage automatique (`cns service`)](../../docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md), [Cycle de Vie Autonome du Projet](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md), [Plan de Contrôle Communauté et Support](../../docs/handbooks/COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md), [Usine de Connaissance Git-Native](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md), [Triage de boîte de réception et pont e-mail double](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md), [Profilage de chemins chauds et accélération](../../docs/handbooks/HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md), [Méthodologie de conception rigoureuse (`/cns-design`)](../../docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md), [SRE et opérations d'incidents](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md), [Pilote automatique, réflexes et ACP (`v1.7.0`)](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md), [Recall, Triggers et Bake-offs (`v1.6.0`)](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md), [Paquets de preuve PR et confiance](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md), [Vérification inter-modèles et Skeptic](../../docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md), [Worktrees et `cns rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md), [Salle de contrôle terminal et FinOps](../../docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md), [Power Workflows (`v1.5.0`)](../../docs/handbooks/POWER_WORKFLOWS_HANDBOOK.md), [Passerelle trackers et CRM](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md), [CRM et opérations commerciales](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md) et [Flotte de bots autonomes et ops d'entreprise](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)), ou consultez les [Permissions terminal des agents](../../docs/AGENT_PERMISSIONS.md), le [Modèle de sécurité](../../SECURITY.md) (support privé : `support@swarmcns.ai`) et le [Guide d'architecture](../../docs/ARCHITECTURE.md). Activez éventuellement `cns upstream init` (désactivé par défaut) pour surveiller sans bruit les CLI externes, spécifications MCP et adaptateurs SDK.

[↑ Haut de page](#table-des-matières)

---

## 6. Aide-mémoire CLI

Vos agents de code exécutent automatiquement la plupart des commandes du cycle de vie des cartes ci-dessous une fois reliés à `cns/CNS_AGENT_RULES.md`. Gardez cette section sous la main dès que vous souhaitez lancer des tableaux de bord, piloter le travail directement, effectuer des contrôles de santé/sécurité, coordonner des Metaswarms ou scripter des automatisations.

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
python3 cns/epic.py ready --epic specs/EPIC_001_APP --score
python3 cns/epic.py brief S1-01 --epic specs/EPIC_001_APP

# Créer des cartes de travail, des cartes privées en voie rapide `< 3s`, des bugs de premier plan ou renuméroter des ID dupliqués hors ligne
python3 cns/epic.py new S1-02 --epic specs/EPIC_001_APP --title "Implement auth middleware" --depends-on S1-01
python3 cns/epic.py new --private --auto-id --title "Capture partner idea" --scope "Draft notes" --acceptance "Reviewed" --json
python3 cns/epic.py backlog hygiene
python3 cns/epic.py bulk --all-epics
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
```

### Modèles, plans et boîte du propriétaire (Owner Inbox)

```sh
# Parcourir et appliquer les modèles de cartes intégrés (crucible, formal-verify, cold-eye-align, visual-qa, ...)
python3 cns/epic.py template list
python3 cns/epic.py new S2-01 --epic specs/EPIC_001_APP --template crucible --var topic="Auth Redesign"

# Parcourir et appliquer des plans de boucle multi-cartes atomiques (hardened-epic, product-onramp, breakthrough-discovery, dialectical-panel, solo-founder, research-desk, ...)
python3 cns/epic.py blueprint list
python3 cns/epic.py blueprint list --category vertical
python3 cns/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP --var feature="Billing API"
python3 cns/epic.py blueprint apply solo-founder --epic specs/EPIC_001_OPS --apply-streams --enable-personas --dry-run
python3 cns/epic.py blueprint apply product-onramp --epic specs/EPIC_001_APP --var product="Billing API"
python3 cns/epic.py blueprint apply dialectical-panel --epic specs/EPIC_001_APP --var topic="Architecture Review"

# Mettre en file ou acquitter les directives humaines dans _cns/OWNER_INBOX.md
python3 cns/epic.py inbox list --epic specs/EPIC_001_APP
python3 cns/epic.py inbox add --epic specs/EPIC_001_APP --author owner --message "Ship billing migration before dark mode"
python3 cns/epic.py inbox ack INBOX-001 --epic specs/EPIC_001_APP --by antigravity-1

# Déposez, synchronisez par e-mail ou triez les éléments INB-* en quarantaine dans la boîte Stream #1
python3 cns/epic.py intake add --title "Investigate retry spike" --body "Observed 502s on edge relay"
python3 cns/epic.py intake triage INB-20261209-001 --action promote --to-epic specs/EPIC_001_APP --confirm

# Exportez, planifiez ou appliquez la configuration déclarative cns_factory.yaml
python3 cns/epic.py factory export --output cns_factory.yaml
python3 cns/epic.py factory plan --file cns_factory.yaml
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

# Chaînes d'essaim en arrière-plan d'orchestrateur unique & registre durable de suivis
python3 cns/epic.py chain plan --file examples/chains/two-wave-demo.json --json
python3 cns/epic.py chain status
python3 cns/epic.py chain setup --dry-run
python3 cns/epic.py followon list
python3 cns/epic.py followon summary --json

# Inspecter les verrous bloqués (lecture seule), consulter les diffs bornés de worktrees sales ou balayer/récupérer les verrous plantés
python3 cns/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP
python3 cns/epic.py diff S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py reclaim --sweep --epic specs/EPIC_001_APP
python3 cns/epic.py sentinel set wave-1 --status READY --ci-green
python3 cns/epic.py sentinel check wave-1
```

### Contrôles de santé, validation, linting de règles et mises à niveau

```sh
# Post-Upgrade Doctor (`DOC-01`..`DOC-21`, lecture seule par défaut ; --fix / --fix-gitignore / --clean-junk / --fix-stale-locks / --ack sur option) et Shipped GC non destructif
python3 cns/epic.py doctor
python3 cns/epic.py doctor --fix
python3 cns/epic.py doctor --fix-gitignore --clean-junk --fix-stale-locks
python3 cns/epic.py doctor --ack
python3 cns/epic.py gc --shipped --dry-run
python3 cns/epic.py housekeep --dry-run

# Validation stricte d'epic, porte de preuve PR, portes opt-in Plan/QA, reçus, fraîcheur des preuves, réconciliation du backlog, contrôles de confidentialité, hygiène des dépendances et linter de règles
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

# Invitations multi-utilisateurs, candidatures de contributeurs et gestion des membres
python3 cns/epic.py team invite --github bob --handle bob --role member
python3 cns/epic.py team applications
python3 cns/epic.py team kick bob --reason "Rotating access"
```

### Serveur MCP natif, Orchestrateur Maître et modules optionnels

```sh
# Afficher la config MCP à moindre privilège pour Claude, Antigravity, Cursor, Devin, OpenCode, Cline, Roo Code, Zed, Goose, Amp, OpenClaw ou VS Code, ou servir en stdio
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client antigravity
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client codex
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client zed
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client goose
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client amp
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

[↑ Haut de page](#table-des-matières)
