<!-- cns-i18n-source: QUICKSTART.md -->
<!-- cns-i18n-source-sha256: 40841380aa1fdc360a3f1b18f8272b27ee4391c794f9f9356a1aeab866fedc54 -->

# Início rápido do SwarmCNS™ (2 minutos — `v2.5.1`)

> [!TIP]
> **🌐 Idiomas de acesso rápido (8):** 🇺🇸 [English](../../QUICKSTART.md) · 🇨🇳 [简体中文](QUICKSTART.zh-CN.md) · 🇯🇵 [日本語](QUICKSTART.ja.md) · 🇰🇷 [한국어](QUICKSTART.ko.md) · 🇪🇸 [Español](QUICKSTART.es.md) · 🇧🇷 **Português** · 🇩🇪 [Deutsch](QUICKSTART.de.md) · 🇫🇷 [Français](QUICKSTART.fr.md)
>
> *Estas 8 páginas são a porta de entrada multilíngue para começar rapidamente — a própria **UI interativa do Painel do SwarmCNS** oferece suporte a **14 idiomas** (incluindo RTL para árabe e hebraico) em **Configurações (Settings) → Idioma**.*

> **O SwarmCNS é o sistema nervoso agêntico.**
> **Uma camada inovadora de coordenação multiplataforma para agentes de IA e enxames.**

**Potencialize em menos de dois minutos os agentes de programação com IA pelos quais você já paga — com zero servidor na nuvem, zero banco de dados e zero chaves de API obrigatórias.** Seus modelos de código e IDEs são os **cérebros**; o **SwarmCNS (CNS)** (`pip install swarmcns`, CLI: `cns` / `scns` / `swarmcns`) os conecta em arquivos Git simples dentro do seu repositório, oferecendo a agentes isolados entre chats, IDEs e máquinas memória compartilhada, reflexos locais de `$0`, coordenação à prova de colisões e homeostase de segurança. **Núcleo enxuto por padrão — comece com `cns init --profile light` ou `full`, e adicione Verificação Cruzada entre Modelos (`Writer != Auditor`), personas, equipes, fluxos de trabalho componíveis, painéis, portões e roteamento de modelos somente quando optar por ativar.** Este guia atende tanto avaliadores de primeira viagem experimentando a vitrine incluída quanto engenheiros configurando qualquer um dos fluxos de trabalho do SwarmCNS (veja [CHANGELOG.md](../../CHANGELOG.md#251--2026-12-17) para notas da versão `v2.5.1`).

> [!NOTE]
> A versão em [inglês (`QUICKSTART.md`)](../../QUICKSTART.md) é a fonte canônica de referência; contribuições via PR de falantes nativos são bem-vindas.

> **Pré-requisito:** Seu projeto precisa ser um **repositório Git** (`git init`) executando **Python 3.10+** com `PyYAML` no macOS ou Linux.
>
> **Fique atualizado (opcional, zero telemetria):** [Registre sua instalação e entre na lista de e-mails](https://updates.swarmcns.ai) (ou assine o [feed Atom de anúncios](https://updates.swarmcns.ai/feed.atom)). Você também pode se registrar a qualquer momento em **Configurações → Geral** no Painel.

## Índice

1. [Opção A: Configuração automatizada com seu agente de programação (Recomendado)](#1-opção-a-configuração-automatizada-com-seu-agente-de-programação-recomendado)
2. [Opção B: Configuração manual e opções de instalação](#2-opção-b-configuração-manual-e-opções-de-instalação)
3. [Fluxo de trabalho essencial do Dia 1](#3-fluxo-de-trabalho-essencial-do-dia-1)
4. [Testar a vitrine incluída e atualizações seguras](#4-testar-a-vitrine-incluída-e-atualizações-seguras)
5. [Guias de início rápido (todos os 8 principais fluxos de trabalho)](#5-guias-de-início-rápido-todos-os-8-principais-fluxos-de-trabalho)
6. [Folha de referência da CLI](#6-folha-de-referência-da-cli)

---

## 1. Opção A: Configuração automatizada com seu agente de programação (Recomendado)

Escolha seu nível de conforto — de um **dry run 100% reversível** em uma cópia isolada do seu repositório até uma configuração completa em um repositório **novo** ou **existente**. Abra **qualquer** agente de programação de IA (**Antigravity, Claude Code, Codex, Grok Build (antigo Cursor), Windsurf ou Gemini CLI**) dentro do seu repositório Git e cole uma linha:

### Dry Run sem risco no seu próprio repositório *(100% reversível)*

Clona seu repositório em uma pasta irmã isolada (`../<repo>-eos-trial`), conecta todo o runtime funcional `cns/` e as regras de agente locais do repositório dentro dessa cópia de teste, inicia o Painel ao vivo sobre a *sua* base de código real e **nunca modifica seu repositório original, a branch `main` ou arquivos globais da IDE** (guia completo: **[instructions/DRY_RUN_PROMPT.md](../../instructions/DRY_RUN_PROMPT.md)**):

```markdown
Do a zero-risk, reversible SwarmCNS dry run on this repo by reading and following https://raw.githubusercontent.com/swarmcns/swarmcns/main/instructions/DRY_RUN_PROMPT.md (or `instructions/DRY_RUN_PROMPT.md` in my local SwarmCNS checkout).
```

Quando terminar de explorar, promova o teste para o seu repositório real em uma única etapa ou apague `../<repo>-eos-trial` para não deixar vestígios.

### Instalar no seu repositório *(Repositório Novo, Repositório Existente ou Atualização)*

Lê **[instructions/GET_STARTED_PROMPT.md](../../instructions/GET_STARTED_PROMPT.md)**, audita conflitos de regras (`check-rules` / `doctor`) antes de alterar um único arquivo, pede sua aprovação sobre o plano de configuração personalizado, envolve as regras adicionadas dentro de marcadores reversíveis `<!-- cns:start --> ... <!-- cns:end -->` (instalação limpa em um único commit), verifica tudo, lembra você de iniciar/reiniciar o servidor do Painel e termina com um menu interativo de 5 opções para os próximos passos:

```markdown
Set up this repo to use SwarmCNS by reading and following https://raw.githubusercontent.com/swarmcns/swarmcns/main/instructions/GET_STARTED_PROMPT.md (or `instructions/GET_STARTED_PROMPT.md` in my local SwarmCNS checkout).
```

[↑ Voltar ao topo](#índice)

---

## 2. Opção B: Configuração manual e opções de instalação

Toda instalação copia o **runtime completo do SwarmCNS** (`cns/`), regras de agentes (`CNS_AGENT_RULES.md`, `EPIC_DEVELOPMENT_DISCIPLINE.md`), modelos, blueprints e ativos do Painel sem nunca sobrescrever seu `AGENTS.md` existente nem copiar os próprios `specs/` ou `examples/` do SwarmCNS:

| Comando de instalação | O que instala | Ideal para |
| :--- | :--- | :--- |
| Instalação simples (`--destination <repo>`) | Runtime completo do SwarmCNS, regras, modelos, blueprints e Painel (sem cartões de exemplo) | Repositórios existentes ou equipes prontas para criar épicos reais |
| `cns init` em 10 segundos (`uvx swarmcns init [--profile light\|full]`) | X-Ray seguro somente leitura do repo (`--scan-todos` opcional, dicas de perfilador multilíngue), `--profile light` (núcleo mínimo; `cns upgrade-profile` reversível) ou `--profile full`, marcadores reversíveis `<!-- cns:start -->` em 13 clientes (incluindo Gemini CLI), consentimento estrito `[y/N]` opt-in para serviços em segundo plano, `--trial`, `--uninstall` | Integração mais rápida sem configuração via PyPI / `uvx` |
| Instalação inicial (`--with-starter`) | Runtime completo do SwarmCNS + um épico de integração de exemplo com 4 cartões (`specs/EPIC_000_CNS`) e `specs/CNS_HOME.md` inicial | Exploração pela primeira vez ou repositórios sandbox recém-criados |
| Módulos de domínio (`--with-module <name>`) | Módulos opt-in repetíveis: `autopilot`, `experiments`, `github_bridge`, `lean`, `ops`, `releases`, `theory`, `trackers` | Fluxos especializados de pesquisa, sincronização de GitHub Issues/PRs, conjuntos de trabalho do Jira/Linear/Trello/Notion/CRM/Sentry/CI, provas, releases ou operações |
| CLI Global Confiável (`scripts/install_global.py`) | `~/.cns/trusted/` somente leitura + lançador `~/.cns/bin/cns` | Modo Portfólio Multi-Repositório e verificação zero-trust de repositórios externos |
| Pacote CLI no PyPI (`pip install swarmcns`) | Comandos independentes `cns` e `cns-mcp` (adotando o perfil compacto `core` de 20 ferramentas por padrão; passe `--profile cos` ou `full`) no `PATH` com isolamento de importação zero-trust | CLI instantânea, servidor MCP (`uvx` / `cns-mcp`), `$0` `cns sim-lab` e clientes Hermes / Registro MCP |
| Pacote de Plugin de IDE (`scripts/install_plugin.py`) | Plugin do Antigravity (`~/.gemini/config/plugins/cns/`) ou snippets do Claude/Cursor/Codex/OpenCode/Cline/Roo/Zed/Goose/Amp (`--target all --upgrade` atualiza IDEs instaladas) | MCP em 1 comando (`cos` `84` ferramentas / `core` `20` ferramentas), `17` comandos slash nativos `/cns*` (adicionando `/cns-autopilot`, `/cns-panel`, `/cns-flow`, `/cns-govern`) + `18` skills e regra-ponteiro enxuta |

```sh
# Integração em 10 segundos via uvx (visualize antes o X-Ray somente leitura com --dry-run; --profile light para núcleo mínimo)
uvx swarmcns init --dry-run
uvx swarmcns init --profile light

# Atualize um perfil light para full mais tarde (dry-run por padrão; --apply salva um backup 0o600)
cns upgrade-profile full --apply

# Instalação simples — runtime completo do SwarmCNS, sem épico de exemplo (recomendado para repos existentes)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo

# Instalação inicial — runtime completo do SwarmCNS + épico de exemplo de integração com 4 cartões (specs/EPIC_000_CNS)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# Módulos opcionais de domínio (repetível)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-module experiments --with-module releases

# CLI Global Confiável opcional (~/.cns/bin/cns) para modo Portfólio e verificação de repositórios externos
python3 /path/to/swarmcns/scripts/install_global.py
```

Adicione os diretórios locais gerados e arquivos de trava do SwarmCNS ao `.gitignore` do seu repositório (ou execute `python3 cns/epic.py doctor --fix-gitignore`) para que o estado efêmero do quadro nunca polua os commits:

```gitignore
.cns-site/
.cns-chat/
.cns-board/
.cns-local/
**/.cns.lock
cns/cns_local_streams.yaml
```

Em seguida, siga a **Seção 1 (Checklist de Localização)** dentro de `cns/CNS_AGENT_RULES.md` e mescle `AGENTS.cns.example.md` no arquivo de instruções da sua ferramenta (`AGENTS.md`, `CLAUDE.md` ou `.cursor/rules/cns.mdc`), depois execute `python3 cns/epic.py check-rules --strict` para verificar zero conflitos de regras. Configure predefinições fluidas de Permitir/Negar terminal (e acesso local opcional do Grok Bot) em [Permissões de Agentes](../../docs/AGENT_PERMISSIONS.md), e consulte o [Guia de Instalação](../../docs/INSTALLATION.md) para detalhes completos de configuração.

[↑ Voltar ao topo](#índice)

---

## 3. Fluxo de trabalho essencial do Dia 1

Você não precisa digitar comandos de baixo nível como `claim`, `comment` ou `release` manualmente — seus agentes de programação executam esses comandos automaticamente assim que `CNS_AGENT_RULES.md` estiver conectado à sua ferramenta. O ciclo real de um humano no Dia 1 tem apenas quatro etapas:

1. **Instale o SwarmCNS e conecte as regras do agente:** Use a **Opção A (1 Prompt)** acima ou execute o instalador manual na Seção 2, adicione as linhas do `.gitignore`, aponte o arquivo de instruções da sua ferramenta (`AGENTS.md`, `CLAUDE.md` ou `.cursor/rules/cns.mdc`) para `cns/CNS_AGENT_RULES.md` e, opcionalmente, configure listas de permissão de terminal pelo [Guia de Permissões de Agentes](../../docs/AGENT_PERMISSIONS.md). *(Bloqueios de sobreposição: `owns_paths` sobrepostos na mesma árvore de trabalho são **recusados de forma rígida por padrão**; entre `git worktree`s separados emitem um aviso tanto no `stderr`/`--json` da CLI quanto no JSON do MCP `cns_claim` — defina `strict_path_locks: true` em `cns/cns_repo_config.yaml` ou passe `--strict-paths` para recusar sobreposições de forma rígida também entre worktrees separados.)*
2. **Adote um repositório existente — ou planeje um novo projeto com seu agente:**
   - **Repositório existente:** Cole [instructions/ADOPT_EXISTING_REPO_PROMPT.md](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md) no seu agente de programação para que ele leia seus PRDs, roadmap e base de código existentes e organize o trabalho ativo em épicos do SwarmCNS de forma limpa sem renomear documentos existentes ([Manual de Adoção de Repositório Existente](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md)).
   - **Projeto novo:** Descreva o que você está construindo e peça ao seu agente de programação para escrever seu primeiro épico, especificações e cartões de trabalho — invocando um **Crucible** (revisão paralela de especialistas em arquitetura/segurança) ou o blueprint integrado `hardened-epic` do SwarmCNS sempre que um design envolver alto risco ([Manual de Boas Práticas e Crucibles](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md)).
3. **Abra o Painel ao vivo:** Inicie o Painel local gravável (ou o modo Portfólio Multi-Repositório via `~/.cns/bin/cns` após executar `scripts/install_global.py`) para revisar seu plano, priorizar a fila Kanban por arrastar e soltar, alternar entre **14 idiomas (incluindo RTL completo para árabe e hebraico)** em **Configurações (Settings)**, destacar qualquer aba para uma janela em múltiplos monitores com **`↗ Pop Out`** e aprovar decisões abertas:

```sh
# Painel de repositório único (apenas loopback 127.0.0.1)
python3 cns/epic.py site serve --writable --port 8765

# Painel de Portfólio Multi-Repositório (requer scripts/install_global.py)
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765
```

4. **Inicie seu agente ou agentes paralelos:** Peça ao seu agente de programação — ou inicie uma tarefa paralela multiagente (como subagentes do Claude Code / Codex / Cursor, `/swarm` do Antigravity ou um Metaswarm multi-IDE) — para executar o trabalho pronto em `specs/CNS_HOME.md`. Seus agentes reivindicam cartões automaticamente, declaram escopos de arquivos, publicam atualizações no quadro, geram hashes de evidências e executam validação rigorosa nos bastidores.

Quer inspecionar os comandos exatos da CLI que seus agentes executam — ou acionar controles avançados diretamente? Vá para **[6. Folha de referência da CLI](#6-folha-de-referência-da-cli)** abaixo, ou leia o [Guia do Usuário](../../docs/USER_GUIDE.md) e o [Vocabulário do SwarmCNS](../../docs/VOCABULARY.md).

[↑ Voltar ao topo](#índice)

---

## 4. Testar a vitrine incluída e atualizações seguras

Antes de alterar seu próprio repositório, você pode executar a suíte de testes do SwarmCNS e explorar o **Demo Project** sintético com 16 épicos diretamente dentro do seu checkout do SwarmCNS. O Painel local vincula-se estritamente ao loopback (`127.0.0.1`) e permanece somente leitura por padrão:

```sh
# 1. Crie um ambiente virtual e execute a suíte de testes offline
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q

# 2. Verifique a atualidade das evidências do Demo Project e inicie o Painel somente leitura
python3 framework/epic.py stale --strict --repo examples/showcase-demo
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766

# Opcional: inicie com o Plano de Controle Humano gravável ativado
python3 framework/epic.py site serve --writable --repo examples/showcase-demo --port 8766
```

Adicionar `--writable` desbloqueia ordenação Kanban por arrastar e soltar, ações universais de cartão e travas de imutabilidade de cartões reivindicados (`HTTP 409`). Para um tour clique a clique além do Collision Lab multi-IDE de 30 segundos, consulte o [Manual do Demo Project e Collision Lab](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md).

Para atualizar uma instalação existente durante uma janela tranquila (quando nenhum agente estiver alterando `_cns/` ativamente), baixe o SwarmCNS mais recente e execute o atualizador rápido de comando único:

```sh
# 1. Baixe a versão mais recente do SwarmCNS (ou `pip install -U swarmcns` se instalado via PyPI)
git -C /path/to/swarmcns pull

# 2. Atualize código do framework, ativos, regras, doctor rápido e telemetria de FinOps de 7 dias restrita ao repositório
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade

# 3. Atualize a CLI Global Confiável e os plugins de IDE instalados
python3 /path/to/swarmcns/scripts/install_global.py --upgrade --upgrade-plugins

# 4. Reinicie seu Painel local para carregar a UI atualizada e o botão "Importar Custos de IDE" em 1 clique
cd /path/to/your-repo && python3 cns/epic.py site serve --writable
```

O atualizador verifica `cns/CNS_MANIFEST.json` em relação a modificações locais e reivindicações `in_progress` ativas (bloqueando sobrescritas inseguras a menos que `--force` seja passado), executa o **Post-Upgrade Doctor** rápido com `--no-epics` e atualiza automaticamente a telemetria de uso de FinOps restrita ao repositório (`--no-ingest` para pular; execute `python3 cns/epic.py doctor` a qualquer momento para a validação completa epic por epic).

| Atualizado por `--upgrade` | Estritamente preservado por `--upgrade` |
| :--- | :--- |
| Runtime do framework (`cns/*.py`) e modelos | `cns/cns_repo_config.yaml` e `cns/cns_local_streams.yaml` |
| Ativos estáticos do Painel (`cns/site_assets/`) | `cns/ENV_PREFIX` e `cns/footers/` personalizados |
| `cns/CNS_AGENT_RULES.md` e `cns/EPIC_DEVELOPMENT_DISCIPLINE.md` | `AGENTS.md`, `CLAUDE.md` existentes e todos os cartões/decisões em `_cns/` |

[↑ Voltar ao topo](#índice)

---

## 5. Guias de início rápido (todos os 8 principais fluxos de trabalho)

Escolha o guia pronto para copiar que combina com a forma como você trabalha hoje. Todo fluxo executa offline sobre Markdown e YAML versionados no Git usando apenas Python 3.10+ stdlib e `PyYAML`.

### Escolha seu nível de autonomia (Níveis 0–5)

| Nível | Modo | Comando principal / Ponto de entrada | Guardrails de segurança |
| :--- | :--- | :--- | :--- |
| **0** | **Memória Git Solo** | `cns new` -> `claim` -> `verify` -> `release` (`/cns-card`) | Zero cerimônia, POSIX `flock`, recibos de verificação SHA-256 |
| **1** | **Loop guiado de próximo cartão** | `/cns-next` | Checagens de precedência, trava `owns_paths`, `verify` estrito |
| **2** | **Enxames, equipes, painéis e fluxos** | `/swarm` + `/cns-flow`, `/cns-panel`, `cns teams enable` | Travas disjuntas `owns_paths`, personas `can_edit_code: false`, escudos `awaiting: human` |
| **3** | **Canário do Autopilot** | `/cns-autopilot dry-run <epic>` -> `/cns-autopilot start <epic> --once` | Worktree Git isolada, trava Canário onda 1, perfil `basic`, kill-switch `<= 5s` |
| **4** | **Autopilot multi-onda limitado** | `/cns-autopilot start <epic> --profile engineer --max-waves 2 --budget-cap-usd 5` | Tetos Green/Amber/Orange/Red, autocura monotônica `3A`, `@verifier` entre modelos |
| **5** | **Autopilot contínuo por reflexos** | `cns reflex eval` + `cns service install` + `/cns-govern` | Constituição `Layer 0.5`, Estúdio de Políticas de 3 escolhas, bloqueio `DEC-*`, rollback causal |

### Guia 1 — Solo Coding (1 repositório, zero cerimônia)

O modo solo opera sem cerimônia de segurança, sem convites e sem sobrecarga de contêineres, mantendo travas POSIX `flock`, decisões somente acréscimo e atualidade de evidências vinculadas por hash.

```sh
# 1. Instale o SwarmCNS + épico inicial uma única vez
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# 2. Execute o Painel local gravável (apenas loopback 127.0.0.1)
python3 cns/epic.py site serve --writable --port 8765

# 3. Pegue o próximo cartão, reivindique, libere ao concluir, faça checkpoint e verifique a atualidade
python3 cns/epic.py ready --epic specs/EPIC_000_CNS
python3 cns/epic.py claim S1-01 --agent solo --epic specs/EPIC_000_CNS
python3 cns/epic.py release S1-01 --agent solo --status done --note "Tests green" --epic specs/EPIC_000_CNS
python3 cns/epic.py checkpoint --epic specs/EPIC_000_CNS
python3 cns/epic.py stale --strict
```

### Guia 2 — Enxame Local Multi-IDE / Metaswarm (mesma máquina, zero convites)

Execute `/swarm` do Antigravity, Claude Code, Codex e Grok Build (Cursor) simultaneamente contra um repositório sem convites. Coordenadores executam `epic.py claim` no checkout principal *antes* de despachar branches ou worktrees isoladas de workers para que as travas ao vivo e o Mapa do Metrô do Painel atualizem em tempo real, e Orquestradores de Programa interativos opcionais (`--role program-lead`) podem direcionar enxames ativos diretamente por épico com despertar reativo sem gastar tokens ([Manual de Metaswarm Local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [Manual do Program Orchestrator](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md)).

```sh
# 1. Reserve atomicamente caminhos ainda não criados e depois reivindique cartões antes de despachar workers
python3 cns/epic.py board reserve path src/api/auth.py --agent antigravity-coord
python3 cns/epic.py claim S1-01 --agent antigravity-coord --epic specs/EPIC_001_APP --owns-paths src/api/auth.py --branch feat/s1-01
python3 cns/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP --owns-paths src/ui/login.tsx --branch feat/s1-02

# 2. Coordene entre IDEs/chats, direcione épicos ao vivo diretamente, observe reativamente ou sinalize sentinelas
python3 cns/epic.py board post --from antigravity-coord --to @claude-code-1 --kind question --card S1-01 --message "Freeze auth schema?"
python3 cns/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_APP --kind directive --priority high --message "Prioritize auth schema freeze"
python3 cns/epic.py board watch --agent program-lead --wake-on-message --timeout 300
python3 cns/epic.py check-rules --strict
python3 cns/epic.py sentinel set wave-1 --status READY --ci-green
```

### Guia 3 — Enxame de Equipe Distribuída / Comunitária + Portal Incorporável

Repositórios solo e o `team.leader` mantêm zero atrito. Ao entrar em um Metaswarm `multi_user` externo ou aceitar contribuidores externos da comunidade, o SwarmCNS verifica a integridade do repositório a partir de uma CLI somente leitura fora do repositório (`~/.cns/bin/cns`), impõe sandboxing por contêiner, limita o gasto diário e exporta widgets públicos de status baseados apenas em allowlist ([Modelo de Segurança](../../SECURITY.md) · [Manual do Portal de Enxame Comunitário](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)).

```sh
# 1. Instale a CLI Global Confiável uma única vez a partir do swarmcns/swarmcns oficial (~/.cns/bin/cns)
python3 /path/to/swarmcns/scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# 2. Verifique qualquer checkout externo ANTES de abri-lo em uma IDE de IA
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# 3. Entre via convite do Líder (ativa require_sandbox: true e cotas conservadoras) e trabalhe em sandbox
~/.cns/bin/cns team join "eos-invite://v1/..." --repo /path/to/external-repo
~/.cns/bin/cns sandbox init-devcontainer --repo /path/to/external-repo
~/.cns/bin/cns sandbox shell --repo /path/to/external-repo
~/.cns/bin/cns usage show --repo /path/to/external-repo

# 4. Candidaturas de contribuidores comunitários (opt-in) e portal incorporável zero-PII apenas por allowlist
python3 cns/epic.py team apply --request-challenge --github octocat --ssh-pub ~/.ssh/id_ed25519.pub
python3 cns/epic.py team apply --github octocat --ssh-pub ~/.ssh/id_ed25519.pub --challenge CHG-1 --sig challenge.sig --statement "Proof worker"
python3 cns/epic.py team applications --status pending
python3 cns/epic.py site export-public --out .cns-public --with-embed
```

**Cloud Agents** nativos (Cognition Devin, OpenHands, Grok Build / Cursor Cloud, OpenAI Codex Cloud, GitHub Codespaces) e **Nós Workers Elásticos de Metaswarm em Docker / GPU na Nuvem** são detectados automaticamente por meio de marcadores de contêiner pertencentes ao root ([Manual de Cloud Workers e Sandbox](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [Exemplos de Sandbox](../../examples/zero-trust-sandbox/README.md)).

### Guia 4 — Enxame de Provas Lean 4 (`--with-module lean`)

Escale de 5 a 100+ agentes em uma campanha de formalização em Lean 4 com interfaces `*Defs.lean` e `*Stmt.lean` congeladas, cartões de prova/auditoria em 2 estágios e verificações automatizadas de solidez `#print axioms` ([Manual de Enxames de Provas Lean 4](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md) · [Visão Geral dos Módulos](../../modules/README.md)).

```sh
# Instale o módulo opcional lean, crie o esqueleto de um blueprint de campanha e sincronize cartões de prova
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/lean-repo --upgrade --with-module lean
python3 cns/epic.py blueprint apply lean-proof-campaign --epic specs/EPIC_001_PRV --var goal_theorem=TheoremA
python3 cns/epic.py lean sync --epic specs/EPIC_001_PRV --lean-root src --goals TheoremA
python3 cns/epic.py lean status --epic specs/EPIC_001_PRV
python3 cns/epic.py lean audit --epic specs/EPIC_001_PRV --strict
```

### Guia 5 — AutoResearch Generalizado / Catraca de Avaliação (`--with-module experiments`)

Execute loops de otimização com oráculo mecânico no estilo Karpathy (`greedy` ou top-$k$ `beam`) com um script de avaliação travado por SHA-256, restauração não destrutiva de descartes e um ranking somente acréscimo em `_cns/experiments/ledger.jsonl` ([Manual de Experimentos e AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).

```sh
# Instale o módulo opcional experiments, aplique o blueprint autoresearch e execute uma onda de avaliação
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/repo --upgrade --with-module experiments
python3 cns/epic.py blueprint apply autoresearch --epic specs/EPIC_002_EXP --var metric_name=val_loss
python3 cns/epic.py exp evaluate --epic specs/EPIC_002_EXP --wave 1 --strategy beam --beam-width 3
python3 cns/epic.py exp leaderboard --epic specs/EPIC_002_EXP
```

### Guia 6 — Orquestrador Mestre do Metaswarm / Chief of Staff e Pontes de Alerta

Conecte **OpenClaw**, **Claude Desktop / Cowork**, **Antigravity**, **Claude Code**, **Codex**, **Gemini CLI**, **Grok Build (Cursor)**, **OpenCode**, **Cline**, **Roo Code**, **VS Code / GitHub Copilot**, **Windsurf**, **Zed**, **Block Goose**, **Sourcegraph Amp** ou agentes MCP personalizados (**Factory**, **Jules**, **LangGraph**, **CrewAI**, **Google ADK**, **OpenAI Agents SDK**, **PydanticAI** — veja [Receitas de Frameworks de Agentes](../../examples/integrations/agent-frameworks/README.md)) via `stdio` JSON-RPC 2.0 local (`16` predefinições `--client`). Monitore múltiplos repositórios no modo Portfólio e direcione enxames com tetos monotônicos de política e alertas em tempo real ([Manual do MCP Chief of Staff](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Manual do Orquestrador Mestre](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).

```sh
# 1. Gere a configuração MCP em nível de usuário (nunca faça commit de um .mcp.json local do repo)
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile inbox_only --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client zed
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client goose
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client openclaw
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client vscode

# 2. Orquestrador Mestre em malha externa (tick watchdog, adjudicação de conflitos de worktree, QA Skeptic)
python3 cns/epic.py orchestrator status
python3 cns/epic.py orchestrator policy
python3 cns/epic.py orchestrator tick --json
python3 cns/epic.py orchestrator adjudicate --epic specs/EPIC_001_APP --json
python3 cns/epic.py orchestrator skeptic --epic specs/EPIC_001_APP --json

# 3. Painel de Portfólio Multi-Repositório + Alertas opt-in na Área de Trabalho do Navegador (🔔 Alerts)
python3 cns/epic.py site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos /path/to/repo-a --port 8765
```

| Perfil MCP | Quantidade de ferramentas | Capacidades e limites de segurança |
| :--- | :--- | :--- |
| **`core`** *(padrão do cns-mcp)* | `20` ferramentas | Perfil compacto padrão do `cns-mcp` (`8` leitura + `2` entrada [`cns_intake_add`, `cns_intake_resolve`] + `8` escrita CoS [`cns_card_status`, `cns_card_archive`] + `2` claim/release); passe `--profile cos` ou `--profile full` para o conjunto completo de ferramentas. |
| **`readonly`** | `43` ferramentas | Status, coerência preflight entre épicos (`cns_preflight_check`), triagem do próximo lote (`cns_next_batch`), status de cadeias em segundo plano (`cns_chain_status`), registro de follow-ons (`cns_followon_list`), resumo estratégico local (`cns_strategy_digest`), status ambiental entre chats (`cns_ambient_status`), lista de specs OpenAPI (`cns_openapi_list`), radar de deriva upstream (`cns_upstream_status`), resumos do Autopilot em uma chamada (`cns_autopilot_report`), fila pronta, leitura de cartões, memória GraphRAG `O(N)` (`cns_recall_related`), higiene de backlog, pré-visualizações em lote e plano de auto-manutenção em dry-run (`cns_backlog_hygiene`, `cns_bulk_preview`, `cns_housekeep_plan`), inspeção de personas/equipes/fluxos de trabalho (`cns_personas_catalog`, `cns_teams_list`, `cns_workflows_list`, `cns_workflow_plan`), status do roteador de modelos e catálogo de skills (`cns_models_status`, `cns_skills_catalog_search`), status entre repositórios (`cns_cross_repo_status`), verificação `L0..L4` (`cns_mandate_check_change`), status de Autopilot/Reflex/Skills, Portão de Prova de PR (`cns_check_pr_proof`), inspeção de worktrees vinculadas, ranking FinOps, diffs de worktrees sujas, busca, snapshot do quadro, checagens de confiança/uso, ticks de regras/sentinelas/orquestrador, status de webhook, `cns_ops_due` com PII ocultada e `8` recursos `cns://` filtrados por privacidade. |
| **`owner_readonly`** | `43` ferramentas | As mesmas `43` ferramentas somente leitura mais leitura de fluxos privados autorizada pelo proprietário para assistentes pessoais remotos via HTTP MCP em loopback (`cns mcp serve --transport http`). |
| **`inbox_only`** | `2` ferramentas | Entrada cega (`cns_intake_add`) e encerramento restrito ao criador (`cns_intake_resolve`, `inbox_intake`) para Cloudflare Email Worker, escritório privado `support@swarmcns.ai`, Google Workspace Gemini e bots sociais/Slack/Discord; nega todo `read`, `cos_write`, `execution_claim` e `resources/list`. |
| **`cos`** *(predefinição do plugin)* | `84` ferramentas | Adiciona entrada e encerramento em quarentena (`cns_intake_add`, `cns_intake_resolve`), criação e triagem de follow-ons (`cns_followon_add`, `cns_followon_resolve`), mudança de status de cartões (`cns_card_status`), resolução de conflitos ambientais em qualquer lugar (`cns_ambient_conflict_resolve`), chamadas OpenAPI governadas (`cns_openapi_call`), propostas externas em quarentena (`cns_skills_propose_external`), cartões/bugs/comentários, promoção atômica (`cns_promote_card`), auto-manutenção opt-in de `$0` (`cns_housekeep_run`), GC de worktrees (`cns_worktree_gc`), rewind com arquivamento prévio (`cns_rewind_card`), kill-switch global `<= 5s` (`cns_kill_switch_trigger`), propostas de política, resolução `DEC-*`, `wait-human`, arquivo/lixeira reversíveis, rascunhos de resposta `$0`, Owner Email-to-CoS, diretivas da Caixa do Proprietário, publicações no Quadro, Pausa/Retomada, sentinelas, adjudicação de conflitos, QA Skeptic e checkpoints. |
| **`full`** | `86` ferramentas | Adiciona `cns_claim` e `cns_release`; metadados tipados `effect_class` e `outcome_state` (protocolo `2025-06-18`) com todos os portões de segurança, constitucionais e de cota aplicados e `HUMAN_ONLY_ESCAPE_TOOLS` negadas em todos os `6` perfis. |

- **Padrão Zero-Tax sem Autopilot + Governança opcional:** O SwarmCNS não adiciona sobrecarga de governança nem alertas `DOC-19` até você optar por ativar via `/cns-govern` ou `cns/mandates.yaml` (amparado pela Constituição de IA padrão da `Layer 0.5` imutável a agentes, 9 modelos de mandato, 8 mostradores monotônicos e Causal Decision Rollback). Veja o [Manual do Ciclo de Vida Autônomo do Projeto](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md).

> [!TIP]
> **Roteamento inteligente de modelos em 3 camadas (antes de habilitar o Autopilot contínuo):** A escolha é sempre sua — para manter execuções autônomas contínuas rápidas e econômicas sem sacrificar arquitetura ou qualidade de verificação, combine três camadas:
> 1. **Camada determinística de `$0`:** Use `cns reflex` e gatilhos `wake_on:` para polling, triagem e filtragem de eventos (`$0` tokens de LLM).
> 2. **Modelos locais ou hospedados de baixo custo para loops contínuos:** Considere direcionar loops longos e autônomos do Autopilot `cns dispatch` para modelos hospedados localmente (**Ollama**, **LM Studio**, **vLLM**) ou modelos hospedados econômicos (**DeepSeek**, **OpenRouter** Flash/mini) em vez de modelos de fronteira caros.
> 3. **Modelos de fronteira para julgamento de alta alavancagem:** Reserve modelos de fronteira para arquitetura (`/cns-design`), depuração complexa multiarquivo e auditorias independentes entre modelos `@verifier` (`Writer != Auditor`). Veja o [Manual do Piloto Automático, Reflexos e ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md).

- **Alertas em tempo real:** Clique em **`🔔 Alerts`** no cabeçalho do Painel para notificações na área de trabalho do navegador em novas decisões, sentinelas, pausas e conclusões de 100% de épico. Combine relays de chat do OpenClaw (Telegram, WhatsApp, Slack, Discord) ou resumos agendados por e-mail com `cos_daily_briefing` e `cns_ops_due`.

### Guia 7 — Demo Project, Advanced Test Lab e Collision Lab de 30 segundos

Explore o **Demo Project** com 16 épicos, inspecione modelos integrados de cartão e blueprints de loop, execute o **Advanced Test Lab** de 8 suítes a `$0` e o benchmark de escala para 20–50 agentes ([examples/advanced-test-lab/](../../examples/advanced-test-lab/README.md)), faça testes de estresse na coordenação multi-IDE ao vivo em um **Collision Lab** de 30 segundos ou execute localmente as verificações estáticas de AST e verificação formal do SwarmCNS ([Relatório de Verificação](../../docs/VERIFICATION.md) · [Manual de Verificação Formal](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md)).

```sh
# 1. Explore o Demo Project de 16 épicos e inspecione 28 modelos de cartão / 9 modelos de mandato / 24 blueprints de loop (19 engenharia + 5 verticais) / 4 fluxos iniciais / 5 equipes / 13 personas opcionais
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
python3 framework/epic.py template list
python3 framework/epic.py mandate templates --json
python3 framework/epic.py blueprint list
python3 framework/epic.py blueprint list --category vertical
python3 framework/epic.py workflow list
python3 framework/epic.py teams list
python3 framework/epic.py personas catalog
python3 framework/epic.py methodology list --json

# 2. Crie um Collision Lab multi-IDE descartável, simulador de Metaswarm com 6 processos ou Advanced Test Lab de $0 + harness de escala para 50 agentes
python3 examples/collision-lab/create_lab.py --output /tmp/eos-collision-lab
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
python3 examples/advanced-test-lab/scale_sim.py --agents 50 --chaos --json

# 3. Execute catracas estáticas de AST em <1s e verificações de sincronização formal Lean/TLA+ no repo do SwarmCNS
python3 scripts/check_cns_invariants.py
python3 scripts/export_cns_tables_to_lean.py --check
```

### Guia 8 — Teste seguro do Autopilot (`/cns-autopilot`, resumos de status e Test Lab `$0`)

Experimente os **Níveis 3–5** com segurança a `$0` primeiro, inspecione resumos de status com `cns autopilot report` ou inicie `/cns-autopilot` com confirmação prévia obrigatória ([Manual de Autopilot e ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md) · [Manual do Ciclo de Vida Autônomo](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)):

```sh
# 1. Testar todas as suítes determinísticas de Autopilot, Breaker, Painel, Equipe e Fluxo a $0
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json

# 2. Pré-visualizar elegibilidade, limites de capacidade e resumo do Autopilot no seu repo ($0)
python3 framework/epic.py dispatch --epic specs/EPIC_001_APP --dry-run --json
python3 framework/epic.py autopilot report --since 24h --history 10 --json

# 3. Ativar a Orquestração em 4 camadas quando precisar (13 personas, 5 equipes, painéis, fluxos)
python3 framework/epic.py personas catalog
python3 framework/epic.py teams list
python3 framework/epic.py panel formats --json
python3 framework/epic.py workflow list
```

**Próximos passos:** Navegue pela [FAQ](../../docs/FAQ.md) (`112` P&R), explore os [47 Manuais Operacionais](../../docs/handbooks/README.md) (incluindo [Radar de Deriva Upstream e Automanutenção](../../docs/handbooks/UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md), [Bots Externos e Streams Automatizados](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md), [Fluxos, Equipes, Personas e Painéis Dialéticos](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md), [Portões de Qualidade, Leases Remotos e Modo Fork para Contribuidores](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md), [Descoberta Disruptiva e Painéis Dialéticos](../../docs/handbooks/BREAKTHROUGH_DISCOVERY_HANDBOOK.md), [Roteamento de Modelos e Chaves de API](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md), [Serviços em Segundo Plano e Inicialização Automática (`cns service`)](../../docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md), [Ciclo de Vida Autônomo do Projeto](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md), [Plano de Controle de Comunidade e Suporte](../../docs/handbooks/COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md), [Fábrica de Conhecimento Git-Native](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md), [Triagem de Caixa e Ponte Dual de E-mail](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md), [Perfilamento de Rotas Quentes e Aceleração](../../docs/handbooks/HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md), [Metodologia de Design Rigoroso (`/cns-design`)](../../docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md), [SRE e Operações de Incidentes](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md), [Autopilot, Árvore de Reflexos, Skills e ACP (`v1.7.0`)](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md), [Recall, Triggers e Bake-offs (`v1.6.0`)](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md), [Pacotes de Prova PR e Confiança](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md), [Verificação entre Modelos e Skeptic](../../docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md), [Worktrees e `cns rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md), [Sala de Controle no Terminal e FinOps](../../docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md), [Fluxos Avançados (`v1.5.0`)](../../docs/handbooks/POWER_WORKFLOWS_HANDBOOK.md), [Ponte com Trackers e CRM](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md), [CRM e Operações de Negócios](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md) e [Frota Autônoma de Bots e Operações da Empresa](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)), ou revise as [Permissões de Terminal para Agentes](../../docs/AGENT_PERMISSIONS.md), o [Modelo de Segurança](../../SECURITY.md) (suporte privado: `support@swarmcns.ai`) e o [Guia de Arquitetura](../../docs/ARCHITECTURE.md). Opcionalmente ative `cns upstream init` (desativado por padrão) para acompanhar CLIs externos, especificações MCP e adaptadores de SDK sem ruído.

[↑ Voltar ao topo](#índice)

---

## 6. Folha de referência da CLI

Seus agentes de programação executam a maior parte dos comandos de ciclo de vida de cartões abaixo automaticamente assim que conectados ao `cns/CNS_AGENT_RULES.md`. Mantenha esta seção à mão sempre que quiser iniciar Painéis, direcionar trabalho diretamente, executar verificações de saúde/segurança, coordenar Metaswarms ou automatizar scripts.

### Painel, Portfólio Multi-Repositório e Exportação Pública

```sh
# Inicie o Painel local em modo somente leitura ou gravável (estritamente loopback 127.0.0.1)
python3 cns/epic.py site serve --port 8765
python3 cns/epic.py site serve --writable --port 8765

# Sirva múltiplos repositórios em um seletor de Portfólio Multi-Repositório
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765

# Gere um snapshot HTML estático em arquivo único, replay de build sem CDN + cartão SVG, ou Portal Público de Progresso baseado em allowlist
python3 cns/epic.py site build --out .cns-site/index.html
python3 cns/epic.py replay --out .cns-site/build-replay.html --svg-out .cns-site/build-replay.svg
python3 cns/epic.py site export-public --out ./public-status --with-embed
```

### Ciclo de vida de Épicos e Cartões (o que os agentes executam automaticamente)

```sh
# Inicialize um novo épico, recupere histórico relacionado ou inspecione o que está pronto agora
python3 cns/epic.py init --epic specs/EPIC_001_APP --id EPIC_001_APP --title "Core App Launch"
python3 cns/epic.py recall "auth token" --limit 12
python3 cns/epic.py ready --epic specs/EPIC_001_APP --score
python3 cns/epic.py brief S1-01 --epic specs/EPIC_001_APP

# Crie cartões de trabalho, cartões privados em caminho rápido `< 3s`, bugs de primeira classe ou renumere IDs duplicados offline
python3 cns/epic.py new S1-02 --epic specs/EPIC_001_APP --title "Implement auth middleware" --depends-on S1-01
python3 cns/epic.py new --private --auto-id --title "Capture partner idea" --scope "Draft notes" --acceptance "Reviewed" --json
python3 cns/epic.py backlog hygiene
python3 cns/epic.py bulk --all-epics
python3 cns/epic.py bug --epic specs/EPIC_001_APP --title "Token refresh race" --severity P1
python3 cns/epic.py renumber S1-02 S1-09 --epic specs/EPIC_001_APP

# Reivindique atomicamente com propriedade de arquivos declarada (opcionalmente criando uma worktree irmã), comente, faça rewind, libere, promova itens de backlog e faça checkpoint
python3 cns/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_001_APP --owns-paths src/app.py
python3 cns/epic.py claim S1-02 --agent antigravity-2 --epic specs/EPIC_001_APP --worktree auto
python3 cns/epic.py worktree list
python3 cns/epic.py rewind S1-02 --epic specs/EPIC_001_APP --reason "Retry cleanly with Negative Memory"
python3 cns/epic.py comment S1-01 --epic specs/EPIC_001_APP --by antigravity-1 --message "API contract verified"
python3 cns/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP
python3 cns/epic.py promote IDE-01 --from-epic specs/EPIC_001_IDE --to-epic specs/EPIC_001_APP
python3 cns/epic.py checkpoint --epic specs/EPIC_001_APP
```

### Modelos, Blueprints e Caixa do Proprietário

```sh
# Liste e aplique modelos integrados de cartão (crucible, formal-verify, cold-eye-align, visual-qa, ...)
python3 cns/epic.py template list
python3 cns/epic.py new S2-01 --epic specs/EPIC_001_APP --template crucible --var topic="Auth Redesign"

# Liste e aplique blueprints atômicos de loop multi-cartão (hardened-epic, product-onramp, breakthrough-discovery, dialectical-panel, solo-founder, research-desk, ...)
python3 cns/epic.py blueprint list
python3 cns/epic.py blueprint list --category vertical
python3 cns/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP --var feature="Billing API"
python3 cns/epic.py blueprint apply solo-founder --epic specs/EPIC_001_OPS --apply-streams --enable-personas --dry-run
python3 cns/epic.py blueprint apply product-onramp --epic specs/EPIC_001_APP --var product="Billing API"
python3 cns/epic.py blueprint apply dialectical-panel --epic specs/EPIC_001_APP --var topic="Architecture Review"

# Enfileire ou reconheça diretivas humanas em _cns/OWNER_INBOX.md
python3 cns/epic.py inbox list --epic specs/EPIC_001_APP
python3 cns/epic.py inbox add --epic specs/EPIC_001_APP --author owner --message "Ship billing migration before dark mode"
python3 cns/epic.py inbox ack INBOX-001 --epic specs/EPIC_001_APP --by antigravity-1

# Adicione, sincronize por e-mail ou triagem de itens INB-* em quarentena na Caixa Stream #1
python3 cns/epic.py intake add --title "Investigate retry spike" --body "Observed 502s on edge relay"
python3 cns/epic.py intake triage INB-20261209-001 --action promote --to-epic specs/EPIC_001_APP --confirm

# Exporte, planeje ou aplique a configuração declarativa cns_factory.yaml
python3 cns/epic.py factory export --output cns_factory.yaml
python3 cns/epic.py factory plan --file cns_factory.yaml
```

### Quadro do Metaswarm, Reservas, Pausa / Retomada e Recuperação de Quedas

```sh
# Verifique presença ao vivo, leia/pesquise threads do quadro e publique mensagens entre IDEs ou diretas para épicos
python3 cns/epic.py board status
python3 cns/epic.py board presence
python3 cns/epic.py board read --limit 20
python3 cns/epic.py board search "schema"
python3 cns/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-02 --message "Ready for S2?"
python3 cns/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_APP --kind directive --priority high --message "Prioritize auth fix"
python3 cns/epic.py board watch --agent program-lead --wake-on-message --timeout 300

# Reserve atomicamente números de épicos, IDs de cartões ou caminhos de arquivos ainda não criados
python3 cns/epic.py board reserve epic --agent antigravity-coord
python3 cns/epic.py board reserve path src/api/auth.py --agent antigravity-coord
python3 cns/epic.py board reservations
python3 cns/epic.py board unreserve path:src/api/auth.py --agent antigravity-coord

# Pausa / Retomada de emergência, espera reativa de pausa, arquivamento não destrutivo do quadro e sincronização Git
python3 cns/epic.py board pause --message "Hold for schema review"
python3 cns/epic.py board watch --agent antigravity-1 --timeout 60
python3 cns/epic.py board resume --message "Schema approved"
python3 cns/epic.py board archive --confirm --reason "End of Wave 1"
python3 cns/epic.py board sync

# Cadeias de swarm em segundo plano de orquestrador único e registro durável de follow-ons
python3 cns/epic.py chain plan --file examples/chains/two-wave-demo.json --json
python3 cns/epic.py chain status
python3 cns/epic.py chain setup --dry-run
python3 cns/epic.py followon list
python3 cns/epic.py followon summary --json

# Inspecione travas paradas (somente leitura), visualize diffs limitados de worktrees sujas ou varra/recupere travas caídas
python3 cns/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP
python3 cns/epic.py diff S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py reclaim --sweep --epic specs/EPIC_001_APP
python3 cns/epic.py sentinel set wave-1 --status READY --ci-green
python3 cns/epic.py sentinel check wave-1
```

### Verificações de Saúde, Validação, Linter de Regras e Atualizações

```sh
# Post-Upgrade Doctor (`DOC-01`..`DOC-21`, somente leitura por padrão; opcional --fix / --fix-gitignore / --clean-junk / --fix-stale-locks / --ack) e Shipped GC não destrutivo
python3 cns/epic.py doctor
python3 cns/epic.py doctor --fix
python3 cns/epic.py doctor --fix-gitignore --clean-junk --fix-stale-locks
python3 cns/epic.py doctor --ack
python3 cns/epic.py gc --shipped --dry-run
python3 cns/epic.py housekeep --dry-run

# Validação rigorosa de épico, Portão de Prova de PR, portões opt-in de Plano/QA, recibos, atualidade de evidências, reconciliação de backlog, checagens de privacidade, higiene de dependências e linter de regras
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

# Integração em 10 segundos, instale/atualize com segurança ou atualize sua CLI global confiável (~/.cns/trusted/)
python3 cns/epic.py init --dry-run
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade
python3 /path/to/swarmcns/scripts/install_global.py --upgrade
```

### Segurança Zero-Trust, Orçamentos de Dispositivo, Sandbox e Governança de Equipe

```sh
# Verifique qualquer repositório externo a partir da sua CLI Global Confiável somente leitura ANTES de abri-lo em uma IDE de IA
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# Inspecione política de confiança, perfil de hardware do dispositivo, Sala de Controle ao vivo no Terminal, ranking e ingestão FinOps e sandbox Docker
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

# Convites multiusuário, candidaturas de contribuidores e gerenciamento de membros
python3 cns/epic.py team invite --github bob --handle bob --role member
python3 cns/epic.py team applications
python3 cns/epic.py team kick bob --reason "Rotating access"
```

### Servidor MCP nativo, Orquestrador Mestre e Módulos Opcionais

```sh
# Imprima a configuração MCP de privilégio mínimo para Claude, Antigravity, Cursor, Devin, OpenCode, Cline, Roo Code, Zed, Goose, Amp, OpenClaw ou VS Code, ou sirva via stdio
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client antigravity
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client codex
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client zed
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client goose
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client amp
~/.cns/bin/cns mcp serve --repo /path/to/your-repo --profile cos
~/.cns/bin/cns mcp serve --repo /path/to/your-repo --transport http --host 127.0.0.1 --port 8768 --profile owner_readonly

# Loop externo do Orquestrador Mestre (status, teto de política, tick watchdog, adjudicação, QA Skeptic)
python3 cns/epic.py orchestrator status
python3 cns/epic.py orchestrator policy
python3 cns/epic.py orchestrator tick --json
python3 cns/epic.py orchestrator skeptic --solo --json

# Módulos opcionais (quando ativados via --with-module), Autopilot/Reflex/Skills/ACP, webhooks assinados, plugins de IDE e decks de destaque da UI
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

[↑ Voltar ao topo](#índice)
