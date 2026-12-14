<!-- cns-i18n-source: README.md -->
<!-- cns-i18n-source-sha256: 64bb0bede24960eb88fe07af040528cfbe1d86cbb8c537374b64e32cfbb8c2b0 -->
<!-- mcp-name: ai.swarmcns/swarmcns -->

# SwarmCNS™: OS multiagente Fair Source e nativo em Git

[![CI](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml/badge.svg)](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml)
[![Verified by SwarmCNS](https://github.com/swarmcns/swarmcns/actions/workflows/cns-pr-proof.yml/badge.svg)](https://github.com/swarmcns/swarmcns/actions/workflows/cns-pr-proof.yml)
[![Release](https://img.shields.io/github/v/release/swarmcns/swarmcns)](https://github.com/swarmcns/swarmcns/releases/latest)
[![License: Fair Source (FSL-1.1-Apache-2.0)](https://img.shields.io/badge/License-FSL--1.1--Apache--2.0-blue.svg)](../../LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](../../requirements.txt)
[![Follow @swarmcns on X](https://img.shields.io/badge/X-@swarmcns-000000?logo=x&logoColor=white)](https://x.com/swarmcns)
[![Follow @novaspivack on X](https://img.shields.io/badge/X-@novaspivack-000000?logo=x&logoColor=white)](https://x.com/novaspivack)

> **O SwarmCNS é o sistema nervoso agêntico.**
> **Uma camada inovadora de coordenação multiplataforma para agentes de IA e enxames.**

O SwarmCNS é o plano de controle 100% gratuito e nativo em Git que conecta os agentes de código pelos quais você já paga entre chats, IDEs e máquinas em arquivos Git simples — transformando ferramentas isoladas em um enxame de engenharia com memória persistente, à prova de colisões e formalmente verificado, com zero servidor na nuvem, zero banco de dados e zero chaves de API.

- **Metaswarms entre IDEs:** Coordene chats, ferramentas e laptops distintos (Claude Code, OpenAI Codex, Antigravity, Cursor, Gemini CLI, OpenClaw) no mesmo repositório por meio de reivindicações atômicas de cartões, travas de escopo de arquivos e um quadro sincronizado via Git — com zero servidor na nuvem e zero chaves de API.
- **Prova Acima do Otimismo:** As tarefas só se fecham com recibos de verificação SHA-256 à prova de adulteração, cenários Holdout cegos opcionais e revisão mecânica entre modelos (`Writer != Auditor`), respaldados por invariantes formais em Lean 4 e TLA+.
- **Autonomia Constitucional:** Mantenha zero cerimônia no código solo ou ative opcionalmente o Autopilot v2 governado por uma Constituição Padrão de IA imutável para agentes (`Layer 0.5`), reflexos determinísticos de `$0` e um kill switch global de `<= 5s`.

> **Núcleo enxuto por padrão — todas as personas, equipes, fluxos de trabalho componíveis, painéis, portões e roteamento de modelos são 100% opt-in.** O desenvolvimento solo ou em pequenos enxames no dia a dia exige zero configuração extra além de cartões simples em Git (`new` → `claim` → `verify` → `release`).

[Início rápido](QUICKSTART.pt-BR.md) · [Mapa da plataforma](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [Matriz comparativa](../../docs/COMPARISON_MATRIX.md) · [**Folha de referência da CLI**](#folha-de-referência-da-cli) · [**FAQ (106 P&R)**](../../docs/FAQ.md) · [**Manuais (46 Guias)**](../../docs/handbooks/README.md) · [Permissões de agentes](../../docs/AGENT_PERMISSIONS.md) · [Vocabulário](../../docs/VOCABULARY.md) · [Modelo de segurança](../../SECURITY.md) · [Verificação](../../docs/VERIFICATION.md)

![SwarmCNS — The Agentic Nervous System for AI Coding Agents](../../docs/images/swarmcns-cover.png)

### Funciona com

- **IDEs e editores de IA:** Claude Code · OpenAI Codex · Grok Build (Cursor) · Antigravity · Gemini CLI · VS Code / GitHub Copilot · Windsurf · Zed · OpenCode · Cline · Roo Code · Goose · Amp
- **Agentes autônomos e remotos:** OpenHands · Cognition Devin · OpenClaw · Nous Hermes · executores headless em nuvem (`superplane`, GitHub Actions) · Google Workspace Gemini (`@gmail.com`) + Cloudflare Email Worker
- **Protocolos abertos:** MCP (`71` ferramentas em `6` perfis — padrão compacto `core` com `20` ferramentas; `readonly`/`owner_readonly`/`inbox_only`/`cos`/`full` + HTTP loopback) · Agent Client Protocol (ACP) · OTLP FinOps

### Como o SwarmCNS se compara a fábricas de software, harnesses de agentes e frameworks

Fábricas de software hospedadas executam agentes em servidores remotos, harnesses de agentes encapsulam um único loop de programação e frameworks SDK exigem construir sua própria orquestração. **O SwarmCNS é o plano de controle 100% gratuito, local-first e nativo em Git que coordena, memoriza e verifica *todos* os agentes de IA que você já usa (`Claude Code`, `Codex`, `Antigravity`, `Cursor`, `Gemini CLI`, `OpenClaw` e mais) dentro do seu próprio repositório** — sem servidor, sem banco de dados e sem dados saindo da sua máquina.

Veja a comparação detalhada com fábricas hospedadas/auto-hospedadas, harnesses de agentes e frameworks multiagente (e como o SwarmCNS funciona em conjunto com cada um): **[Matriz Comparativa do SwarmCNS (`docs/COMPARISON_MATRIX.md`)](../../docs/COMPARISON_MATRIX.md)**.

### Dê uma estrela ao repositório, acompanhe os lançamentos

**Siga-nos no X:** **[@swarmcns](https://x.com/swarmcns)** — conta oficial no X · **[@novaspivack](https://x.com/novaspivack)** — criador do SwarmCNS

Se o SwarmCNS ajudar seu fluxo de trabalho multiagente, deixe uma **Estrela**, ative **Watch → Custom → Releases** (ou assine o [feed Atom de Releases](https://github.com/swarmcns/swarmcns/releases.atom)) e abra uma conversa em **[GitHub Discussions](https://github.com/swarmcns/swarmcns/discussions)**.

> [!TIP]
> **🌐 Idiomas de acesso rápido (8):** 🇺🇸 [English](../../README.md) · 🇨🇳 [简体中文](README.zh-CN.md) · 🇯🇵 [日本語](README.ja.md) · 🇰🇷 [한국어](README.ko.md) · 🇪🇸 [Español](README.es.md) · 🇧🇷 **Português** · 🇩🇪 [Deutsch](README.de.md) · 🇫🇷 [Français](README.fr.md)
>
> *Estas 8 páginas são a porta de entrada multilíngue para começar rapidamente — a própria **UI interativa do Painel do SwarmCNS** oferece suporte a **14 idiomas** (incluindo RTL para árabe e hebraico) em **Configurações (Settings) → Idioma**.*
>
> A versão em [inglês (`README.md`)](../../README.md) é a fonte canônica de referência; contribuições via PR de falantes nativos são bem-vindas.

---

## Por que o SwarmCNS existe

Quem constrói software real ou projetos de pesquisa com agentes de programação de IA (**Antigravity, Claude Code, Codex, Grok Build (antigo Cursor)** ou enxames multiagente) logo encontra os mesmos obstáculos:

- **Degradação de contexto e amnésia de sessão:** Chats longos sofrem compactação ou reiniciam, e os agentes esquecem decisões arquiteturais, bugs abertos ou por que uma restrição existia ontem.
- **Deriva de status:** Os planos ficam em um arquivo Markdown, as caixas de seleção em outro e os resumos em um terceiro — até que ninguém sabe o que está realmente concluído, bloqueado ou seguro para trabalhar em seguida.
- **Alegações não verificadas de "concluído":** Agentes marcam tarefas como concluídas quando o código mudou depois ou os testes nunca foram executados novamente.
- **Colisões entre humanos e múltiplos agentes:** Um humano reprioriza ou edita uma tarefa enquanto um worker do enxame a modifica ativamente, ou agentes paralelos sobrescrevem os mesmos arquivos.
- **Chats isolados e enxames incomunicáveis:** Mesmo dentro de uma única ferramenta de código — ou entre ferramentas diferentes e máquinas de colegas — chats e enxames separados não têm uma forma nativa de conversar entre si, negociar propriedade de arquivos ou pausar de forma limpa sem atropelar uns aos outros.

O SwarmCNS nasceu diretamente da escrita de cerca de **15 milhões de linhas de código agêntico** no Cursor, Claude Code, Codex e Antigravity ([leia a história de origem](#como-o-swarmcns-foi-construído)). Seus modelos de código e IDEs são os **cérebros**; o SwarmCNS é o **sistema nervoso nativo em Git** que os conecta — fornecendo memória compartilhada (`DECISIONS.md`, GraphRAG `cns recall`, Memória Negativa `cns rewind`), reflexos locais de `$0` antes de acordar um LLM, coordenação e sinalização (`.cns-board/`, locks atômicos, reservas de escopo de arquivos) e homeostase de segurança (guardrails constitucionais, ritmo de orçamento, kill switch `<= 5s`, recibos de verificação à prova de adulteração).

### Por que o SwarmCNS potencializa enxames integrados à IDE

Enxames integrados às IDEs já coordenam subagentes dentro de uma única sessão de chat. O SwarmCNS não os substitui — ele adiciona a **memória persistente, as barreiras de segurança e a ponte entre ferramentas** de que todo enxame real precisa:

- **Memória que sobrevive a reinícios e compactações:** O estado dos cartões, decisões (`DEC-*`), tentativas anteriores com falha (`cns rewind`) e conhecimento híbrido (`cns recall`) sobrevivem a qualquer reset de sessão.
- **Locks atômicos de arquivos e worktrees sem colisões:** Agentes em paralelo reivindicam escopos explícitos e worktrees isoladas antes de editar, evitando sobrescritas silenciosas.
- **Provas criptográficas em vez de confiança cega:** Todo trabalho concluído passa por testes reais, recibos de comando em SHA-256, auditoria entre modelos (`Writer != Auditor`) e regras verificadas em Lean 4.
- **Ponte Metaswarm entre IDEs diferentes:** Conecte uma sessão do Claude Code, um enxame do Antigravity, o Codex CLI e o Gemini CLI no mesmo repositório compartilhando um único quadro e protocolo.

[↑ Voltar ao topo](#índice)

---

## Início rápido (60 segundos)

```sh
# 1. Instale em qualquer repositório Git existente (sem necessidade de npm, Node ou banco de dados)
uvx swarmcns init

# 2. Ou instale diretamente do código-fonte
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo

# 3. Abra o Painel local somente para loopback
python3 cns/epic.py site serve --writable --port 8765
```

> Quer prompts automatizados de 1 linha, plugins oficiais de IDE e upgrades seguros? Veja **[Configuração completa, Plugins oficiais de IDE e Upgrades seguros](#configuração-completa-plugins-oficiais-de-ide-e-upgrades-seguros)** abaixo ou consulte **[QUICKSTART.pt-BR.md](QUICKSTART.pt-BR.md)**.

[↑ Voltar ao topo](#índice)

---






## Índice

> **Árvore completa da arquitetura da plataforma (`1.` – `11.3`):** Quer um mapa hierárquico numerado com todos os subsistemas, integrações, salvaguardas, módulos opcionais, metodologias e manuais do SwarmCNS? Acesse diretamente o **[Mapa de Arquitetura e Capacidades do SwarmCNS (`docs/PLATFORM_ARCHITECTURE_MAP.md`)](../../docs/PLATFORM_ARCHITECTURE_MAP.md)**.

1. [Formas de usar o SwarmCNS](#formas-de-usar-o-swarmcns)
   - [1. Programação no dia a dia em uma única IDE](#1-programação-no-dia-a-dia-em-uma-única-ide)
   - [2. Programação no dia a dia em múltiplas IDEs simultaneamente](#2-programação-no-dia-a-dia-em-múltiplas-ides-simultaneamente)
   - [3. Metaswarms (Enxames de enxames entre chats, IDEs e máquinas)](#3-metaswarms-enxames-de-enxames-entre-chats-ides-e-máquinas)
   - [4. Autopilot Constitucional Inteligente Opcional](#4-autopilot-constitucional-inteligente-opcional)
   - [5. Fábricas de Domínio e Casos de Uso Especializados](#5-fábricas-de-domínio-e-casos-de-uso-especializados)
2. [Novidades na `v2.2.1`](#novidades-na-v221)
3. [Configuração completa, Plugins oficiais de IDE e Upgrades seguros](#configuração-completa-plugins-oficiais-de-ide-e-upgrades-seguros)
4. [Vocabulário básico e modelo operacional](#vocabulário-básico-e-modelo-operacional)
5. [Metaswarms, multi-IDE e segurança multiusuário](#metaswarms-multi-ide-e-segurança-multiusuário)
6. [Servidor MCP nativo, Orquestrador Mestre e pontes de alerta](#servidor-mcp-nativo-orquestrador-mestre-e-pontes-de-alerta)
7. [Tour pelo Painel e vitrine interativa ao vivo](#tour-pelo-painel-e-vitrine-interativa-ao-vivo)
8. [Verificação formal e barreiras de engenharia](#verificação-formal-e-barreiras-de-engenharia)
9. [Instruções para agentes, regras operacionais e Chat do Painel](#instruções-para-agentes-regras-operacionais-e-chat-do-painel)
10. [Módulos opcionais componíveis e blueprints em YAML puro](#módulos-opcionais-componíveis-e-blueprints-em-yaml-puro)
11. [Folha de referência da CLI](#folha-de-referência-da-cli)
12. [Documentação e exemplos](#documentação-e-exemplos)
13. [Limites operacionais](#limites-operacionais)
14. [Como o SwarmCNS foi construído](#como-o-swarmcns-foi-construído)
15. [Contribuições, segurança e créditos multiagente](#contribuições-segurança-e-créditos-multiagente)
16. [Licença](#licença)

---

## Formas de usar o SwarmCNS

Comece no nível que faz sentido para o trabalho de hoje — cada camada usa o mesmo estado em arquivos simples no Git por baixo dos panos, sem nenhuma cerimônia extra quando você trabalha sozinho.

### Escolha seu nível de autonomia (Níveis 0–5)

Comece no **Nível 0** para o dia a dia de programação — cada nível superior é 100% opt-in e mantém por baixo toda a segurança do Git, travas de arquivos e recibos de verificação.

| Nível | Modo | Quem conduz a execução | Ideal para | Comando principal / Ponto de entrada | Guardrails de segurança |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **0** | **Memória Git Solo** | Você + 1 chat de programação | Funcionalidades diárias, correções de bugs e preservação de decisões entre reinícios de chat | `cns new` -> `claim` -> `verify` -> `release` (`/cns-card`) | Zero cerimônia, POSIX `flock`, recibos de verificação SHA-256 |
| **1** | **Loop guiado de próximo cartão** | 1 agente puxando da sua fila priorizada | Avançar continuamente em um backlog pequeno com revisão humana por cartão | `/cns-next` | Checagens de precedência, trava `owns_paths`, `verify` estrito |
| **2** | **Enxames, equipes, painéis e fluxos coordenados** | Chats/IDEs paralelos (`/swarm`) + `13` personas especialistas, `5` equipes nomeadas e painéis dialéticos híbridos opcionais | Mudanças multi-arquivo, colaboração multi-IDE, debates arquiteturais e pipelines SDLC ou de P&D repetíveis | `/swarm` + `/cns-flow`, `/cns-panel`, `cns teams enable` | Travas disjuntas `owns_paths`, personas somente leitura (`can_edit_code: false`), escudos `awaiting: human` |
| **3** | **Canário do Autopilot** *(Primeiro passo autônomo)* | Autopilot local opt-in executando **1 cartão por vez** | Testar execução autônoma com segurança em uma tarefa delimitada ou no `$0` Test Lab | `/cns-autopilot dry-run <epic>` -> `/cns-autopilot start <epic> --once` | Worktree Git isolada, trava Canário onda 1, perfil `basic`, kill-switch `<= 5s` |
| **4** | **Autopilot multi-onda limitado** | Autopilot v2 (`3A–3D`) avançando um DAG multicartão dentro de limites rígidos | Sprints noturnos com autocura limitada e Draft PRs prontos para revisão pela manhã | `/cns-autopilot start <epic> --profile engineer --max-waves 2 --budget-cap-usd 5` | Tetos Green/Amber/Orange/Red, autocura monotônica `3A`, `@verifier` entre modelos, Auto-PR somente Draft |
| **5** | **Autopilot contínuo guiado por reflexos** | Regras locais `Reflex` de `$0` acordando workers apenas em eventos acionáveis | Triagem contínua de Inbox, reparo de CI ou fábricas autônomas de vários dias | `cns reflex eval` + `cns service install` + `/cns-govern` | Constituição `Layer 0.5`, Estúdio de Políticas de 3 escolhas, bloqueio `DEC-*`, rollback causal, barreira humana `L4` |

**Pilha de orquestração opt-in em 4 camadas:** Sempre que o Nível 2+ precisar de estrutura, componha **`13` Personas Especialistas** (`cns personas catalog`), **`5` Equipes Nomeadas** com assentos `human:<handle>` (`cns teams list`), **Painéis Dialéticos Híbridos** (`/cns-panel`) e **Fluxos Componíveis Limitados** (`/cns-flow`, `cns workflow list`) — estritamente silenciosos com custo zero quando não ativados ([Manual de Fluxos, Equipes, Personas e Painéis](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)).

**Experimente os Níveis 3–5 com segurança em 60 segundos (`$0` tokens):** Execute o Advanced Test Lab em sala limpa em um repositório Git temporário descartável antes de tocar no seu projeto real:

```sh
# Executar todas as suítes determinísticas de Autopilot, Breaker, Painel, Equipe e Fluxo ($0 tokens)
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
```

### 1. Programação no dia a dia em uma única IDE

Mesmo com uma única pessoa desenvolvendo em uma única IDE (**Antigravity, Claude Code, Codex ou Cursor**), o SwarmCNS substitui a memória frágil de chat por cartões guiados por especificação, reivindicações atômicas, Git worktrees vinculados e Memória Negativa `cns rewind`. À medida que sua base de código cresce, decisões arquiteturais, correções anteriores (`cns recall`) e recibos de verificação se acumulam no Git em vez de evaporarem quando uma conversa sofre compactação — e, se você abrir dois ou três chats em paralelo dentro da mesma IDE, o SwarmCNS bloqueia os `owns_paths` declarados para que sessões paralelas nunca sobrescrevam os arquivos umas das outras ([Guia do Usuário](../../docs/USER_GUIDE.md) · [Manual de Worktrees e `cns rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md)).

### 2. Programação no dia a dia em múltiplas IDEs simultaneamente

Execute **Antigravity, Claude Code, Codex e Cursor** lado a lado no mesmo repositório em uma única máquina sem convites nem servidores. Cada sessão reivindica seu próprio cartão com bloqueios `owns_paths`, coordena contratos pelo Quadro local entre sessões (`.cns-board/`), permanece protegida contra colisões de sessões bifurcadas (`ForkedSessionError`) e exibe o progresso ao vivo no Painel local em loopback ([Manual de Metaswarm Local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).

### 3. Metaswarms (Enxames de enxames entre chats, IDEs e máquinas)

Um **Metaswarm** coordena múltiplos enxames independentes entre chats de IDE separados, sessões de CLI, laptops de colegas ou contêineres worker na nuvem como uma única equipe coerente. **Sentinelas de Encadeamento de Enxames** integradas permitem que execuções noturnas em várias ondas aguardem de forma limpa até que os commits anteriores passem no CI, enquanto o **Program Orchestrator** opcional (`--role program-lead`) e o **Orquestrador Mestre** supervisionam a execução em múltiplos worktrees. Para colaboradores externos e sincronização entre dispositivos, o SwarmCNS impõe verificação de cadeia de suprimentos fora do repositório (`~/.cns/bin/cns verify-repo`), sandboxes OCI endurecidos e portais públicos sem PII (**Community Team Swarm**).

Duas sessões independentes de `/swarm` no Antigravity (`S4-01` e `S4-02`) foram iniciadas sem nenhuma menção ao quadro de mensagens em seus prompts — ambas se descobriram via `AGENTS.md`, travaram seus escopos de arquivos, negociaram o contrato compartilhado em 5 mensagens encadeadas, passaram em 107/107 testes combinados e pousaram commits sequenciais de forma limpa:

![Negociação Metaswarm ao vivo entre 2 enxames no Quadro do SwarmCNS](../../docs/images/metaswarm-live-negotiation.jpg)

### 4. Autopilot Constitucional Inteligente Opcional

Loops autônomos comuns queimam tokens às cegas e confiam no código de saída `0`. O **Autopilot v2** opcional do SwarmCNS (`--with-module autopilot`) combina a execução limitada de `cns dispatch` com uma **Constituição Padrão de IA do SwarmCNS (`Layer 0.5`)** imutável para agentes, **8 mostradores ajustáveis de autonomia** no **Policy Studio de 3 Opções** (de altamente restrito a busca criativa por objetivos), **Reflexos determinísticos de `$0`**, um **kill switch global de `<= 5s`** e **Causal Decision Rollback** que pausa diante de commits humanos e preserva dependências em diamante ([Manual do Ciclo de Vida Autônomo](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md) · [Manual de Autopilot, Reflexos, Skills e ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)).

> [!TIP]
> **Roteamento Inteligente de Modelos em 3 Camadas (Mantenha execuções contínuas rápidas e econômicas):** A escolha é sempre sua — para manter execuções contínuas de Autopilot rápidas e econômicas sem sacrificar rigor arquitetural ou de revisão:
> 1. **Camada Determinística de `$0`:** Use `cns reflex` e gatilhos `wake_on:` para polling, filtragem de caixa de entrada e triagem de eventos (`$0` em tokens de LLM).
> 2. **Modelos locais ou hospedados otimizados em custo para loops contínuos:** Considere rotear loops longos e autônomos de Autopilot para modelos hospedados localmente (**Ollama**, **LM Studio**, **vLLM**) ou modelos hospedados econômicos (**DeepSeek**, **OpenRouter** Flash/mini) em vez de modelos frontier caros.
> 3. **Modelos Frontier para julgamento de alta alavancagem:** Reserve modelos frontier para arquitetura (`/cns-design`), depuração complexa multiarquivo e auditorias independentes entre modelos com `@verifier` (`Writer != Auditor`).

### 5. Fábricas de Domínio e Casos de Uso Especializados

Como o núcleo do SwarmCNS é composto por cartões nativos em Git, fluxos e portões mecânicos de verificação, o mesmo motor alimenta fluxos especializados por meio de módulos opcionais sem dependências e blueprints:

- **Fábrica de Software:** Transforme entradas em quarentena do `#1 Inbox` (`cns intake`, pontes de e-mail, formulários Turnstile, sincronização Jira/Linear/GitHub) em PRs revisados e testados com Pacotes de Prova `Verified by SwarmCNS` e Confiança de Merge ([Manual de Inbox e Ponte de E-mail](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) · [Manual de Pacotes de Prova de PR](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md)).
- **Fábrica de Conhecimento:** Transforme o know-how disperso da equipe em cartões de conhecimento `KFL`/`DEC` versionados no Git (*Skills*, *Conhecimento de Domínio*, *Acesso a Dados*) ligados ao código e às decisões que governam, pesquisáveis via GraphRAG `O(N)` `cns recall`. **O SwarmCNS nunca exclui, purga nem expira conhecimento silenciosamente** — datas de expiração (`valid_until`, `ttl_days`) são estritamente lembretes não destrutivos de revisão contra obsolescência documental ([Manual de Fábrica de Conhecimento Git-Native](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md)).
- **Pesquisa Teórica:** Acompanhe hipóteses, derivações, refutações e alertas de `stale_premise` em matemática, física e programas de pesquisa ([Manual de Pesquisa e Teoria](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md)).
- **Enxame de Provas em Lean 4:** Coordene de 5 a 100+ agentes paralelos provando teoremas em Lean 4 sobre definições congeladas e arquivos folha disjuntos com verificações automatizadas `#print axioms` ([Manual de Enxames de Provas Lean 4](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)).
- **CRM & Business Operations:** Gerencie pipelines de parceiros/investidores, cadências de contato e listas de observação em fluxos privados ignorados pelo Git com travas rígidas contra commit de PII — distinto de DevOps/SRE ([Manual de CRM & Business Operations](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md)).
- **AutoResearch / Catraca de Avaliação:** Execute loops de otimização com oráculo mecânico ao estilo Karpathy (`greedy` ou `beam` top-$k$) com scripts de avaliação travados e placares somente de adição ([Manual de Experimentos e AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).
- **Orquestrador Mestre / Chief of Staff e Frota de Bots Externa:** Conecte OpenClaw, Claude Desktop/Cowork, Antigravity, Cursor, Gemini CLI ou bots externos de redes sociais/favoritos/e-mail via MCP de menor privilégio (`73` ferramentas, `6` perfis com padrão compacto `core` de `20` ferramentas; `inbox_only` `2` ferramentas com `cns_intake_add` e `cns_intake_resolve` restrito ao criador; `--profile cos` `71` / `--profile full` `73`) para supervisionar engenharia multirrepositório, streams de comunidade/vendas/suporte e repositórios pessoais de notas ([Manual MCP Chief of Staff](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Bots Externos e Streams Automatizados](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md) · [Manual de Frota de Bots Autônoma](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)).
- **SRE & Operações de Incidentes:** Execute varreduras de saúde estritamente somente leitura em múltiplos planos, isole anomalias em cartões `INC-*`/`BUG-*` e feche ciclos de postmortem sem culpabilização ([Manual de SRE & Operações de Incidentes](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md)).
- **Projeto Demo, Advanced Test Lab e Laboratório de Colisões:** Explore a vitrine integrada com 16 épicos, execute o Advanced Test Lab de 8 suítes por `$0` e o benchmark de escala caótica com 20–50 agentes, ou teste localmente em 30 segundos a coordenação multi-IDE ao vivo sob estresse ([Manual do Projeto Demo e Laboratório de Colisões](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md) · [Advanced Test Lab](../../examples/advanced-test-lab/README.md)).

[↑ Voltar ao topo](#índice)

---

## Novidades na `v2.2.1`

**`v2.2.1`: Auto-manutenção `$0` opt-in (`cns housekeep`), Campos de Presença Supervisionada de Primeira Classe, Correção SPDX em `DOC-02`/`DOC-03`, Paridade na Catraca AST de Bloqueios, Selo de Cadência Localizado e Roteamento para a Discussion `#8`** *([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13) · [Guia de Instalação](../../docs/INSTALLATION.md) · [Verificação](../../docs/VERIFICATION.md))*:

> **Núcleo enxuto por padrão — todas as personas, equipes, fluxos de trabalho componíveis, painéis, portões, auto-manutenção e roteamento de modelos são 100% opt-in.**

- **Auto-manutenção `$0` opt-in (`cns housekeep --dry-run`):** Quando habilitada (`housekeeping.enabled: true`), o SwarmCNS executa uma varredura sem exclusões e sem desperdício em limites seguros (`post_checkpoint`, `post_gc`, `post_wave`) ou periodicamente — fechando automaticamente épicos entregues, removendo reservas expiradas do quadro, reaquecendo índices Recall/busca desatualizados, abrindo cartões de entrada deduplicados (`Tier 2`) e escalando questões de política/doctor ao proprietário (`Tier 3`) sob um **portão de ação em Lean 4 de `576` estados** (`HousekeepActionGateMatrix.lean`, elevando a verificação formal para `65` módulos Lean 4 / `569` teoremas públicos) e duas ferramentas MCP (`cns_housekeep_plan`, `cns_housekeep_run`, expandindo o MCP para `35/35/2/20/71/73`) ([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)).

- **Presença Supervisionada de Primeira Classe e Catracas AST de Ordem de Bloqueio:** Promove `autopilot` para `VALID_PRESENCE_ROLES` e preserva nativamente `supervisor_run_id`, `supervised_by_autopilot`, `wave_card_ids` e `max_workers` em `cns_board.record_presence()`, simplificando a ponte de ondas Antigravity `/swarm` para uma única gravação atômica enquanto registra `autopilot_quarantine_lock` e `autopilot_fuse_lock` na catraca estática ([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)).
- **Correção SPDX em `DOC-02`/`DOC-03`, Selo de Cadência Localizado e Discussion `#8`:** Evita que tokens Fair Source e SPDX (`FSL-1.1-Apache-2.0`, `Apache-2.0`, `GPL-2.0`, etc.) gerem falsos alertas de versão obsoleta no `cns doctor`, localiza a pílula de cadência de relatórios do Painel nos 14 idiomas e direciona os anúncios de release para a Discussion `#8` fixada ([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)).

### Lançamentos Recentes (`v1.9.3`–`v2.2.0`)

- **`v2.2.0` — Confiabilidade Autônoma no Autopilot v2.2, Leases Remotos Multiusuário, Concorrência por Épico, Ponte de Ondas Antigravity `/swarm`, `/cns-autopilot` e UI de Orquestração Zero-Tax ([`CHANGELOG.md#220--2026-12-13`](../../CHANGELOG.md#220--2026-12-13)):** Relatórios periódicos de `$0` (`cns autopilot report`, `cns_autopilot_report` MCP `34/34/2/20/69/71`, webhooks `autopilot_status_digest`), Matriz de Escalonamento em 4 Níveis + entrega Stop-and-Ask em 4 partes, vigilante de travamento no turno, quarentena de cartões (`cns autopilot unquarantine`) e fusível de falhas consecutivas, tetos de sessão e análise real de custos, leases remotos Git CAS e sincronização por onda, multi-Autopilot por épico (`--allow-shared-epic`), `--llm-proxy` opt-in (`127.0.0.1` + `CNS_RUN_TOKEN`), `ControlLoopAuthorityGateMatrix.lean` de **`1,600` estados** (`64` módulos Lean 4 / `561` teoremas públicos / `725` totais, `0 sorry`) + `CnsSwarmAutopilotBridge.tla` (`11` modelos TLA+ / `22/22` configs), ponte `antigravity-swarm`, `/cns-autopilot` (`18ª` skill / `17º` comando slash) e Níveis de Autonomia 0–5, UI em `14` idiomas e seis correções essenciais de confiabilidade.

- **`v2.1.0`:** Roteamento de ingestão multifluxo MCP/e-mail (`cns_routing.py`, `IntakeRoutingGateMatrix.lean` `96` estados) + gerador Cloudflare Email Worker multiendereço, GC não destrutivo de cartões entregues (`DOC-21`, `cns gc --shipped`), perfil MCP compacto `core` de `20` ferramentas + fechamento `cns_intake_resolve` por criador, SPI de extensões `cns_extensions.py`, portal de registro sem telemetria (`https://updates.swarmcns.ai`), endurecimento de `install.py --upgrade` & `cns doctor --fix`, e o Test Lab 7+1 de `$0` com benchmarks de escala caótica de 20–50 agentes ([`CHANGELOG.md#210--2026-12-13`](../../CHANGELOG.md#210--2026-12-13)).

- **`v2.0.1`:** Integridade estrita unificada de recibos de PR, heurística de enfraquecimento de testes em nível de diff, hook local opcional de escopo de reivindicação, saída de CLI FinOps honesta para usos não medidos ou sem preço, detecção de loops alternados de retry `A/B/A/B`, âncora monotônica `Acked At` no Owner Inbox, `StaleClaimEpochError` estruturado e diagnósticos de atividade de 4 sinais, e renovação visual neural splat coral sobre azul-marinho ([`CHANGELOG.md#201--2026-12-13`](../../CHANGELOG.md#201--2026-12-13)).

- **`v2.0.0`:** Rebranding de EOS para **SwarmCNS™ (`CNS`)** (`swarmcns.ai`, `github.com/swarmcns/swarmcns`, PyPI `swarmcns`, `ai.swarmcns/swarmcns`), licenciamento Fair Source (`FSL-1.1-Apache-2.0`) Core + `Apache-2.0` Edge (`docs/LICENSING.md`), padrões canônicos `cns/` + `DOC-20` (`cns doctor --fix-legacy-paths` / `cns migrate`) e compatibilidade de leitura dupla sem quebras para repositórios legados `_eos/` ([`CHANGELOG.md#200--2026-12-12`](../../CHANGELOG.md#200--2026-12-12)).

- **`v1.10.4`:** Blueprint Design Direction Sprint e fluxo `design-to-delivery`, persona `product_designer` somente leitura e equipe `design_studio`, auto-refresh do Painel mais silencioso, polimento de FinOps e documentação de Upgrades Seguros mais curta ([`CHANGELOG.md#1104--2026-12-12`](../../CHANGELOG.md#1104--2026-12-12)).

- **`v1.10.3`:** `install.py --upgrade` rápido em comando único (`< 5s`) com ingestão automática de FinOps restrita ao repositório, logs de sessão do Claude Code e do Codex restritos ao repositório, botão **Importar Custos de IDE** com 1 clique nos 14 idiomas da UI do Painel, polling `304` compatível com a RFC e QA obrigatório ao vivo no navegador antes de cada push ([`CHANGELOG.md#1103--2026-12-11`](../../CHANGELOG.md#1103--2026-12-11)).
- **`v1.10.2`:** Ingestão em lote `O(N)` de uso FinOps com bloqueio único, avisos de análise limitados, resiliência a diretórios ilegíveis, alias `--since-hours` e preços iniciais de `gpt-6` / `codex-auto` ([`CHANGELOG.md#1102--2026-12-11`](../../CHANGELOG.md#1102--2026-12-11)).
- **`v1.10.1`:** `site serve` em menos de 3s, `check_privacy` e `doctor --ack` rápidos, busca SQLite de cartões `< 100ms`, fast-file em `< 1s` com paridade em `bug`, auto-sentinelas passivas, correção de `PreToolUse` no Antigravity, ingestão de transcrições FinOps multi-IDE e âncoras de watchdog `Acked At` ([`CHANGELOG.md#1101--2026-12-11`](../../CHANGELOG.md#1101--2026-12-11)).
- **`v1.10.0`:** Equipes Nomeadas de Agentes (`4`), `12` personas especialistas, fluxos componíveis (`/cns-flow`), Painéis Dialéticos Híbridos (`/cns-panel`), roteamento de modelos por tarefa (`cns models`), leases Git CAS remotos, Provas de PR com Base Aprovada, Modo Fork para Contribuidores, portões opt-in de Plano/QA e `69` ferramentas MCP respaldadas por `63` módulos Lean 4 e `10` modelos TLA+ ([`CHANGELOG.md#1100--2026-12-11`](../../CHANGELOG.md#1100--2026-12-11)).
- **`v1.9.3`:** Privacidade defensiva consciente de postura (`public`/`private_may_publish`/`private_team`/`local_only`), `cns audit-public` offline em 5 planos, criação rápida de cartões em `< 3s` + `cns_yaml_fallback.py` em stdlib pura, catraca de orçamento de contexto na CI e UI de Privacidade em Configurações em 14 idiomas ([`CHANGELOG.md#193--2026-12-10`](../../CHANGELOG.md#193--2026-12-10)).

<details>
<summary><b>Novidades na `v1.10.0`, `v1.9.3`, `v1.9.2`, `v1.9.1`, `v1.9.0` e lançamentos anteriores</b></summary>

- **`v1.10.0` — Equipes Nomeadas de Agentes, `12` Personas Especialistas, Fluxos Componíveis (`/cns-flow`), Painéis Dialéticos Híbridos (`/cns-panel`), Roteamento de Modelos (`cns models`), Governança de Fluxos, Leases CAS Remotos e Portões Opt-In de Plano/QA ([`CHANGELOG.md#1100--2026-12-11`](../../CHANGELOG.md#1100--2026-12-11) · [Fluxos, Equipes, Personas e Painéis](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md) · [Portões de Qualidade, Leases Remotos e Modo Fork](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md)):** `4` Equipes Nomeadas de Agentes opt-in + `12` Personas Especialistas opt-in (`cns personas`/`teams`), `3` fluxos iniciais componíveis (`cns workflow`/`loop evaluate`, `/cns-flow`), Painéis Dialéticos Híbridos com assentos humanos ao vivo (`cns panel`, `/cns-panel`), `breakthrough-discovery`, roteamento de persona/modelo/metodologia no Autopilot + `--kind consult` + Gherkin AC + `docs_sync`, `$0` `backlog hygiene` e `bulk` em dry-run, guarda de cartões `PreToolUse`, `cns models` (`12` predefinições + OpenRouter), `skills.trusted_catalogs` opt-in, Skeptic por fluxo + `--override-skeptic` em 3 níveis + Desfazer de 10s na Lixeira, `$0` `wait-card`, leases Git CAS remotos (`cns lease`), Provas de PR Monotônicas com Base Aprovada + atestações SLSA no PyPI, `gh work-issue` + Modo Fork, `plan-gate`/`qa-gate` opt-in, `cns sandbox reviewer`, `$0` `cns digest`, `cns deps check`, `69` ferramentas MCP (`33/33/1/67/69`, `2025-06-18`), `16` comandos slash / `17` skills, `63` módulos Lean 4 (`550` teoremas públicos) e `10` modelos TLA+ (`20` configs).

- **`v1.9.3` — Privacidade Consciente de Postura, Auditoria `cns audit-public` em 5 Planos, Criação Rápida de Cartões em `< 3s` e Catraca de Orçamento de Contexto na CI ([`CHANGELOG.md#193--2026-12-10`](../../CHANGELOG.md#193--2026-12-10) · [Modelo de Segurança](../../SECURITY.md)):** Quatro posturas de repositório (`public`, `private_may_publish`, `private_team`, `local_only`), pins humanos fora de banda, exceções TOCTOU apenas humanas (`VisibilityExceptionGateMatrix.lean`), divisões unidirecionais `PRIV-06` `Private -> Public`, `cns audit-public` offline em 5 planos, `< 3s` `cns new --private --auto-id` com fallback YAML em stdlib pura, catracas de orçamento de contexto sempre ativo na CI e `58` módulos Lean 4 / `480` teoremas públicos.

- **`v1.9.2` — Reformulação Editorial e de Posicionamento, Arquitetura Padrão em 5 Partes em Todos os 41 Manuais e Guia de Roteamento Inteligente de Modelos ([`CHANGELOG.md#192--2026-12-10`](../../CHANGELOG.md#192--2026-12-10) · [Guia de Estilo de Docs](../../docs/DOCS_STYLE_GUIDE.md)):** Posicionamento inovador de **sistema nervoso agêntico** e **"Supercharger, Não Redundante"**, Índice movido para cima, 5 *Formas de usar o SwarmCNS* em linguagem direta, prova ao vivo com 2 enxames, arquitetura uniforme em 5 partes nos `41` manuais, clareza sobre validade não destrutiva na Fábrica de Conhecimento, reposicionamento de `CRM & Business Operations`, recomendação de Roteamento Inteligente de Modelos em 3 Camadas e sincronização SHA-256 de 14 arquivos `docs/i18n/`.

- **`v1.9.1` — Endurecimento Full-Stack de Segurança e Controle, Guarda de Comandos Destrutivos (`cns guard`), Auto-Sentinelas Sempre Ativas, Serviços em Segundo Plano Multiplataforma e Entrada Turnstile ([`CHANGELOG.md#191--2026-12-10`](../../CHANGELOG.md#191--2026-12-10) · [Manual de Serviços em Segundo Plano](../../docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md)):** Adicionou `cns guard check-cmd` + `/freeze` em Python puro respaldado pelo módulo Lean 4 #57 (`DestructiveGuardGateMatrix.lean`), `cns skills context-bill` passivo, portões mecânicos `review_contract` e interoperabilidade MIT `garrytan/gstack`; manutenção automática de `.cns-board/sentinels/` por épico; `cns service` multiplataforma sem root (`launchd`, `systemd --user`, Agendador de Tarefas do Windows); formulário web Cloudflare Turnstile; presets LLM DeepSeek, xAI/Grok, Groq e Mistral (`local` + `11` presets); `--client codex` (`16` presets MCP); `60` ferramentas MCP (`25/25/1/58/60`, MCP `2025-06-18`); indexação de snapshot a frio `2×+` mais rápida; e `24` correções transversais de segurança/controle (`57` módulos Lean 4 / `471` teoremas, `9` modelos TLA+, `41` manuais, `84` FAQs, `2.178` chaves de UI × 14 idiomas, Sim-Lab de `12` cenários).

- **`v1.9.0` — Ciclo de Vida Autônomo de Projetos, Constituição Padrão de IA (`Layer 0.5`), Suporte em Dois Níveis (`support@swarmcns.ai`) e Fábrica de Conhecimento Git-Native ([`CHANGELOG.md#190--2026-12-09`](../../CHANGELOG.md#190--2026-12-09)):** Padrão Zero-Tax sem Autopilot, Constituição Padrão de IA do SwarmCNS em 5 Artigos (`Layer 0.5`), Policy Studio de 3 Opções (`9` modelos, `8` mostradores, Modo Shadow), Autopilot v2 (`3A–3D`), Causal Decision Rollback, Suporte em Dois Níveis (`support@swarmcns.ai`) + MCP HTTP em loopback (`owner_readonly`), Fábrica de Conhecimento Git-Native (`KFL`/`DEC`), GraphRAG `O(N)` `cns recall`, Links entre Repositórios, `wait-human`, Arquivo/Lixeira reversíveis, `DOC-19` e `/cns-govern`.

- **`v1.8.0` — Fábrica de IA Inbox-to-Ship, Ponte de E-mail, `/cns-design` Rigoroso e Automação de Playbooks de Release ([`CHANGELOG.md#180--2026-12-09`](../../CHANGELOG.md#180--2026-12-09)):** Fluxo `#1 Inbox` em quarentena (`cns intake`) + MCP cego `inbox_only` + Ponte Dual de E-mail, Doctor `DOC-18` (`--fix-stale-locks`), Playbooks de Release personalizáveis (`rel init-playbook`/`gate-check`), `/cns-design`, `ready --score`, `Merge Confidence` de Prova de PR, `cns_factory.yaml` e `--client gemini-cli` independente.

- **`v1.7.0` — Autopilot Opcional e Kernel de Segurança Layer-1 ([`CHANGELOG.md#170--2026-12-09`](../../CHANGELOG.md#170--2026-12-09) · [Manual de Autopilot e ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)):** Autopilot opcional `cns dispatch` (`modules/autopilot/`), retículos de capacidades imutáveis `allow:`/`deny:` na Layer-1, ritmo de orçamento Green/Amber/Orange/Red, kill-switch global `<= 5s` (`os.killpg` + pausa do quadro), árvore reativa `$0.00` `cns reflex`, `cns skills` fixadas por SHA-256, adaptador nativo `cns acp serve` JSON-RPC 2.0 e integração SuperPlane × `Verified by SwarmCNS`.

- **`v1.6.0` — Plano de Controle Open-Source de Fábrica de Software de IA ([`CHANGELOG.md#160--2026-12-09`](../../CHANGELOG.md#160--2026-12-09)):** `cns recall` local híbrido (FTS5 de tabela dupla + decaimento de 45 dias + pontes de grafo de 2 saltos), gatilhos condicionais somente leitura `wake_on:` (`DOC-16`), `cns bakeoff` em dupla pilha de papéis (placar SVG `1200×630`), Cenários Holdout (`verify --holdout`), Personas Tipadas (`can_edit_code: false`), Salas ao Vivo `#epic`, `$0` `cns sim-lab` empacotado no wheel, `cns top --portfolio`, FinOps OTLP/OpenCode/Devin e presets `zed`/`goose`/`amp`.

- **`v1.5.0`–`v1.5.2` — Auditoria de Segurança, Selos Universais `Verified by SwarmCNS` e Pacote Power Fleet ([`CHANGELOG.md#152--2026-12-09`](../../CHANGELOG.md#152--2026-12-09)):** Paridade `exclude_private` ponta a ponta, selos `Verified by SwarmCNS` para push direto e release, Git worktrees nativos (`claim --worktree`), Memória Negativa `cns rewind`, Sala de Controle no Terminal `cns top`, placares empíricos de FinOps e comandos slash nativos `/cns*`.

- **`v1.0.0`–`v1.4.0` — Pacotes de Prova de PR, `cns init`, `cns replay`, Portão Entre Modelos, Trackers e UI RTL em 14 Idiomas ([`CHANGELOG.md#140--2026-12-09`](../../CHANGELOG.md#140--2026-12-09)):** Action de Prova de PR `Verified by SwarmCNS` em 5 linhas, `uvx swarmcns init` em 10 segundos, filmes de build zero-CDN `cns replay`, `Writer != Auditor` opcional, pacote PyPI + bundles de marketplace, sincronização Jira/Linear/Trello/Notion/Salesforce/Sentry, segurança contra `/fork` (`ForkedSessionError`) e Painel RTL em 14 idiomas.

Detalhes técnicos completos e histórico de versões: **[CHANGELOG.md](../../CHANGELOG.md)** · **[Última Release](https://github.com/swarmcns/swarmcns/releases/latest)**

</details>

[↑ Voltar ao topo](#índice)

---

## Configuração completa, Plugins oficiais de IDE e Upgrades seguros

Para integração automatizada com 1 prompt ou uma cópia de teste sem risco, use a **[Opção A no QUICKSTART.pt-BR.md](QUICKSTART.pt-BR.md#1-opção-a-configuração-automatizada-com-seu-agente-de-programação-recomendado)** ([GET_STARTED_PROMPT.md](../../instructions/GET_STARTED_PROMPT.md) · [DRY_RUN_PROMPT.md](../../instructions/DRY_RUN_PROMPT.md)). Abaixo estão a configuração manual completa, o fluxo do Dia 1, a arquitetura de plugins e o caminho de upgrade.










### Opção B: Configuração manual (CLI passo a passo)

#### 1. Instale o SwarmCNS no seu projeto (`cns init` em 10 segundos ou PyPI / `install.py`)

Inicialize qualquer repositório Git em 10 segundos com `uvx swarmcns init` (`cns init` — X-Ray seguro somente leitura do repositório, marcadores reversíveis `<!-- cns:start -->` em 13 clientes incluindo `gemini-cli` e `--uninstall`), instale `cns` e `cns-mcp` globalmente a partir do PyPI (`pip install swarmcns`), ou copie o **runtime completo e autocontido do SwarmCNS** para um repositório sem nunca sobrescrever seu `AGENTS.md`:

```sh
# Integração em 10 segundos (visualize antes o X-Ray somente leitura, ou instale a CLI independente via PyPI)
uvx swarmcns init --dry-run
pip install swarmcns
```

```sh
# Instalação simples — runtime completo do SwarmCNS, sem cartões de exemplo (recomendado para repos existentes)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo

# Instalação inicial (starter) — adiciona um épico de exemplo de integração com 4 cartões (specs/EPIC_000_CNS + specs/CNS_HOME.md)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# Módulos opcionais de domínio (repetível: autopilot, experiments, github_bridge, lean, ops, releases, theory, trackers)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-module experiments --with-module releases

# CLI Global Confiável opcional (~/.cns/bin/cns) e pacote de plugin de IDE (antigravity | claude | cursor | codex | opencode | cline | roo)
python3 /path/to/swarmcns/scripts/install_global.py
python3 /path/to/swarmcns/scripts/install_plugin.py --target antigravity
```

Adicione os arquivos locais gerados pelo SwarmCNS ao seu `.gitignore` (ou execute `python3 cns/epic.py doctor --fix-gitignore`):

```gitignore
.cns-site/
.cns-chat/
.cns-board/
.cns-local/
**/.cns.lock
cns/cns_local_streams.yaml
```

#### 2. Fluxo de trabalho essencial do Dia 1 (após instalado)

Você não gerencia o SwarmCNS digitando comandos de cartão de baixo nível manualmente — seus agentes de programação executam `claim`, `release`, `comment` e `validate` automaticamente assim que `cns/CNS_AGENT_RULES.md` estiver conectado à sua ferramenta (`AGENTS.md`, `CLAUDE.md` ou `.cursor/rules/cns.mdc`):

1. **Adote um repositório existente — ou planeje um novo projeto com seu agente:**
   - **Base de código existente:** Cole **[instructions/ADOPT_EXISTING_REPO_PROMPT.md](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md)** no seu agente de programação para que ele leia seus PRDs, roadmap e código existentes e mapeie o trabalho ativo em épicos do SwarmCNS sem renomear documentos existentes ([Manual de Adoção de Repositório Existente](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md)).
   - **Projeto novo:** Diga ao seu agente de programação o que você está construindo e peça para ele escrever seu primeiro épico, especificações e cartões de trabalho — invocando um **Crucible** (revisão paralela de especialistas em segurança/arquitetura/UX) ou o blueprint integrado `hardened-epic` do SwarmCNS sempre que um design envolver alto risco ([Manual de Boas Práticas e Crucibles](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md)).
2. **Abra o Painel ao vivo:** Inicie o Painel local gravável (ou o modo Portfólio Multi-Repositório via `~/.cns/bin/cns` após executar `scripts/install_global.py`) para inspecionar o Mapa do Metrô (Subway Map), priorizar sua fila Kanban por arrastar e soltar e aprovar decisões abertas:

```sh
# Painel de repositório único (apenas loopback 127.0.0.1)
python3 cns/epic.py site serve --writable --port 8765

# Painel de Portfólio Multi-Repositório (requer scripts/install_global.py)
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765
```

3. **Inicie seu agente ou agentes paralelos:** Peça ao seu agente de programação — ou inicie uma tarefa paralela multiagente (como subagentes do Claude Code / Codex / Cursor, `/swarm` do Antigravity ou um Metaswarm multi-IDE) — para pegar o trabalho pronto em `specs/CNS_HOME.md`. O SwarmCNS cuida automaticamente de travas atômicas de cartões, escopos de arquivos declarados, decisões somente acréscimo, evidências vinculadas por hash e validação rigorosa nos bastidores.

> Quer ver os comandos exatos da CLI que seus agentes executam por baixo dos panos — ou rodar verificações avançadas, controles de pausa/retomada, varreduras de segurança e comandos de módulos por conta própria? Vá para a **[Folha de referência da CLI](#folha-de-referência-da-cli)**.

### Testar o SwarmCNS diretamente neste checkout (Demo Project)

Quer experimentar antes de tocar no seu próprio repositório? Execute a suíte de testes e explore o **Demo Project** sintético com 16 épicos diretamente dentro do seu checkout do SwarmCNS:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q

# Inspecione o Demo Project ou inicie seu Painel interativo (apenas loopback 127.0.0.1)
python3 framework/epic.py stale --strict --repo examples/showcase-demo
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

### Atualizações seguras

Atualizar um repositório existente leva segundos: o SwarmCNS preserva a configuração do seu repositório, rodapés personalizados e o `AGENTS.md`, bloqueia sobrescritas inseguras sobre reivindicações ativas (passe `--force` somente se um cartão abandonado ainda estiver `in_progress`), executa o **Post-Upgrade Doctor** rápido com `--no-epics` e atualiza automaticamente a telemetria de FinOps de 7 dias restrita ao repositório (`--no-ingest` para pular) ([Guia de Instalação](../../docs/INSTALLATION.md)):

```sh
# 1. Baixe a versão mais recente do SwarmCNS (ou execute `pip install -U swarmcns` se instalado via PyPI)
git -C /path/to/swarmcns pull

# 2. Atualize seu repositório com um único comando rápido (doctor rápido + atualização de FinOps restrita ao repositório incluídos)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade

# 3. Atualize a CLI Global Confiável (`~/.cns/bin/cns`) e quaisquer plugins de IDE instalados
python3 /path/to/swarmcns/scripts/install_global.py --upgrade --upgrade-plugins

# 4. Reinicie seu Painel local para carregar a UI atualizada (com "Importar Custos de IDE" em 1 clique no FinOps)
cd /path/to/your-repo && python3 cns/epic.py site serve --writable
```

### Plugins oficiais de IDE vs. Instalação no repositório (Zero conflito)

O SwarmCNS possui três camadas separadas e sem sobreposição — portanto instalar o plugin de IDE e atualizar diretamente pelo repositório **nunca entra em conflito**:

| Camada | Localização | O que oferece | Como atualizar |
| :--- | :--- | :--- | :--- |
| **1. Runtime por repositório** | `<repo>/cns/` | CLI local do repo, regras (`cns/CNS_AGENT_RULES.md`), modelos, blueprints e Painel local | `scripts/install.py --destination <repo> --upgrade` |
| **2. CLI Global Confiável** | `~/.cns/trusted/` & `~/.cns/bin/cns` | Painel de Portfólio Multi-Repositório, verificação zero-trust de repos externos e o binário ao vivo do servidor MCP | `scripts/install_global.py --upgrade` |
| **3. Plugin oficial de IDE** *(opcional, recomendado)* | `~/.gemini/config/plugins/cns/` (or `~/.claude/`, `~/.cursor/`, `~/.codex/`, `~/.config/opencode/`, `~/.cline/`, `~/.roo/`, `~/.config/zed/`, `~/.config/goose/`, `~/.config/amp/`) | Registra automaticamente o servidor **Chief of Staff MCP** de `71` ferramentas (`cos`) em todos os workspaces, instala os **17 comandos slash nativos `/cns*`** (incluindo `/cns-autopilot`, `/cns-panel`, `/cns-flow`, `/cns-design` e `/cns-govern`) + **`18` skills** sob demanda (zero inchaço de contexto sempre ativo) e adiciona uma regra-ponteiro de 8 linhas | `scripts/install_plugin.py --target all --upgrade` *(ou adicione `--upgrade-plugins` ao `install_global.py`)* |

- **Por que instalar o plugin se você já instala o SwarmCNS por repositório?** A instalação no repositório fornece aos agentes os arquivos locais `cns/` dentro daquele projeto; o plugin conecta automaticamente `~/.cns/bin/cns mcp serve --profile cos` no **Antigravity, Claude Code, Cursor (Grok Build), Codex, OpenCode, Cline, Roo Code, Zed, Goose, Amp ou Hermes** em *todos* os seus repositórios, envia automaticamente diretivas não lidas do quadro no Antigravity antes de cada turno e carrega checklists detalhados do SwarmCNS sob demanda em vez de consumir o orçamento de regras globais sempre ativas.
- **Suporte a marketplaces e registros de 6 ecossistemas:** Ao lado do instalador local (`scripts/install_plugin.py`), o SwarmCNS fornece manifestos nativos para **Antigravity**, **Claude Code** (`/plugin marketplace add swarmcns/swarmcns`), **Cursor / Grok Build** ([.cursor-plugin/plugin.json](../../.cursor-plugin/plugin.json)), **OpenAI Codex / `skills.sh`** (`npx skills add swarmcns/swarmcns`), **Nous Research Hermes** ([plugins/hermes-swarmcns/README.md](../../plugins/hermes-swarmcns/README.md)) e o **Registro Oficial de MCP** ([server.json](../../server.json)).
- **E se você atualizar o repositório ou a CLI global antes de atualizar o plugin?** Nada quebra — a configuração MCP do plugin executa `~/.cns/bin/cns` ao vivo e sua regra-ponteiro de 8 linhas delega diretamente para o `cns/CNS_AGENT_RULES.md` de cada repositório. Apenas a cópia opcional da skill `cns-workflow` pode ficar defasada, e o **`DOC-10`** no `epic.py doctor` (além de `install_global.py --upgrade`) alerta você automaticamente nas IDEs instaladas quando houver uma atualização disponível ([Manual de Plugins de IDE e Ponte GitHub](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)).

```sh
# 1. Instale a CLI Global Confiável (~/.cns/bin/cns) uma única vez
python3 /path/to/swarmcns/scripts/install_global.py

# 2. Instale o plugin de IDE para a sua ferramenta (antigravity | claude | cursor | codex)
python3 /path/to/swarmcns/scripts/install_plugin.py --target antigravity

# 3. Mais tarde, atualize todos os plugins de IDE já instalados em um único comando (nunca toca em IDEs não usadas)
python3 /path/to/swarmcns/scripts/install_plugin.py --target all --upgrade
```

### Escolha seu fluxo de trabalho (8 guias rápidos)

Comandos completos prontos para copiar e colar estão em **[QUICKSTART.pt-BR.md](QUICKSTART.pt-BR.md)** e nos **[46 Manuais Operacionais](../../docs/handbooks/README.md)**:

1. **Solo Coding:** Execute um único agente de programação com especificações persistentes, cartões atômicos, evidências vinculadas por hash e um Painel local ao vivo ([Guia do Usuário](../../docs/USER_GUIDE.md)).
2. **Enxame Local Multi-IDE:** Execute `/swarm` do Antigravity, Claude Code, Codex e Cursor juntos no mesmo repositório sem colisões de arquivos ([Manual de Metaswarm Local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
3. **Enxame de Equipe Comunitária e Portal Público:** Convide colegas ou contribuidores externos com verificação zero-trust, execução em sandbox e widgets públicos incorporáveis de progresso ([Manual do Portal de Enxame Comunitário](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)).
4. **Enxame de Provas Lean 4:** Coordene agentes paralelos provando teoremas sobre definições bloqueadas e arquivos de prova folha disjuntos com verificações automáticas de axiomas ([Manual de Enxames de Provas Lean 4](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)).
5. **AutoResearch / Catraca de Avaliação (Eval Ratchet):** Execute loops autônomos de benchmark ou otimização com scripts de avaliação travados e um ranking somente acréscimo ([Manual de Experimentos e AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).
6. **Orquestrador Mestre / Chief of Staff:** Conecte um assistente executivo sempre ativo (OpenClaw, Claude Desktop, Antigravity, Cursor, VS Code) via MCP nativo para monitorar, triar e direcionar múltiplos repositórios ([Manual do MCP Chief of Staff](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Manual do Orquestrador Mestre](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).
7. **Demo Project e Collision Lab:** Explore o **Demo Project** incluído com 16 épicos ou faça testes de estresse na coordenação multi-IDE ao vivo em um **Collision Lab** descartável de 30 segundos ([Manual do Demo Project e Collision Lab](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)).
8. **Teste seguro do Autopilot (`/cns-autopilot` e Test Lab `$0`):** Pré-visualize com `/cns-autopilot dry-run <epic>`, inspecione resumos de status (`cns autopilot report`) ou execute o Advanced Test Lab de `$0` antes de iniciar ondas Canário limitadas ([Manual de Autopilot e ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)).

[↑ Voltar ao topo](#índice)

---

## Vocabulário básico e modelo operacional

O SwarmCNS usa um pequeno vocabulário compartilhado para humanos e agentes (veja **[docs/VOCABULARY.md](../../docs/VOCABULARY.md)** para o dicionário completo e guia de prompts):

- **Épico (Epic):** Uma iniciativa coesa, onda de funcionalidades ou trilha de pesquisa com seu próprio estatuto, grafo de dependências e registro de decisões somente acréscimo.
- **Especificação (Spec):** A verdade de design (*o que* construir ou verificar). As especificações permanecem limpas e nunca duplicam caixas de seleção de status ao vivo.
- **Cartão (Card):** A fonte única de verdade para o estado ao vivo — status, dependências, trava de agente ativa, escopo de arquivos declarado, histórico, comentários e evidências vinculadas por hash.
- **Fluxo (Stream):** Qualquer raia nomeada de cartões exibida no Painel — épicos de engenharia, bugs, ideias adiadas, listas de observação, notas de pesquisa ou trilhas privadas de CRM/ops ignoradas pelo Git.
- **Enxame (Swarm):** Um coordenador e seus subagentes executando dentro de um chat em uma máquina.
- **Metaswarm:** Um enxame de enxames abrangendo múltiplos chats, ferramentas de programação, notebooks de colegas ou contêineres workers na nuvem — todos coordenados por meio de um único estado compartilhado do SwarmCNS.
- **"Transformar em cartão" ("Card it"):** Transforme qualquer ideia, bug, decisão ou acompanhamento em um cartão durável para que nada se perca no histórico do chat.
- **Práticas nomeadas de rigor:** Invoque fluxos estruturados sob demanda — **Crucibles** (revisões paralelas de especialistas), auditorias **Cold-Eye & Align**, **Cross-Seam Bug Hunts** e **Architectural Hardening** ([Manual de Boas Práticas](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md)).

### O que torna o SwarmCNS diferente

| Capacidade | Por que importa | Aprofundamento |
| :--- | :--- | :--- |
| **Zero banco de dados, zero aprisionamento** | Python 3.10+ stdlib puro + `PyYAML`. Tudo vive em arquivos Git simples bem ao lado do seu código. | [Arquitetura](../../docs/ARCHITECTURE.md) |
| **Agnóstico a modelo, zero imposto de API** | O núcleo do SwarmCNS nunca chama um LLM nem exige chaves de API — seus agentes de programação atuais operam diretamente nos arquivos do SwarmCNS. | [FAQ](../../docs/FAQ.md) |
| **Metaswarms ao vivo multi-IDE e entre dispositivos** | Chats separados, ferramentas de IA diferentes e máquinas de colegas coordenam ao vivo via travas atômicas, escopos de arquivos e um quadro sincronizado via Git — sem backend na nuvem. | [Metaswarm Local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) |
| **Segurança Zero-Trust e sandboxing de participantes** | Zero atrito no seu próprio repositório solo; ao entrar no repositório de outra pessoa, o SwarmCNS varre em busca de armadilhas ocultas, impõe sandboxing por contêiner e limita seu gasto diário de computação/tokens. | [Modelo de segurança](../../SECURITY.md) |
| **Servidor MCP nativo e Orquestrador Mestre** | Conecte Claude Desktop, OpenClaw, Antigravity, Cursor, Codex ou VS Code como Chief of Staff em um ou muitos repositórios — com perfis de ferramentas de privilégio mínimo e escapes de segurança restritos a humanos. | [MCP Chief of Staff](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) |
| **Imutabilidade de cartões reivindicados e segurança contra quedas** | Cartões reivindicados ativamente travam durante a execução para que humanos e agentes paralelos não atropelem trabalho em andamento, com gravações atômicas de arquivos e segurança de concorrência com trava única. | [Guia do Usuário](../../docs/USER_GUIDE.md) |
| **Painel visual e Mapa de Progresso ao vivo** | Painel local em arquivo único e zero CDN, com Mapa do Metrô interativo, Grade de Conclusão, Cronograma Gantt, quadro Kanban, Grafo de Conhecimento, Saúde das Regras e seletor de Portfólio Multi-Repositório. | [Tour pelo Painel](#tour-pelo-painel-e-vitrine-interativa-ao-vivo) |
| **Barreiras formalmente verificadas** | Regras centrais de concorrência e segurança são verificadas por máquina com TLA+, Lean 4, catracas AST rápidas e simulações de caos multiprocesso — sem dependências extras em tempo de execução. | [Verificação formal](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) |

[↑ Voltar ao topo](#índice)

---

## Metaswarms, multi-IDE e segurança multiusuário

Como o SwarmCNS vive em arquivos Git simples, você pode rodar **Antigravity, Claude Code, Codex e Grok Build (antigo Cursor)** no mesmo repositório ao mesmo tempo — em chats separados dentro de um aplicativo, em IDEs diferentes em um notebook ou entre máquinas de colegas e nós workers na nuvem.

```sh
# 1. Reserve atomicamente um número de épico ou caminho de arquivo ainda não criado
python cns/epic.py board reserve epic --agent antigravity-1 --role coordinator --note "Next telemetry epic"
python cns/epic.py board reserve path src/telemetry/ring_buffer.py --agent antigravity-1 --note "Ring buffer"

# 2. Reivindique cartões atomicamente com escopos de arquivos declarados
python cns/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_001_APP --owns-paths src/a.py --branch feat/s1-01
python cns/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP --owns-paths src/b.py --branch feat/s1-02

# 3. Coordene entre chats ou IDEs com mensagens em thread
python cns/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-01 --message "Freeze OTLP v2.1 payload?"
python cns/epic.py board post --from claude-code-1 --to @antigravity-1 --kind answer --reply-to MSG-... --message "Yes — frozen on feat/s1-02."
python cns/epic.py board read --for antigravity-1 --unread --kind answer

# 4. Sincronize presença e mensagens entre notebooks sem tocar na main
python cns/epic.py board sync

# 5. Libere de forma limpa ao concluir
python cns/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP
```

### Como a coordenação paralela permanece segura

- **Modo solo silencioso, consciência multiagente instantânea:** Execuções com um único agente ficam totalmente silenciosas; assim que duas ou mais sessões ou enxames estão ativos, o SwarmCNS expõe presença ao vivo, reservas e mensagens em thread automaticamente ([Manual de Metaswarm Local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
- **Proteção rígida de escopo de arquivos:** Agentes declaram os arquivos que possuem ao reivindicar um cartão, portanto reivindicações sobrepostas são recusadas antecipadamente antes que conflitos de merge aconteçam.
- **Disciplina de fila e cercamento de travas obsoletas:** Agentes não podem furar fila à frente de trabalho de maior prioridade ou diretivas aprovadas do proprietário, e sessões deslocadas não conseguem sobrescrever acidentalmente uma reivindicação mais nova.
- **Segurança contra Bifurcação de Conversa (`ForkedSessionError`):** O cercamento mecânico de sessão impede que chats bifurcados de IDE ou CLI colidam com o cartão ativo da conversa pai ou o liberem ([Manual de Metaswarm Local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md#conversation-forking-safety-fork--forkedsessionerror)).
- **Pausa instantânea e recuperação de quedas:** Pressione **Pausa** uma vez para interromper todos os enxames ativos entre chats e notebooks até retomar; se um notebook entrar em repouso, um agente cair no meio da tarefa ou uma sessão ficar presa em um loop de falha na retentativa de ferramentas, o SwarmCNS inspeciona 4 sinais de atividade e recupera travas paradas com segurança ([Runbook de Incidentes e Recuperação](../../docs/handbooks/INCIDENT_AND_RECOVERY_RUNBOOK.md)).
- **Direcionamento direto para enxames ao vivo e Program Orchestrator:** Roteie diretivas no meio da execução diretamente para o enxame ativo de um épico (`epic.py board post --to-epic`), acorde supervisores em novas mensagens com zero tokens de LLM (`epic.py board watch --wake-on-message`) e espelhe atualizações entre chat e o Painel via o Program Orchestrator interativo opcional ([Manual do Program Orchestrator](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md)).
- **Listas seguras de permissão de terminal e acesso do Grok Bot:** Configure predefinições testadas em batalha de Permitir/Negar terminal para Antigravity, Claude Code, Codex CLI, Cursor / Grok Build e Windsurf — ou conecte o Grok Bot em modo somente leitura ao seu quadro ao vivo do SwarmCNS — no [Guia de Permissões de Agentes](../../docs/AGENT_PERMISSIONS.md).
- **Teste em 30 segundos:** Crie um repositório descartável de teste de estresse multi-IDE em [examples/collision-lab/README.md](../../examples/collision-lab/README.md).

### Equipes multiusuário e soberania local

- **Você sempre mantém o controle da sua máquina:** Políticas locais, aprovações e limites de hardware vivem fora do Git no seu próprio disco — nenhum colega remoto ou agente par pode sobrescrever suas regras locais de segurança ([Modelo de segurança](../../SECURITY.md)).
- **Isolamento contra injeção de prompt e consentimento explícito de cartões:** Cartões e mensagens criados por pares têm truques ocultos de terminal/Unicode removidos, são claramente cercados como dados não confiáveis e exigem sua aprovação local antes da execução no modo multiusuário.
- **Limites de hardware e orçamento controlados pelo usuário:** Cada colaborador decide quanta CPU, RAM, disco, GPU ou orçamento diário de tokens/dólares deseja oferecer a um Metaswarm compartilhado — diretamente pelo Painel ou CLI ([Manual de Administração Multiusuário](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)).
- **Governança de equipe sem servidor:** Gerencie papéis, convites de uso único com validade de 10 minutos, refs Git por usuário assinadas por SSH, filas de moderação e revogação de membros sem nenhum servidor central.

### Cadeia de suprimentos Zero-Trust e sandboxing de participantes

Repositórios solo e o Líder de Equipe em seu próprio repositório operam com zero atrito adicional. Quando você entra em um Metaswarm externo ou compartilhado, o SwarmCNS protege automaticamente sua máquina hospedeira, segredos e orçamento de tokens:

```sh
# 1. Instale a CLI Global Confiável fora do repositório uma única vez a partir do swarmcns/swarmcns oficial
python3 scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# 2. Verifique qualquer repositório externo ANTES de abri-lo em uma IDE de IA ou entrar no Metaswarm dele
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# 3. Entre via convite do Líder (define limites conservadores + sandbox de contêiner) e trabalhe com segurança lá dentro
~/.cns/bin/cns team join "eos-invite://v1/..." --repo /path/to/external-repo
~/.cns/bin/cns sandbox init-devcontainer --repo /path/to/external-repo
~/.cns/bin/cns sandbox shell --repo /path/to/external-repo

# 4. Verifique o uso contínuo de 24h e os orçamentos de contribuição
~/.cns/bin/cns usage show --repo /path/to/external-repo
```

- **Nunca execute código de um repositório não confiável:** Rode `~/.cns/bin/cns` a partir da sua instalação global somente leitura para que o SwarmCNS verifique os hashes do manifesto do repositório e examine hooks Git, tarefas de IDE, DevContainers, configurações MCP e arquivos de regras em busca de armadilhas ocultas antes de você abri-lo ([Modelo de segurança](../../SECURITY.md)).
- **Sandboxing por contêiner ativado por padrão para participantes:** Tarefas de colaboradores rodam dentro de sandboxes Docker/DevContainer blindadas e com limitação de recursos (com detecção nativa para Cognition Devin, OpenHands, Cursor Cloud Agents, Codex Cloud, GitHub Codespaces e pods GPU na nuvem), a menos que um humano opte explicitamente por desativar ([Manual de Cloud Workers e Sandbox](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [Exemplos de Sandbox](../../examples/zero-trust-sandbox/README.md)).
- **Proteção integrada contra abuso (anti-freeloading) e orçamentos por cartão:** Aplique limites contínuos de 24 horas para agentes concorrentes, cartões, tokens e gasto em dólares juntamente com orçamentos por cartão para que um enxame compartilhado nunca consuma sua conta inesperadamente.

[↑ Voltar ao topo](#índice)

---

## Servidor MCP nativo, Orquestrador Mestre e pontes de alerta

O SwarmCNS fornece um **servidor Model Context Protocol (MCP) sem dependências** (`cns mcp serve`) emparelhado com um **Orquestrador Mestre de Metaswarm** opcional. Conecte qualquer assistente de desktop compatível com MCP, IDE de programação ou framework de agentes personalizado (consulte a matriz de clientes abaixo) como seu **Chief of Staff (CoS)** em um ou muitos repositórios, sem precisar de Node ou SDK de terceiros.

- **Alertas em tempo real no desktop, via webhook e no celular:** Ative **`🔔 Alerts`** no cabeçalho do Painel para notificações de área de trabalho do navegador, configure webhooks de saída assinados exclusivamente locais (`epic.py notify`) para Zapier/IFTTT/n8n/Make/Slack/Discord/PagerDuty, ou combine os relays Telegram/WhatsApp/Slack/Discord do OpenClaw com o MCP do SwarmCNS para aprovações móveis bidirecionais ([Manual de Webhooks e Pontes de Automação](../../docs/handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md) · [Manual do MCP Chief of Staff](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)).

### Clientes MCP e orquestradores compatíveis

| Categoria | Clientes e hubs compatíveis | Preset / Alvo de configuração |
| :--- | :--- | :--- |
| **Hubs Chief of Staff sempre ativos** | **OpenClaw** *(opere o SwarmCNS 24/7 via Telegram, WhatsApp, Slack, Discord ou interface web)* | `--client openclaw` → `~/.openclaw/openclaw.json` (`mcp.servers`) |
| **Assistentes executivos de desktop** | **Claude Desktop / Claude Cowork**, **Antigravity** *(chat de ops + `/schedule`)* | `--client claude` ou `--client antigravity` (`mcpServers`) |
| **IDEs e CLIs de programação agêntica** | **Claude Code**, **Cognition Devin** *(Cloud/Desktop/CLI/Outposts)*, **Gemini CLI**, **Grok Build (Cursor)**, **OpenCode**, **Cline**, **Roo Code**, **Windsurf**, **Zed**, **Goose**, **Amp**, **VS Code / GitHub Copilot**, **OpenAI Codex** | `--client claude\|devin\|gemini-cli\|codex\|cursor\|opencode\|cline\|roo\|windsurf\|zed\|goose\|amp\|vscode` (`16` presets; `servers` para VS Code; `[mcp_servers.cns]` em `~/.codex/config.toml` para Codex) |
| **Frameworks de agentes personalizados** | **LangGraph**, **CrewAI**, **PydanticAI**, **SDKs de Agentes OpenAI / Anthropic**, orquestradores internos | `--client generic` (`stdio` JSON-RPC 2.0 local padrão) |

> [!TIP]
> **Plano de Controle Chief of Staff Multi-Repositório:** Registre múltiplas entradas MCP nomeadas no mesmo cliente (por exemplo, `cns-app`, `cns-api`, `cns-research`) para que um assistente executivo possa acompanhar o status, registrar bugs e coordenar enxames em todo o seu portfólio a partir de um único chat.

### O que o seu Chief of Staff e o Orquestrador Mestre podem fazer

- **Consciência situacional instantânea:** Leia o progresso ao vivo de épicos, bloqueios, sessões ativas, status de confiança e gastos entre repositórios em uma única chamada.
- **"Transformar em cartão" a partir de qualquer chat:** Registre bugs, acompanhamentos, ideias ou novos cartões de trabalho sem tocar em YAML bruto.
- **Direcionar enxames com segurança:** Deixe diretivas na Caixa do Proprietário (Owner Inbox), envie mensagens a coordenadores ativos ou pause/retome todo o Metaswarm sem atropelar travas.
- **Orquestrador Mestre em malha externa:** Ative opcionalmente (`solo`) ou execute automaticamente (`multi_user`) para tetos hierárquicos de política, árvores recursivas de escalonamento que sempre terminam no proprietário humano, adjudicação automatizada de conflitos e auditorias de QA Skeptic ([Manual do Orquestrador Mestre do Metaswarm](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).

### Configuração de cliente em 1 comando

```sh
# JSON padrão mcpServers (Claude Desktop, Antigravity, Claude Code, Cursor, Windsurf, generic)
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

# OpenClaw (~/.openclaw/openclaw.json -> mcp.servers com transport: "stdio")
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client openclaw

# VS Code / GitHub Copilot (mcp.json do usuário -> servers com type: "stdio")
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client vscode
```

Cole o bloco gerado na configuração de cliente MCP em nível de usuário:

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

### Perfis de privilégio mínimo e limites de segurança

Cada chamada de ferramenta MCP passa por um portão de perfil verificado em Lean 4 ([Manual do MCP Chief of Staff](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)):

| Perfil | Níveis de ferramentas permitidos | Papel pretendido |
| :--- | :--- | :--- |
| **`core`** *(padrão do `cns-mcp`)* | `read` (`10`) + `inbox_write` (`2`) + `cos_write` (`6`) + `execution_claim` (`2`) | Superfície MCP compacta padrão (`20` ferramentas via `CORE_PROFILE_TOOLS`: status/ready/read/search/recall/board/validate/proof/verify/trust, `cns_intake_add`/`cns_intake_resolve`, cartão/bug/comentário/inbox/quadro/checkpoint e `cns_claim`/`cns_release`; passe `--profile cos` para `71` ou `--profile full` para `73` ferramentas) |
| **`readonly`** | `read` (`cns_overview`, `cns_ready`, `cns_card_read`, `cns_search`, `cns_recall_related`, `cns_autopilot_status`, `cns_autopilot_report`, `cns_backlog_hygiene`, `cns_bulk_preview`, `cns_housekeep_plan`, `cns_reflex_status`, `cns_models_status`, `cns_personas_catalog`, `cns_teams_list`, `cns_workflows_list`, `cns_workflow_plan`, `cns_skills_status`, `cns_skills_catalog_search`, `cns_cross_repo_status`, `cns_mandate_check_change`, `cns_board_snapshot`, `cns_verify_repo`, `cns_trust_status`, `cns_usage_show`, `cns_validate`, `cns_check_rules`, `cns_sentinel_check`, `cns_orchestrator_tick`, `cns_ops_due`, `cns_notify_status`, `cns_get_card_dirty_diff`, `cns_check_pr_proof`, `cns_list_worktrees`, `cns_worktree_status`, `cns_finops_leaderboard`) mais `8` recursos `cns://` filtrados por privacidade | Painéis de status, memória GraphRAG `O(N)` (`cns_recall_related`), higiene de backlog e pré-visualizações em lote e de auto-manutenção (`cns_backlog_hygiene`, `cns_bulk_preview`, `cns_housekeep_plan`), inspeção de personas/equipes/fluxos (`cns_personas_catalog`, `cns_teams_list`, `cns_workflows_list`, `cns_workflow_plan`), inspeção do roteador de modelos (`cns_models_status`), status entre repositórios (`cns_cross_repo_status`), checagem `L0..L4` (`cns_mandate_check_change`), status de piloto automático/reflexos/skills/catálogo, Prontidão de Prova de PR, inspeção de worktrees vinculadas, ranking FinOps, inspeção de diffs de worktrees sujas, status de webhooks e auditorias somente leitura (`35` ferramentas) |
| **`owner_readonly`** | `read` (mesmas `35` ferramentas somente leitura) mais acesso autorizado pelo proprietário a fluxos privados e `8` recursos `cns://` | Assistentes pessoais remotos via MCP HTTP em loopback endurecido (`cns mcp serve --transport http`) + Cloudflare Tunnel sem portas abertas (`35` ferramentas; zero escritas) |
| **`inbox_only`** | `inbox_write` (`cns_intake_add`, `cns_intake_resolve` restrito ao criador; zero leitura ou acesso a `cns://`) | Bridges de ingestão externa e encerramento das próprias respostas (Cloudflare Email Worker, back-office privado `support@swarmcns.ai`, bots sociais/comunidade, relays móveis, webhooks sem acesso ao repositório; `2` ferramentas) |
| **`cos`** *(preset de plugin)* | `read` + `cos_write` + `inbox_write` (`36` ferramentas de orquestração e escrita de ingestão) | Orquestração Chief of Staff — ingestão blind e encerramento, propostas de skills externas em quarentena, criação de cartões, promoção atômica, auto-manutenção `$0` opt-in (`cns_housekeep_run`), GC de worktrees, arquivo/rewind/lixeira, diretivas na caixa de entrada, mensagens no quadro, pausa/retomada, `<= 5s` kill-switch, propostas de política, resolução `DEC-*`, `wait-human`, rascunhos `$0`, Owner Email-to-CoS, sentinelas, adjudicação de conflitos e QA Skeptic (`71` ferramentas) |
| **`full`** | `read` + `cos_write` + `inbox_write` + `execution_claim` (`cns_claim`, `cns_release`) | Agentes de execução dentro de um workspace autorizado (`73` ferramentas; `ToolAnnotations` MCP `2025-06-18` com `openWorldHint` + `structuredContent`, metadados tipados `effect_class` + `outcome_state` e todos os portões de segurança, constitucionais e cota aplicados) |

- **Registrado pelo usuário e HTTP em loopback endurecido:** Sempre registre o MCP do SwarmCNS na configuração pessoal apontando para `~/.cns/bin/cns` — nunca execute automaticamente um `.mcp.json` de um repositório não confiável (`cns doctor` / `cns guard` alertam quando um `.mcp.json` irmão monta conjuntamente servidores `filesystem`/`git` com escrita na raiz junto ao `/freeze` ou personas somente leitura). Para assistentes remotos, use `cns mcp serve --transport http` (binding estrito em loopback + tokens Bearer SHA-256 `0o600` + limite de `60 req/min`).
- **Escapes constitucionais e de segurança restritos a humanos ficam proibidos:** Purgas destrutivas de lixeira, ativações de política, redirecionamentos de mandato, resoluções e rollbacks de decisões humanas, substituições de Skeptic, admissões de skills externas, envios ao vivo de e-mail/GitHub, desativação de sandbox, substituições de cota, aprovações de cartões perigosos e expulsões são omitidos de `tools/list` e negados incondicionalmente em todos os `6` perfis (consulte o [Manual do MCP Chief of Staff](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)).

[↑ Voltar ao topo](#índice)

---

## Tour pelo Painel e vitrine interativa ao vivo

*Todas as capturas de tela abaixo vêm do **Demo Project** sintético incluído (`examples/showcase-demo/` — 16 épicos, 152 cartões, 38 decisões e 353 nós no Grafo de Conhecimento em 947 arestas). Nada em `examples/` é copiado para o seu repositório.*

- **Localização em 14 idiomas e RTL completo:** Alterne o Painel entre inglês, espanhol, francês, alemão, português, japonês, chinês simplificado e tradicional, árabe (RTL), coreano, hindi, italiano, holandês e hebraico (RTL) em **Configurações (Settings)** nas compilações graváveis, somente leitura e estáticas offline — incluindo widgets públicos incorporados `<cns-progress-map>` localizados.
- **Abas destacadas em múltiplos monitores e reacoplamento:** Clique em **`↗ Pop Out`** ao lado de **Collapse All** para flutuar qualquer aba ativa (incluindo **Modules**) em sua própria janela compacta com **`↙ Dock Back`** e sincronização ao vivo entre janelas para temas, idiomas e atualizações de cartões ou do quadro.

Inicie a vitrine interativa completa localmente em um único comando (consulte **[Manual do Demo Project e Collision Lab](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)**):

```sh
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

*(Adicione `--writable` para experimentar o Plano de Controle Humano, Kanban com priorização por arrastar e soltar e ações ao vivo nos cartões.)*

### Visão geral e Mapa de Progresso ao vivo em 3 modos
![SwarmCNS Dashboard Overview — Dark Mode](../../docs/images/dashboard-overview.png)

<details>
<summary>Visualizar Visão geral em modo claro, Grade de Conclusão, Cronograma Gantt, diálogo de incorporação em 1 clique e incorporação autônoma</summary>

![SwarmCNS Dashboard Overview — Light Mode](../../docs/images/dashboard-overview-light.png)
![SwarmCNS Dashboard Progress Map — Completion Grid](../../docs/images/dashboard-progress-grid.png)
![SwarmCNS Dashboard Progress Map — Gantt Timeline](../../docs/images/dashboard-progress-gantt.png)
![SwarmCNS Dashboard 1-Click Embed Dialog](../../docs/images/dashboard-embed-dialog.png)
![SwarmCNS Standalone Embed Widget](../../docs/images/dashboard-embed-standalone.png)

</details>

### Seletor de Portfólio Multi-Repositório e menu dinâmico `Modules ▾`
<details>
<summary>Visualizar gaveta de Portfólio Multi-Repositório e menu suspenso de Módulos</summary>

![SwarmCNS Dashboard Multi-Repo Portfolio](../../docs/images/dashboard-portfolio.png)
![SwarmCNS Dashboard Modules Dropdown](../../docs/images/dashboard-modules-dropdown.png)

</details>

### Quadro Kanban e ações universais de cartão
![SwarmCNS Dashboard Kanban](../../docs/images/dashboard-kanban.png)

<details>
<summary>Visualizar gaveta universal de detalhes do cartão (Message @agent, Discuss on Board, Comments &amp; Force Release)</summary>

![SwarmCNS Dashboard Card Detail Drawer](../../docs/images/dashboard-card-actions.png)

</details>

### Leitor de Épicos e Especificações
![SwarmCNS Dashboard Epics and Specs](../../docs/images/dashboard-epics.png)

### Grafos — DAG de dependências
![SwarmCNS Dashboard Dependency Graph — Latest Epic](../../docs/images/dashboard-dag-latest.png)

![SwarmCNS Dashboard Dependency Graph — All Epics Cluster Atlas](../../docs/images/dashboard-dag.png)

### Grafos — Grafo de Conhecimento e busca universal (353 nós · 947 arestas)
![SwarmCNS Dashboard Knowledge Graph](../../docs/images/dashboard-knowledge.png)

### Auditoria e Regras — Decisões, Auditoria de Evidências e Saúde das Regras em 4 camadas
![SwarmCNS Dashboard Decisions and Audit — Dark Mode](../../docs/images/dashboard-audit.png)

<details>
<summary>Visualizar Decisões e Auditoria em modo claro</summary>

![SwarmCNS Dashboard Decisions and Audit — Light Mode](../../docs/images/dashboard-audit-light.png)

</details>

### Linha do tempo cronológica
![SwarmCNS Dashboard Chronology Timeline](../../docs/images/dashboard-chronology.png)

### Quadro e Enxames — Presença ao vivo, Sentinelas, Orquestrador Mestre e Caixa de Entrada
![SwarmCNS Dashboard Board and Swarms](../../docs/images/dashboard-board.png)

### Caixa de Entrada Humana e bandeja de leitura de mensagens
![SwarmCNS Dashboard Human Inbox Reader Tray](../../docs/images/dashboard-inbox-tray.png)

### Governança de equipe, confiança na cadeia de suprimentos e limites de hardware/orçamento
Em **Identidade e Governança de Equipe**, o Líder de Equipe pode emitir links de convite de uso único válidos por 10 minutos, aprovar participantes, gerenciar políticas de mensagens e recuperação de travamentos e inspecionar o status ao vivo de confiança na cadeia de suprimentos. Cada colaborador também pode limitar sua própria CPU, RAM, GPU e orçamentos diários/por cartão de tokens e dólares em um clique ([Manual de Administração Multiusuário](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)).

![SwarmCNS Dashboard Identity and Team Governance](../../docs/images/dashboard-governance.png)

<details>
<summary>Visualizar limites locais de capacidade do dispositivo e cotas de contribuição</summary>

![SwarmCNS Dashboard Local Device Capacity](../../docs/images/dashboard-device-capacity.png)

</details>

### Configurações, Governança de Fluxos e Roteamento Opcional de Modelos (`cns models`)
Use o modo local offline integrado de `$0` do SwarmCNS, ou configure o roteamento opcional por tarefa entre Ollama, LM Studio (com detecção de modelo em 1 clique), OpenRouter, OpenAI, Anthropic, Gemini, DeepSeek, xAI / Grok, Groq, Mistral ou um endpoint Custom OpenAI-Compatible (`12` presets) usando apenas nomes de variáveis de ambiente — nunca chaves de API brutas ([Manual de Roteamento de Modelos e Chaves de API](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md) · [Guia do Usuário](../../docs/USER_GUIDE.md)). Gerencie prefixos por fluxo (`card_id_prefix`) e Verificações de Qualidade (`skeptic_policy`) em **Configurações (Settings) → Fluxos**.

![SwarmCNS Dashboard Settings and Model Configuration](../../docs/images/dashboard-settings.png)

<details>
<summary>Visualizar menu de exportação Zero-CDN (Captura PNG, JSON, Markdown e PDF)</summary>

![SwarmCNS Dashboard Export Menu](../../docs/images/dashboard-export-menu.png)

</details>

### Paleta de comandos instantânea `⌘K` / `Ctrl+K`
![SwarmCNS Dashboard Command Palette](../../docs/images/dashboard-cmd-palette.png)

[↑ Voltar ao topo](#índice)

---

## Verificação formal e barreiras de engenharia

**As cópias `cns/` instaladas no consumidor permanecem estritamente sem dependências (apenas Python 3.10+ stdlib + `PyYAML`).** Dentro do repositório-fonte do SwarmCNS, travas críticas, protocolos de concorrência e limites de segurança são verificados mecanicamente em quatro camadas na CI ([Workflow de CI Formal](../../.github/workflows/formal.yml) · [Manual de Verificação Formal](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) · [Registro de Verificação](../../docs/VERIFICATION.md#formal-proof--benchmark-inventory)):

- **Modelos de Concorrência TLA+:** Onze modelos TLC exaustivos (`2,992,474` estados aprovados em `22/22` configurações Fixed+Buggy) comprovam travamento livre de deadlock, reivindicações atômicas de cartões, dominância causal de pausa/retomada, revogação de convites, isolamento CSRF entre repositórios, épocas de rewind em worktrees, loops de kill-switch e autocura, recuperação de travas obsoletas, bloqueio por época de política, leases CAS remotos e propriedade de supervisão Autopilot `/swarm`. Cada especificação aprovada acompanha um contraexemplo propositalmente quebrado confirmando que as invariantes capturam corridas reais de concorrência.
- **Provas de Matrizes de Decisão em Lean 4:** Tabelas vivas de segurança, governança e autorização em Python são exportadas automaticamente para **65 módulos Lean 4 com `569` teoremas públicos** (`480` `decide`, `165` privados, `734` no total, `0 sorry`, `0 axiom`, zero Mathlib) e verificadas contra deriva em cada PR.
- **Catracas Estáticas de AST e Segurança:** Verificações em stdlib em menos de um segundo impõem pureza sem dependências, isolamento de módulos, serialização segura, proteções HTTP Host/CSRF/SSRF, proteção de privacidade e vazamento de segredos, imutabilidade constitucional, fixação de cadeia de suprimentos na CI e sincronização de UI em 14 idiomas (`2,472` chaves × `14` idiomas) e modelos formales.
- **Chaos Fuzzing com Semente, Eval Gates e E2E de Corrida ao Vivo:** Fuzzers determinísticos de traços e reducers de UI, portões quantitativos de regressão de avaliação, um simulador ao vivo de colisões no SO com 6 processos (`623` operações concorrentes com zero violações), um laboratório de estresse com 12 agentes em worktrees, um Advanced Test Lab de 8 suítes por `$0` e benchmarks de escala de 20–50 agentes com `flock` POSIX + `--chaos` verificam de ponta a ponta o comportamento real em disco e navegador.

### Test Lab e Benchmarks de Escala de Enxame

Benchmarks reproduzíveis offline em [examples/advanced-test-lab/README.md](../../examples/advanced-test-lab/README.md) (telemetria completa em [docs/VERIFICATION.md](../../docs/VERIFICATION.md)):

| Benchmark | Escala e custo | Resultado-chave verificado |
| :--- | :--- | :--- |
| **Advanced Test Lab (`--bench all`)** | `8/8` suítes (`36/36` verificações), `$0.00`, `~47–51s` | Autocura Autopilot `3A`, derivação teórica, mostradores de autonomia, 6 disjuntores (`<= 5s` kill-switch), corridas multiusuário, Painéis Dialéticos Híbridos, 13 Personas, 5 Equipes e 4 Fluxos Componíveis |
| **Simulação de Escala e Caos (20 Agentes)** | `20` processos concorrentes no SO (`~17–24s`, `24–26 claim ops/s`) | `0` reivindicações duplas, `0` cartões corrompidos, `0` mensagens perdidas em `.cns-board/` |
| **Simulação de Escala e Caos (50 Agentes)** | `50` processos concorrentes no SO (`~25–34s`, `27–34 claim ops/s`) | `720` mensagens no quadro, `138` rejeições por época obsoleta/sobreposição, `0` reivindicações duplas, `0` cartões corrompidos, `0` mensagens perdidas, recuperação completa do caos (`validate --strict` PASS) |

```sh
# Reproduza o Advanced Test Lab de 8 suítes a $0 e o benchmark de escala caótica com 50 agentes
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
python3 examples/advanced-test-lab/scale_sim.py --agents 50 --chaos --json
```

<details>
<summary><b>Ver inventário detalhado de provas formais e benchmarks (Estados TLA+, 65 módulos Lean 4 e suítes de caos)</b></summary>

Todos os detalhes ficam em [docs/VERIFICATION.md](../../docs/VERIFICATION.md#formal-proof--benchmark-inventory) e no [Manual de Verificação Formal](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md).

#### Modelos de Concorrência TLA+ / TLC ([`formal/tla/`](../../formal/tla/) · [`scripts/run_tlc.py`](../../scripts/run_tlc.py))

| Modelo | Resultado verificado (`11` Modelos / `22` Configs, `2,992,474` Estados Fixed) |
| :--- | :--- |
| `CnsClaimReorder.tla` | `11,448` estados **PASS** (`NoDoubleClaim`, `NoOverlappingActivePaths`, `ClaimedCardImmutable`, `PrecedenceRespected`, `NoNestedLockDeadlock`, `ClaimEpochFencing`); `_Buggy` captura `NoNestedLockDeadlock` em `22` estados |
| `CnsControlSync.tla` | `2,922,408` estados **PASS** (`PauseBeatsConcurrentResume`, `PausedBlocksNewClaims`, `SingleWinnerReservation`, `NoCrossUserMessageTamper`); `_Buggy` captura `PauseBeatsConcurrentResume` em `1,824` estados |
| `CnsCommunityApplicationFlow.tla` | `401` estados **PASS**; `_Buggy` captura `RevokedNeverReplaysInvite` em `192` estados |
| `CnsPortfolioCsrfIsolation.tla` | `270` estados **PASS**; `_Buggy` captura `NoCrossRepoCsrfMutation` em `39` estados |
| `CnsRemoteCasLease.tla` | `4,568` estados **PASS**; `_Buggy` viola `InvSingleActiveFencedWriter` em `24` estados |
| `CnsSwarmAutopilotBridge.tla` | `136` estados **PASS**; `_Buggy` captura `InvSingleActiveOwnerPerEpic` em colisão de 1 enxame |
| `CnsWorktreeRewind.tla`, `CnsAutopilotKillSwitch.tla`, `CnsStaleLockRace.tla`, `CnsAutopilotSelfHealLoop.tla`, `CnsPolicyEpochDecisionBlock.tla` | Todas as `5` configs Fixed **PASS** com contraexemplos `_Buggy` falhando conforme esperado |

#### Matrizes de Decisão Finitas em Lean 4 ([`formal/lean/`](../../formal/lean/) · [`scripts/export_cns_tables_to_lean.py`](../../scripts/export_cns_tables_to_lean.py))

Autoexportado de tabelas Python vivas (`0` deriva) com `569` teoremas públicos (`480` `decide`, `165` privados, `734` no total, `0 sorry`, `0 axiom`, zero Mathlib):

- **Governança, Autoridade e Confiança (`13`):** `GovernanceMatrix.lean`, `ControlLattice.lean`, `ZeroTrustClaimMatrix.lean`, `McpProfileMatrix.lean` (`30` estados incl. `core` e `owner_readonly`), `McpHttpAuthGateMatrix.lean`, `McpResourcePrivacyMatrix.lean`, `CommunityMembershipMatrix.lean`, `OrchestratorAuthorityMatrix.lean`, `ControlLoopAuthorityGateMatrix.lean` (`1,600` estados), `MandateEnforcementGateMatrix.lean`, `PolicyAmendmentGateMatrix.lean`, `DecisionBlockGateMatrix.lean`, `OwnerEmailCosGateMatrix.lean`
- **Privacidade, Exportação e Barreiras (`12`):** `PublicExportFilterMatrix.lean`, `PortfolioHttpGateMatrix.lean`, `CardPrivacyGateMatrix.lean`, `VisibilityExceptionGateMatrix.lean`, `ReplayExportFilterMatrix.lean`, `RecallPrivacyBridgeMatrix.lean`, `RecallEmbeddingSsrfMatrix.lean`, `WebhookSsrfMatrix.lean`, `DestructiveGuardGateMatrix.lean`, `DirtyDiffGateMatrix.lean`, `InitSafetyGateMatrix.lean`, `LeanProofAuditMatrix.lean`
- **Ciclo de Vida de Cartões, Leases e Portões Git/CI (`18`):** `SkepticDoneGateMatrix.lean`, `ForkedSessionGateMatrix.lean`, `RetryLoopStallGateMatrix.lean`, `BacklogPromotionGateMatrix.lean`, `CrossModelAuditGateMatrix.lean`, `PrProofGateMatrix.lean`, `WorktreeReleaseGateMatrix.lean`, `RewindGateMatrix.lean`, `StaleLockRemediationGateMatrix.lean`, `ReleaseGateDriftMatrix.lean`, `CardArchiveTrashGateMatrix.lean`, `HumanWaitGateMatrix.lean`, `CrossRepoLinkGateMatrix.lean`, `KnowledgeCurationGateMatrix.lean`, `RemoteCasLeaseGateMatrix.lean`, `ForkContributorClaimGateMatrix.lean`, `PlanAndQaGateMatrix.lean`, `AutoPrGateMatrix.lean`
- **Autopilot, Reflexos, Ingestão, Roteamento, Auto-manutenção e Skills (`22`):** `AutopilotCapabilityGateMatrix.lean`, `BudgetPacingBandGateMatrix.lean`, `ReflexDispatchGateMatrix.lean`, `AutopilotDispatchGateMatrix.lean`, `SelfHealRetryGateMatrix.lean`, `AdmittedSkillPromotionGateMatrix.lean`, `SkillPolicySandboxGateMatrix.lean`, `ExternalSkillAdmissionGateMatrix.lean`, `ModelRoutingBudgetGateMatrix.lean`, `CapabilityPreflightGateMatrix.lean`, `BakeoffDispatchGateMatrix.lean`, `WakeOnTriggerGateMatrix.lean`, `InboxQuarantineGateMatrix.lean`, `EmailIntakeGateMatrix.lean`, `IntakeRoutingGateMatrix.lean` (`96` estados), `HousekeepActionGateMatrix.lean` (`576` estados), `OutboundReplyGateMatrix.lean`, `FactoryApplyPolicyMatrix.lean`, `TrackerImportGateMatrix.lean`, `TopControlGateMatrix.lean`, `FinopsAttributionGateMatrix.lean`, `OtlpReceiverGateMatrix.lean`

#### Catracas Estáticas de AST e Suítes de Caos / Estresse com Semente

- **Catracas Estáticas de AST e Higiene ([`scripts/check_cns_invariants.py`](../../scripts/check_cns_invariants.py)):** Verificações `<1s` impondo pureza stdlib+PyYAML, isolamento de módulos, allowlists `importlib`, APIs e SDKs de LLM proibidos, segurança de ordem de travas, guardas Host/CSRF/gravável em HTTP `POST`, transporte seguro contra SSRF e portões estritamente loopback para OTLP/embedding/HTTP-MCP, muros constitucionais `Layer 0.5` e `HUMAN_ONLY_ESCAPE_TOOLS`, checagens PII `PRIV-05`/`PRIV-06` e `ops`, fixação CI SHA-40, orçamentos de contexto sempre ativo, paridade de localização da UI do Painel em 14 idiomas, higiene de ativos zero-CDN/XSS e sincronização TLA+/Lean.
- **Chaos Fuzzers, Eval Gates e Simuladores:** [`tests/test_chaos_and_sim.py`](../../tests/test_chaos_and_sim.py), [`tests/test_v191_eval_regression_gate.py`](../../tests/test_v191_eval_regression_gate.py), [`tests/test_v191_hardening_chaos.py`](../../tests/test_v191_hardening_chaos.py), [`tests/test_v191_stress_sim_and_wheel_e2e.py`](../../tests/test_v191_stress_sim_and_wheel_e2e.py), [`tests/test_v120_formal_and_fuzz.py`](../../tests/test_v120_formal_and_fuzz.py), [`tests/test_v130_formal_and_chaos.py`](../../tests/test_v130_formal_and_chaos.py), [`tests/test_v140_chaos_fuzz.py`](../../tests/test_v140_chaos_fuzz.py), [`tests/test_worktree_rewind_chaos.py`](../../tests/test_worktree_rewind_chaos.py), [`tests/test_top_finops_chaos.py`](../../tests/test_top_finops_chaos.py), [`tests/test_v160_formal_and_chaos.py`](../../tests/test_v160_formal_and_chaos.py), [`tests/test_v170_formal_and_chaos.py`](../../tests/test_v170_formal_and_chaos.py), [`tests/test_v18_chaos_fuzz.py`](../../tests/test_v18_chaos_fuzz.py) e [`examples/collision-lab/metaswarm_sim.py`](../../examples/collision-lab/metaswarm_sim.py) (`623` ops concorrentes multiprocesso com `0` violações, laboratório de estresse em worktrees de 12 agentes, Sim-Lab de `12` cenários a `$0`, E2E em venv isolada de wheel para usuário novo e `--scale-bench` de 50 épicos / 1.500 cartões).

</details>

Execute a suíte de verificação localmente (consulte [docs/VERIFICATION.md](../../docs/VERIFICATION.md)):

```sh
python3 scripts/check_cns_invariants.py
python3 scripts/export_cns_tables_to_lean.py --check
python3 scripts/run_tlc.py --jar /path/to/tla2tools.jar --workers auto
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json
python3 examples/collision-lab/metaswarm_sim.py --scale-bench --json
python3 -m pytest -q tests/test_formal_tla.py tests/test_formal_lean.py tests/test_chaos_and_sim.py
```

[↑ Voltar ao topo](#índice)

---

## Instruções para agentes, regras operacionais e Chat do Painel

Instalar apenas a CLI em Python não basta — o SwarmCNS é um **contrato compartilhado entre humanos e agentes de programação**. Sem regras claras carregadas nas instruções do seu agente, os agentes recaem na memória do chat, pulam checkpoints ou colidem nas edições.

O SwarmCNS distribui quatro arquivos de instruções limpos e independentes de repositório em [`instructions/`](../../instructions/):

| Arquivo | Papel | Como usar |
| :--- | :--- | :--- |
| **[`instructions/CNS_AGENT_RULES.md`](../../instructions/CNS_AGENT_RULES.md)** | Contrato central **obrigatório** do SwarmCNS | Conecte em todo repositório SwarmCNS; define reidratação, cartões, checkpoints, travas atômicas e disciplina da Caixa do Proprietário. |
| **[`instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`](../../instructions/EPIC_DEVELOPMENT_DISCIPLINE.md)** | Guia de engenharia **opcional** | Instalado passivamente sem custo de contexto; cobre design guiado por especificações, Crucibles, verificação formal e camadas enxutas de regras. |
| **[`instructions/AGENTS.example.md`](../../instructions/AGENTS.example.md)** | Modelo inicial de regras do repositório | Mescle em seu `AGENTS.md`, `CLAUDE.md` ou `.cursor/rules/cns.mdc`. |
| **[`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md)** | Prompt de integração para repositório existente | Cole no seu agente de programação para adotar o SwarmCNS de forma limpa sem mover documentos existentes. |

### Precedência de regras e linter de conflitos (`epic.py check-rules`)

O SwarmCNS nunca sobrescreve seu `AGENTS.md`, `CLAUDE.md` ou regras pessoais de IDE existentes. Ele usa uma **Pilha de Precedência em 4 Camadas** clara (`Local Host Safety` → `SwarmCNS Mechanical Invariants` → `Shared Repo Contract` → `Personal User Rules`) e inclui um linter somente leitura para detectar regras conflitantes, arquivos sempre ativos grandes demais ou nomes de especificações duplicados antes que causem deriva ([Manual de Regras e Linter de Conflitos](../../docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md)):

```sh
# Audite as regras do repositório e a nomenclatura de épicos/specs (adicione --strict para CI, --include-global para regras pessoais de IDE)
python3 cns/epic.py check-rules
~/.cns/bin/cns check-rules --repo /path/to/repo --include-global --strict
```

### Chat do Painel e memória contínua

- **Funciona offline por `$0` direto da caixa:** O modo local responde perguntas e elabora propostas `[Approve & Apply]` diretamente a partir do estado ao vivo do SwarmCNS com zero chaves de API.
- **Traga seu próprio modelo (`cns models`):** Mantenha o modo local de `$0` ou configure perfis nomeados para Ollama, LM Studio, OpenRouter, OpenAI, Anthropic, Gemini, DeepSeek, xAI / Grok, Groq, Mistral ou Custom OpenAI-Compatible (`12` presets) em `0o600` `.cns-local/models.json` usando apenas nomes de variáveis de ambiente, com cadeias de fallback e tetos diários em USD ([Manual de Roteamento de Modelos](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md)).
- **Histórico contínuo por fases:** Conversas longas permanecem rápidas e pesquisáveis selando fases concluídas em resumos compactos locais de passagem de bastão ([Guia do Usuário](../../docs/USER_GUIDE.md)).

[↑ Voltar ao topo](#índice)

---

## Módulos opcionais componíveis e blueprints em YAML puro

O SwarmCNS funciona pronto para uso em projetos comuns de software com zero módulos opcionais ativados. Quando você precisar de fluxos especializados, encaixe qualquer um dos oito módulos opcionais sem dependências (todos **desativados por padrão** e verificados por SHA-256):

- **`autopilot`** — Habilite cadências declarativas de despacho em piloto automático e limites rígidos de orçamento de API + contadores de falha consecutivos ([Manual do Piloto Automático, Reflexos e ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)).

- **`theory`** — Acompanhe hipóteses, provas, refutações e premissas obsoletas em repositórios de pesquisa teórica ([Manual de Pesquisa e Teoria](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md)).
- **`lean`** — Coordene de 5 a 100+ agentes provando teoremas em Lean 4 com definições travadas, arquivos de prova folha disjuntos e auditoria automática de axiomas ([Manual de Enxames de Provas Lean 4](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)).
- **`experiments`** — Execute loops de otimização AutoResearch no estilo Karpathy com scripts de avaliação travados, estratégias greedy/beam e um ranking somente acréscimo ([Manual de Experimentos e AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).
- **`releases`** — Gerencie trens de lançamento, changelogs automatizados, portões de severidade e postmortems sem culpabilização ([Manual de Releases e Postmortems](../../docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md)).
- **`ops`** — Execute pipelines de CRM, prospeção com parceiros/investidores e operações de negócios não técnicas em fluxos privados ignorados pelo Git com travas rígidas contra commits de PII ([Manual de CRM e Operações de Negócios](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md)).
- **`github_bridge`** — Sincronize GitHub Issues rotuladas em cartões do SwarmCNS de forma idempotente e publique comentários de resumo de verificação em PRs respaldados por hashes SHA-256 de evidências e recibos de `epic.py verify` ([Manual de Plugins de IDE e Ponte GitHub](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)).
- **`trackers`** — Sincronize conjuntos de trabalho ativos filtrados do Jira (incluindo ADF), Linear, Trello, Notion, CRM Salesforce/HubSpot e JSON genérico em cartões enxutos, isolados e protegidos contra PII do SwarmCNS e exporte recibos compactos de verificação ([Manual de Ponte com Trackers e CRM](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md)).

O SwarmCNS também entrega um catálogo opt-in de modelos, fluxos de trabalho, equipes, personas e ferramentas de vitrine visual — acessível pela CLI e pelo menu **`+ Quick Add`** do Painel ([Manual de Modelos, Blueprints e Decks](../../docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) · [modules/README.md](../../modules/README.md)):

| Catálogo | Blocos de construção opt-in incluídos |
| :--- | :--- |
| **Modelos e Blueprints** | `28` modelos reutilizáveis de cartão, `9` modelos de mandato de governança e `19` blueprints de loop multicartão |
| **Fluxos Componíveis (`4`)** | `research-to-spec`, `full-sdlc-delivery`, `iterative-refinement-loop` e `design-to-delivery` |
| **Equipes Nomeadas (`5`) e Personas (`13`)** | `core_delivery`, `product_discovery`, `program_governance`, `research_lab` e `design_studio` combinadas com `13` personas especialistas |
| **Vitrine Visual** | Construtor opcional de **UI Highlight Deck** sem CDN (`cns showcase build`) |

```sh
# Instale ou atualize com módulos opcionais
python /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-module theory --with-module lean
python /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade --with-module experiments

# Aplique um blueprint de loop multi-cartão ou consulte relações de teoria
python cns/epic.py blueprint apply autoresearch --epic specs/EPIC_001_EXP --var metric_name=val_loss
REL="python cns/modules/theory/relations.py"
$REL relate S2-L2 derives_from S2-L1 --epic specs/EPIC_001_THY --note "uses Lemma 1"
$REL contested
```

[↑ Voltar ao topo](#índice)

---

## Folha de referência da CLI

Seus agentes de programação executam a maior parte dos comandos de ciclo de vida de cartões abaixo automaticamente assim que conectados ao `cns/CNS_AGENT_RULES.md`. Use esta referência sempre que quiser iniciar Painéis, inspecionar ou direcionar trabalho diretamente, executar verificações de saúde/segurança, gerenciar Metaswarms ou automatizar scripts.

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
# Inicialize um novo épico, recupere o histórico relacionado ou inspecione o que está pronto agora
python3 cns/epic.py init --epic specs/EPIC_001_APP --id EPIC_001_APP --title "Core App Launch"
python3 cns/epic.py recall "auth token" --limit 12
python3 cns/epic.py find --status open --epics --json
python3 cns/epic.py find "auth token" --status open --severity P0 --json
python3 cns/epic.py bug --repo /path/to/repo --title "Fix crash on reload" --severity P0 --scope "Repro steps" --json
python3 cns/epic.py ready --epic specs/EPIC_001_APP
python3 cns/epic.py brief S1-01 --epic specs/EPIC_001_APP

# Crie cartões de trabalho, bugs de primeira classe ou renumere IDs duplicados offline
python3 cns/epic.py new S1-02 --epic specs/EPIC_001_APP --title "Implement auth middleware" --depends-on S1-01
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
python3 cns/epic.py recall "auth timeout"
python3 cns/epic.py verify S1-01 --epic specs/EPIC_001_APP --holdout
```

### Modelos, Blueprints e Caixa do Proprietário

```sh
# Liste e aplique modelos integrados de cartão (crucible, formal-verify, cold-eye-align, visual-qa, ...)
python3 cns/epic.py template list
python3 cns/epic.py new S2-01 --epic specs/EPIC_001_APP --template crucible --var topic="Auth Redesign"

# Liste e aplique blueprints atômicos de loop multi-cartão (hardened-epic, product-onramp, breakthrough-discovery, dialectical-panel, ...)
python3 cns/epic.py blueprint list
python3 cns/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP --var feature="Billing API"
python3 cns/epic.py blueprint apply product-onramp --epic specs/EPIC_001_APP --var product="Billing API"
python3 cns/epic.py blueprint apply dialectical-panel --epic specs/EPIC_001_APP --var topic="Architecture Review"

# Ative opcionalmente fluxos componíveis, equipes nomeadas de agentes, painéis dialéticos com assentos humanos, loops limitados e recomendações de metodologia a $0
python3 cns/epic.py teams list
python3 cns/epic.py workflow list
python3 cns/epic.py workflow plan research-to-spec --var topic="Architecture Review"
python3 cns/epic.py panel formats --json
python3 cns/epic.py methodology list --json
python3 cns/epic.py methodology recommend "stalled after 2 rewinds" --json
python3 cns/epic.py loop evaluate S1-03 --epic specs/EPIC_001_APP --passed --reason "Rubric >= 0.85"

# Enfileire, faça triagem ou reconheça diretivas humanas e ingestão externa (_cns/OWNER_INBOX.md + Stream #1 Inbox)
python3 cns/epic.py inbox list --epic specs/EPIC_001_APP
python3 cns/epic.py inbox add --epic specs/EPIC_001_APP --author owner --message "Ship billing migration before dark mode"
python3 cns/epic.py inbox ack INBOX-001 --epic specs/EPIC_001_APP --by antigravity-1
python3 cns/epic.py intake add --source-channel email_gmail --title "Urgent billing fix" --body "..."
python3 cns/epic.py intake sync-email --dry-run --stdin
python3 cns/epic.py intake routes --json
python3 cns/epic.py intake render-worker --domain example.com
python3 cns/epic.py board watch --agent coordinator --wake-on-message --watch-inbox --inbox-poll-seconds 60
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
python3 cns/epic.py wait-card S1-01 --epic specs/EPIC_001_APP --timeout 120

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

# Inspecione travas paradas (somente leitura), visualize diffs limitados de worktrees sujas ou varra/recupere travas caídas
python3 cns/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP
python3 cns/epic.py diff S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py reclaim --sweep --epic specs/EPIC_001_APP
python3 cns/epic.py sentinel set wave-1 --status READY --ci-green
python3 cns/epic.py sentinel check wave-1
```

### Verificações de Saúde, Validação, Linter de Regras e Atualizações

```sh
# Post-Upgrade Doctor (`DOC-01`..`DOC-21`, somente leitura por padrão; opcional --fix / --fix-gitignore / --clean-junk / --fix-stale-locks / --ack), GC não destrutivo de cartões entregues e auto-manutenção opt-in
python3 cns/epic.py doctor
python3 cns/epic.py doctor --fix
python3 cns/epic.py doctor --fix-gitignore --clean-junk --fix-stale-locks
python3 cns/epic.py doctor --ack
python3 cns/epic.py gc --shipped --dry-run
python3 cns/epic.py housekeep --dry-run

# Automação do Release Playbook (quando modules/releases está instalado)
python3 cns/epic.py rel init-playbook --profile standard --json
python3 cns/epic.py rel gate-check REL-01 --epic specs/EPIC_001_REL

# Policy Studio, Constituição de IA Camada 0.5, Decisões Bloqueantes, Fábrica de Conhecimento, Wait-Human e Arquivo Reversível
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

# Validação rigorosa de épico, Portão de Prova de PR, portões opt-in de Plano/QA, recibos, atualidade de evidências, reconciliação de backlog, checagens de privacidade, higiene de dependências e linter de regras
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
python3 cns/epic.py top --portfolio
~/.cns/bin/cns usage show --repo /path/to/your-repo
~/.cns/bin/cns usage show --card S1-01 --repo /path/to/your-repo
python3 cns/epic.py usage ingest --tool all --since 48 --dry-run
python3 cns/epic.py usage otlp-listen --host 127.0.0.1 --port 4318 --json-status
python3 cns/epic.py usage leaderboard --share-card
python3 cns/epic.py bakeoff compare ../wt-a ../wt-b --card S1-01 --epic specs/EPIC_001_APP
~/.cns/bin/cns sandbox status --repo /path/to/external-repo
~/.cns/bin/cns sandbox reviewer --dry-run --repo /path/to/external-repo

# Leases Git CAS remotos opcionais (desativados por padrão; ative via leases.remote_enabled: true)
python3 cns/epic.py lease status S1-01 --epic specs/EPIC_001_APP

# Convites multiusuário, candidaturas de contribuidores e gerenciamento de membros
python3 cns/epic.py team invite --github bob --handle bob --role member
python3 cns/epic.py team applications
python3 cns/epic.py team kick bob --reason "Rotating access"
```

### Servidor MCP nativo, Orquestrador Mestre e Módulos Opcionais

```sh
# Imprima a configuração MCP de privilégio mínimo para Claude, Antigravity, Cursor, Devin, OpenCode, Cline, Roo Code, Zed, Goose, Amp, OpenClaw ou VS Code, ou sirva via stdio
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client antigravity
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client zed
~/.cns/bin/cns mcp serve --repo /path/to/your-repo --profile cos
~/.cns/bin/cns mcp serve --repo /path/to/your-repo --transport http --host 127.0.0.1 --port 8768 --profile owner_readonly

# Loop externo do Orquestrador Mestre (status, teto de política, tick watchdog, adjudicação, QA Skeptic)
python3 cns/epic.py orchestrator status
python3 cns/epic.py orchestrator policy
python3 cns/epic.py orchestrator tick --json
python3 cns/epic.py orchestrator skeptic --solo --json

# Módulos opcionais (quando ativados via --with-module), webhooks assinados, plugins de IDE e decks de destaque da UI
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

[↑ Voltar ao topo](#índice)

---

## Documentação e exemplos

- **[docs/FAQ.md](../../docs/FAQ.md)** — Perguntas Frequentes (`106` P&R) cobrindo configuração, coordenação multi-IDE, posturas de privacidade, governança do Autopilot, perfis MCP, roteamento de modelos, solução de problemas e licenciamento Fair Source.
- **[docs/handbooks/README.md](../../docs/handbooks/README.md)** — **46 Manuais Operacionais passo a passo:**

| Área | Manuais operacionais |
| :--- | :--- |
| **Coordenação, ciclo de vida, Autopilot e memória** | [Fluxos, Equipes, Personas e Painéis Dialéticos](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md) · [Portões de Qualidade, Leases Remotos e Modo Fork para Contribuidores](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md) · [Descoberta Disruptiva e Painéis Dialéticos](../../docs/handbooks/BREAKTHROUGH_DISCOVERY_HANDBOOK.md) · [Roteamento de Modelos e Chaves de API](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md) · [Serviços em Segundo Plano e Inicialização Automática (`cns service`)](../../docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md) · [Ciclo de Vida Autônomo do Projeto](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md) · [Plano de Controle de Comunidade e Suporte](../../docs/handbooks/COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md) · [Fábrica de Conhecimento Git-Native](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md) · [Metaswarm Local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [Caixa de Entrada e Ponte de E-mail](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) · [Piloto Automático, Reflexos e ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md) · [Worktrees e `cns rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md) · [Sala de Controle no Terminal e FinOps](../../docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md) · [Recall, Triggers e Bake-offs](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md) · [Fluxos Avançados (`v1.5.0`)](../../docs/handbooks/POWER_WORKFLOWS_HANDBOOK.md) · [Program Orchestrator](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md) · [Administração Multiusuário](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md) · [Orquestrador Mestre](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md) · [MCP Chief of Staff](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Cloud Workers e Sandbox](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [Portal de Enxame Comunitário](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md) |
| **Pontes do ecossistema, trackers e plugins** | [Webhooks e Pontes de Automação](../../docs/handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md) · [Plugins de IDE e Ponte GitHub](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md) · [Ponte com Trackers e CRM](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md) · [OpenResearch e Enxames Científicos](../../docs/handbooks/OPENRESEARCH_AND_SCIENTIFIC_SWARMS_HANDBOOK.md) |
| **Engenharia, design, SRE e qualidade** | [Pacotes de Prova de PR e Confiança](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md) · [Verificação Entre Modelos e Skeptic](../../docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md) · [Metodologia de Design Rigoroso (`/cns-design`)](../../docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md) · [Perfilamento de Hot Paths](../../docs/handbooks/HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md) · [Ops de SRE e Incidentes](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md) · [Boas Práticas e Crucibles](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md) · [Verificação Formal](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) · [Incidentes e Recuperação](../../docs/handbooks/INCIDENT_AND_RECOVERY_RUNBOOK.md) · [Adotando um Repo Existente](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md) · [Regras e Linter de Conflitos](../../docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md) · [Demo Project e Collision Lab](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md) |
| **Modelos, módulos e domínios** | [Modelos, Blueprints e Decks](../../docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) · [Módulos Personalizados](../../docs/handbooks/CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md) · [Releases e Postmortems](../../docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md) · [Pesquisa e Teoria](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md) · [Experimentos e AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md) · [Enxames de Provas Lean 4](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md) · [CRM e Operações de Negócios](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md) · [Base de Conhecimento e Repos Sem Código](../../docs/handbooks/KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md) · [Frota Autônoma de Bots e Operações da Empresa](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md) |

- **Documentos de referência principais:** [QUICKSTART.pt-BR.md](QUICKSTART.pt-BR.md) · [Mapa de Arquitetura da Plataforma](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [Matriz Comparativa](../../docs/COMPARISON_MATRIX.md) · [Permissões de Agentes e Grok Bot](../../docs/AGENT_PERMISSIONS.md) · [Prompt de Dry Run](../../instructions/DRY_RUN_PROMPT.md) · [Prompt de Início](../../instructions/GET_STARTED_PROMPT.md) · [Vocabulário](../../docs/VOCABULARY.md) · [Instalação](../../docs/INSTALLATION.md) · [Guia do Usuário](../../docs/USER_GUIDE.md) · [Arquitetura](../../docs/ARCHITECTURE.md) · [Modelo de Segurança](../../SECURITY.md) · [Verificação](../../docs/VERIFICATION.md) · [Guia de Estilo de Documentação](../../docs/DOCS_STYLE_GUIDE.md) · [Guia Simples de Licenciamento](../../docs/LICENSING.md) · [CLA](../../CLA.md) · [CHANGELOG.md](../../CHANGELOG.md) (`v0.1.0` → `v2.2.1`)
- **Exemplos e playgrounds:**
  - *Playgrounds, Sandboxes e CI:* [Demo Project](../../examples/showcase-demo/README.md) · [Advanced Test Lab](../../examples/advanced-test-lab/README.md) · [Collision Lab](../../examples/collision-lab/README.md) · [Zero-Trust Sandbox](../../examples/zero-trust-sandbox/README.md) · [Worktrees](../../examples/worktrees/README.md) · [Módulos](../../modules/README.md) · [Modelos de CI do GitHub Actions](../../examples/ci/README.md) · [Workflow de CI Formal](../../.github/workflows/formal.yml)
  - *Receitas de IDE, Grafo de Código e Automação:* [Formulário de Contato Cloudflare Turnstile](../../examples/integrations/cloudflare-turnstile-contact-form/README.md) · [SuperPlane × Verified by SwarmCNS](../../examples/integrations/superplane-verified-by-cns.md) · [Guia de Integração Devin](../../examples/integrations/devin-cns-integration.md) · [OpenCode](../../examples/integrations/opencode-cns-integration.md) · [OpenHands](../../examples/integrations/openhands-cns-integration.md) · [Cline & Roo Code](../../examples/integrations/cline-roo-cns-integration.md) · [Factory e Jules](../../examples/integrations/factory-and-jules.md) · [Repomix, DeepWiki e LangGraph](../../examples/integrations/code-graph-repomix-deepwiki-langgraph.md) · [Alook e Discord Factory](../../examples/integrations/alook-and-discord-factory.md) · [The Harness e ACP](../../examples/integrations/the-harness-and-acp.md) · [Ingestão de Bugs de Sentry e CI](../../examples/integrations/sentry-ci-bug-intake.md) · [Pontes de Grafo de Código](../../examples/integrations/code-graph-cns-bridges.md) · [Mais Clientes (Receitas da Onda 2)](../../examples/integrations/wave2-clients-cns-setup.md) · [Receitas de Sincronização de Trackers](../../examples/integrations/trello-linear-salesforce-sync.md) · [Receitas de Integração](../../examples/integrations/mobile-approval-relay.md)

[↑ Voltar ao topo](#índice)

---

## Limites operacionais

O SwarmCNS é uma ferramenta local nativa em Git para fluxo de trabalho, evidências e coordenação — não um SaaS multi-tenant hospedado nem um agendador de jobs distribuído. Gravações individuais de estado são atômicas contra quedas sob travas de arquivo POSIX, enquanto checkpoints multiarquivo permanecem atualizações coordenadas de escritor único. O Painel local vincula-se estritamente ao loopback (`127.0.0.1` / `localhost` / `::1`) e executa em modo somente leitura por padrão, a menos que você passe `--writable` para o Plano de Controle Humano protegido contra CSRF ([Arquitetura](../../docs/ARCHITECTURE.md) · [Modelo de segurança](../../SECURITY.md)).

[↑ Voltar ao topo](#índice)

---

## Como o SwarmCNS foi construído

O SwarmCNS não foi projetado em um quadro branco — ele surgiu de cerca de um ano de programação agêntica intensiva e prática, escrevendo aproximadamente **15 milhões de linhas de código** entre **Cursor, Claude Code, Codex** e **Antigravity** em aplicações corporativas, aplicativos de consumo e projetos pessoais de pesquisa. Ao longo do caminho, bati de frente contra todos os muros que as equipes enfrentam com agentes de programação de IA: degradação de contexto, decisões esquecidas, alegações obsoletas de "concluído", fios de conversa perdidos entre sessões e agentes paralelos pisando no trabalho uns dos outros.

Primeiro construí o sistema de cartões do SwarmCNS para manter a disciplina do desenvolvimento guiado por especificações ao longo de sessões longas com agentes e, depois, formalizei esses padrões neste repositório independente do SwarmCNS. Assim que o repositório principal passou a existir, comecei a **usar o SwarmCNS para construir e melhorar o próprio SwarmCNS**. Esse ciclo de uso próprio (*dogfooding*) foi onde nasceram as capacidades de Metaswarm baseadas em Git do SwarmCNS — transformando enxames separados executando em chats distintos dentro do Antigravity (ao lado de sessões entre IDEs no Claude Code, Codex e Cursor) em equipes coordenadas que compartilham travas ao vivo, decisões somente acréscimo, evidências vinculadas por hash e portões automatizados de revisão na mesma base de código.

[↑ Voltar ao topo](#índice)

---

## Contribuições, segurança e créditos multiagente

Tem uma ideia, solicitação de recurso ou relato de bug? Participe do [GitHub Discussions](https://github.com/swarmcns/swarmcns/discussions), abra um relato no [GitHub Issues](https://github.com/swarmcns/swarmcns/issues) ou envie consultas privadas de suporte/segurança para **[support@swarmcns.ai](mailto:support@swarmcns.ai)** (encaminhado para o back-office privado `support_public_quarantined` do SwarmCNS). PRs da comunidade são muito bem-vindos — consulte **[CONTRIBUTING.md](../../CONTRIBUTING.md)** e **[SECURITY.md](../../SECURITY.md)**.

### Proveniência multiagente

O SwarmCNS é criado e mantido por **Nova Spivack**, e passa por **dogfooding** ativo usando o próprio SwarmCNS em fluxos multiagente e entre IDEs. Junto à arquitetura, design e revisão humana de Nova Spivack, o SwarmCNS foi construído de forma colaborativa por meio de múltiplos agentes e IDEs de programação com IA:

1. **Antigravity** — Construtor principal e orquestrador de Metaswarms multiagente desde o SwarmCNS `v0.1` até `v2.2.1`, impulsionando a CLI central nativa em Git, o servidor MCP, o Painel local, os módulos opcionales e a suíte de verificação formal.
2. **Claude Code** — Codesenvolvimento entre IDEs, contribuições ao módulo opcional Theory & Reasoning e testes multissessão.
3. **Codex** — Testes de coordenação entre IDEs, refinamento da CLI e revisões de código.
4. **Grok Build (antigo Cursor)** — Testes de coordenação entre IDEs, integração de workspace e iteração de interface.

[↑ Voltar ao topo](#índice)

---

## Licença

O núcleo do SwarmCNS é **Fair Source (`FSL-1.1-Apache-2.0`)** (`Copyright (c) 2026 Nova Spivack`) — gratuito para uso interno comercial e pessoal ilimitado, convertendo-se automaticamente para **`Apache-2.0`** após 2 anos (veja [fsl.software](https://fsl.software), [fair.io](https://fair.io) e o **[Guia Simples de Licenciamento (`docs/LICENSING.md`)](../../docs/LICENSING.md)**).

Planejamos construir produtos comerciais e premium opcionais sobre o núcleo Fair Source no futuro, mantendo o núcleo gratuito para uso pessoal, acadêmico/de pesquisa e empresarial interno.

- **Uso interno comercial e pessoal gratuito e ilimitado:** Indivíduos, pesquisadores, startups e empresas podem instalar e usar livremente o SwarmCNS como ferramenta de desenvolvimento e fluxo de trabalho em repositórios pessoais ou comerciais.
- **Componentes Edge sob `Apache-2.0`:** Actions de CI que interagem com o repositório (`actions/cns-proof-check/`), plugins de IDE (`plugins/`), skills e templates de CI (`examples/ci/`) são licenciados sob **`Apache-2.0`**.
- **Versões históricas (`<= v1.10.x`):** As versões `<= v1.10.x` publicadas sob o nome anterior (`novaspivack/eos`) permanecem irrevogavelmente sob **`AGPL-3.0-only`**.
- **Licenças Comerciais:** Licenças comerciais separadas (para incorporação OEM, derivados proprietários, ofertas comerciais/premium concorrentes ou serviços comerciais hospedados durante a janela FSL de 2 anos) estão disponíveis junto a Nova Spivack — escreva para **[support@swarmcns.ai](mailto:support@swarmcns.ai)**.
- **Contribuições externas (`CLA.md`):** Pull requests externos exigem concordar com o **[Acordo de Licença de Colaborador (`CLA.md`)](../../CLA.md)** em linguagem clara. Consulte **[CONTRIBUTING.md](../../CONTRIBUTING.md)** para detalhes.

[↑ Voltar ao topo](#índice)
