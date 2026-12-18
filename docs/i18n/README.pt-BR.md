<!-- cns-i18n-source: README.md -->
<!-- cns-i18n-source-sha256: 9263d140bda8c86e5fa53ba9f3bfefc81afca5f96827f28c917c99cd81f8e17d -->
<!-- mcp-name: ai.swarmcns/swarmcns -->
![SwarmCNS (CNS) — O Sistema Nervoso Central para Agentes de Código IA](../../docs/images/swarmcns-cover.png)

# SwarmCNS™ (CNS): Sistema Nervoso Central Fair Source e nativo em Git para agentes IA

[![CI](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml/badge.svg)](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/swarmcns/swarmcns)](https://github.com/swarmcns/swarmcns/releases/latest)
[![PyPI](https://img.shields.io/pypi/v/swarmcns)](https://pypi.org/project/swarmcns/)
[![License: Fair Source (FSL-1.1-Apache-2.0)](https://img.shields.io/badge/License-FSL--1.1--Apache--2.0-blue.svg)](../../LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](../../requirements.txt)
[![GitHub stars](https://img.shields.io/github/stars/swarmcns/swarmcns?style=flat)](https://github.com/swarmcns/swarmcns/stargazers)
[![Verified by SwarmCNS](https://github.com/swarmcns/swarmcns/actions/workflows/cns-pr-proof.yml/badge.svg)](https://github.com/swarmcns/swarmcns)
[![Follow @swarmcns on X](https://img.shields.io/badge/X-@swarmcns-000000?logo=x&logoColor=white)](https://x.com/swarmcns)
[![Follow @novaspivack on X](https://img.shields.io/badge/X-@novaspivack-000000?logo=x&logoColor=white)](https://x.com/novaspivack)

Diga *"card this in your CNS"* em qualquer agente de programação — **SwarmCNS™ (`CNS`)** (`pip install swarmcns`, CLI: `cns` / `swarmcns`) conecta os agentes de IA pelos quais você já paga entre chats, IDEs e máquinas usando arquivos Git simples. Seus modelos e IDEs são os **cérebros**; o SwarmCNS é o **Sistema Nervoso Central** que os conecta com **Memória** persistente, **Nervos e Sentidos** em tempo real, **Reflexos de Segurança** de `$0` e **Orquestração Avançada** opcional — sem servidor na nuvem, sem banco de dados e sem chaves de API obrigatórias.

[Início Rápido](QUICKSTART.pt-BR.md) · [Instalação e Plugins](../../docs/INSTALLATION.md) · [Referência CLI](../../docs/CLI_REFERENCE.md) · [Tour do Dashboard](../../docs/DASHBOARD_TOUR.md) · [Mapa da Plataforma](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [Matriz Comparativa](../../docs/COMPARISON_MATRIX.md) · [Manuais (47 Guias)](../../docs/handbooks/README.md) · [FAQ (112 P&R)](../../docs/FAQ.md) · [Segurança](../../SECURITY.md) · [Verificação](../../docs/VERIFICATION.md)

**Siga no X:** **[@swarmcns](https://x.com/swarmcns)** · **[@novaspivack](https://x.com/novaspivack)** | **Star, cadastro e avisos:** **[Star no GitHub](https://github.com/swarmcns/swarmcns)** · **[updates.swarmcns.ai](https://updates.swarmcns.ai)** ([Atom Anúncios](https://updates.swarmcns.ai/feed.atom) · [Atom Releases](https://github.com/swarmcns/swarmcns/releases.atom) · [Discussions](https://github.com/swarmcns/swarmcns/discussions))

*Idiomas: 🇺🇸 [English](../../README.md) · 🇨🇳 [简体中文](README.zh-CN.md) · 🇯🇵 [日本語](README.ja.md) · 🇰🇷 [한국어](README.ko.md) · 🇪🇸 [Español](README.es.md) · 🇧🇷 **Português** · 🇩🇪 [Deutsch](README.de.md) · 🇫🇷 [Français](README.fr.md)* *(O Dashboard suporta **14 idiomas**, incl. árabe e hebraico RTL)*

*Agentes de IA: leiam [`llms.txt`](../../llms.txt) para um mapa completo em uma única leitura.*

---

## Dashboard ao Vivo e Tour Visual

Inicie o Dashboard local sem CDN (`cns ui` ou `python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766` para o **Demo Project** com 16 épicos):

![Visão Geral do Dashboard SwarmCNS](../../docs/images/dashboard-overview.png)

<table>
  <tr>
    <td width="50%">
      <img src="../../docs/images/dashboard-kanban.png" alt="Kanban e Ações de Card">
      <br><b>Kanban e Ações de Card</b> — Filas arrastáveis, bloqueios por arquivo e ações ao vivo.
    </td>
    <td width="50%">
      <img src="../../docs/images/dashboard-board.png" alt="Quadro Metaswarm Multi-IDE e Presença">
      <br><b>Quadro Metaswarm Multi-IDE e Presença</b> — Sessões multi-IDE, reservas e repasses em thread.
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="../../docs/images/dashboard-autopilot.png" alt="Autopilot v2 Opcional e Kill Switch">
      <br><b>Autopilot v2 Opcional e Kill Switch</b> — Ondas autônomas limitadas, faixas de orçamento e parada em <code>&lt;= 5s</code>.
    </td>
    <td width="50%">
      <img src="../../docs/images/dashboard-knowledge.png" alt="Grafo de Conhecimento e GraphRAG">
      <br><b>Grafo de Conhecimento e GraphRAG</b> — Grafo interativo de 353 nós ligando decisões, specs e código.
    </td>
  </tr>
</table>

Veja todas as 20+ capturas de tela no **[Tour do Dashboard (`docs/DASHBOARD_TOUR.md`)](../../docs/DASHBOARD_TOUR.md)**.

---

## Por Que o SwarmCNS Existe

Os swarms nativos de IDEs como Antigravity, Claude Code, Codex e Cursor são efêmeros e presos a um único chat. Como um **Sistema Nervoso Central** biológico, o SwarmCNS conecta cada agente em quatro camadas: **Memória** (épicos, cards, decisões e GraphRAG local em Git que sobrevivem a resets), **Nervos e Sentidos** (quadro Metaswarm multi-IDE, travas atômicas e bots externos vigiando X, e-mail, CRM e suporte), **Reflexos de Segurança de `$0`** (reflexos determinísticos, Constituição IA `Layer 0.5`, disjuntores de loop/travamento, quarentena de cards tóxicos, kill switch `<= 5s` e autolimpeza `$0`), e **Orquestração Avançada Opcional** (Autopilot v2, Times e Personas Especialistas, Workflows Combináveis, Painéis Dialéticos / Crucibles, Blueprints YAML e FinOps — núcleo leve sem burocracia até você optar por ativar).

Juntas, essas camadas resolvem os sete problemas reais da engenharia multiagente:

- **Degradação de contexto e amnésia de sessão:** Resets e compactações apagam decisões — o SwarmCNS persiste `DECISIONS.md`, GraphRAG `cns recall` e Memória Negativa `cns rewind` em Git.
- **Colisão entre agentes e deriva de branches:** Sessões paralelas sobrescrevem arquivos — claims atômicos, recusa rígida de `owns_paths` na mesma árvore (além de `strict_path_locks: true` / `--strict-paths` para recusar sobreposições também entre worktrees separadas), worktrees linkadas e `ForkedSessionError` bloqueiam colisões antes do merge.
- **Falsos "concluído" sem verificação:** Agentes declaram vitória sem reexecutar testes — o SwarmCNS exige recibos `Owned Files SHA-256`, Holdouts cegos e revisão `Writer != Auditor`.
- **Custos descontrolados e loops silenciosos:** Agentes em loop queimam tokens — disjuntores de tentativas, tetos de gasto, quarentena e watchdogs cortam o desperdício.
- **Aprisionamento em nuvem e IDE único:** Em vez de SaaS ou harness único, 100% do estado fica em arquivos Git simples sem servidor, banco ou chaves de API.
- **Bots externos isolados sem memória compartilhada:** Bots de X, e-mail, CRM e suporte trabalham desconectados — o SwarmCNS os unifica em streams de entrada em quarentena.
- **Falta de guardrails controlados por humanos:** Impõe a Constituição `Layer 0.5` imutável para agentes, kill switch `<= 5s` e privacidade local `PRIV-06`.

Compare lado a lado na **[Matriz Comparativa (`docs/COMPARISON_MATRIX.md`)](../../docs/COMPARISON_MATRIX.md)**.

---

## Capacidades Inovadoras

- **Metaswarms Multi-IDE e Descoberta Ambiental em Git Puro:** Coordene Claude Code, Codex, Antigravity, Cursor (Grok Build), Gemini CLI e OpenClaw no mesmo repositório simultaneamente com **Descoberta Ambiental entre Chats**, negociação pré-edição e arbitragem de porta-voz único (`cns ambient`) — sem nuvem, sem DB, sem chaves de API ([Manual Metaswarm Local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
- **Verificação Formal e Test Labs de Escala Real:** Jogamos 20 a 50 agentes simultâneos — injetando travamentos, contenção de locks, cards tóxicos e kill switches no meio da onda — e o sistema manteve **zero claims perdidos, zero corrupção de estado, parada em `<= 5s` e latência p95 `<40ms`** (`8/8` suítes do Autopilot Test Lab, `cns sim-lab`). Por baixo há matemática real: **`78` módulos Lean 4 sem `sorry` (`863` teoremas)**, **`13` modelos TLA+ (`26` configs, `2.99M+` estados)** e catracas AST `<1s` ([docs/VERIFICATION.md](../../docs/VERIFICATION.md)).
- **Cadeias de Orquestrador Único, Follow-Ons Duráveis e Orquestração Opt-In:** Comece com zero cerimônia no modo solo ou rode **Cadeias de Swarm em Segundo Plano** multi-stream (`cns chain`) e um **Registro de Follow-Ons** sem perdas (`cns followon`) no Chat, Dashboard e **Autopilot v2** — além de **`13` Personas Especialistas**, **`5` Times**, **Workflows Combináveis** (`/cns-flow`), **Painéis Dialéticos** (`/cns-panel`), **Blueprints YAML** (`24` loops: `19` de engenharia + `5` verticais / `28` templates), **Constituição Layer 0.5**, leases CAS remotos e **Autolimpeza `$0`** (`cns housekeep`) ([Manual do Ciclo Autônomo](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)).
- **GraphRAG Local, Busca `<100ms` e Resumo Estratégico Local:** Encontre correções, decisões e contradições instantaneamente via SQLite FTS5 + Personalized PageRank (`cns recall`), `cns find` e **Digests Estratégicos** locais sob demanda (`cns digest --strategy`) ([Manual Knowledge Factory](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md)).
- **Hub de Bots Externos, Multi-Streams e OpenAPI 3.x Além de Código:** Roteie feeds do X, e-mail, CRM, suporte e specs **OpenAPI 3.x governadas** com dry-run por padrão (`cns openapi`) via `cns_routing.yaml`, `cns_intake_add` / `cns_intake_resolve` e webhooks assinados ([Manual de Bots Externos](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md)).
- **Dashboard Offline em 14 Idiomas, FinOps e Servidor MCP/ACP:** UI sem CDN (`2,731` chaves de UI × `14` idiomas incl. RTL árabe/hebraico, Mapa de Metrô, cockpit de Cadeias e Follow-Ons, Grafo de Conhecimento, resolução de Conflitos Ambientais, Radar de Deriva Upstream), FinOps empírico por card, SPI `cns_extensions`, `cns acp serve` e **`86` ferramentas MCP** (padrão compacto `core` de `20`) ([Manual MCP Chief of Staff](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)).
- **Privacidade Zero-Trust (`PRIV-06`) e Liberdade Fair Source:** Quatro posturas de privacidade, sandbox OCI e `FSL-1.1-Apache-2.0` Core + `Apache-2.0` Edge — **100% gratuito internamente** para uso pessoal, acadêmico e empresarial ([SECURITY.md](../../SECURITY.md) · [docs/LICENSING.md](../../docs/LICENSING.md)).

---

## Início Rápido (60 Segundos)

Requer **Git** e **Python 3.10+** (`PyYAML`) no macOS ou Linux.

```sh
# 1. Instale o CLI do SwarmCNS e o servidor MCP pelo PyPI
pip install swarmcns

# 2. Inicialize seu repositório Git (configuração segura e reversível; padrão --profile light, ou passe --profile full)
cns init --repo .

# 3. Crie, reivindique, verifique com testes reais e finalize um card
cns new S1-01 --epic specs/EPIC_001_APP --title "Implement auth"
cns claim S1-01 --agent agent-1 --epic specs/EPIC_001_APP --owns-paths src/auth.py
cns verify S1-01 --epic specs/EPIC_001_APP -- pytest -q
cns release S1-01 --agent agent-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP

# 4. Abra o Dashboard local ao vivo (apenas loopback 127.0.0.1)
cns ui
```

Ou cole o **[Prompt Inicial](../../instructions/GET_STARTED_PROMPT.md)** em qualquer agente (ou teste antes em uma cópia isolada com o **[Prompt Dry Run](../../instructions/DRY_RUN_PROMPT.md)**). Veja **[QUICKSTART](QUICKSTART.pt-BR.md)** e **[docs/INSTALLATION.md](../../docs/INSTALLATION.md)** para plugins e upgrades seguros.

**Compatível com:** Claude Code · OpenAI Codex · Google Antigravity · Gemini CLI · Grok Build (Cursor) · OpenClaw · Cognition Devin · OpenCode · Cline · Roo Code · Windsurf · Zed · Block Goose · Sourcegraph Amp · VS Code / GitHub Copilot · Claude Desktop · Nous Research Hermes · LangGraph · CrewAI · Google ADK · OpenAI Agents SDK · PydanticAI · e qualquer cliente MCP ou ACP.

---

## Formas de Usar o SwarmCNS

**Núcleo leve por padrão** — comece no Nível 0 com cards Git simples (`new` → `claim` → `verify` → `release`); times, workflows, painéis, Autopilot e autolimpeza são 100% opcionais:

- **Solo Builder:** Cards sem burocracia, `DECISIONS.md` persistente, worktrees e Memória Negativa `cns rewind` para nunca perder contexto ([Guia do Usuário](../../docs/USER_GUIDE.md) · [Manual Worktree & `cns rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md)).
- **Metaswarm Multi-IDE:** Rode Antigravity `/swarm`, Claude Code, Codex, Cursor, Gemini CLI e OpenClaw no mesmo repositório sem colisões ([Manual Metaswarm Local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [Segurança](../../SECURITY.md)).
- **Times, Workflows, Painéis Dialéticos e Blueprints (Opcional):** Ative `5` times (`core_delivery`, `research_lab`, `product_discovery`, `program_governance`, `design_studio`), `13` personas, workflows recursivos (`/cns-flow`), Painéis Dialéticos (`/cns-panel`) e `24` blueprints YAML (`19` de engenharia + `5` loops iniciais verticais) ([Manual de Workflows, Times e Painéis](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)).
- **Hub de Bots Externos (Além de Código):** Conecte bots do X, e-mail, CRM e suporte via `inbox_only` MCP (`cns_intake_add` / `cns_intake_resolve`) ([Manual de Bots Externos](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md) · [Inbox e Email Bridge](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md)).
- **Autopilot v2 Opcional e Autolimpeza `$0`:** Habilite `cns dispatch` (`/cns-autopilot`, `cns autopilot report`, `cns_autopilot_report`) nos Níveis 0–5 sob a Constituição **Layer 0.5**, kill switch `<= 5s` e `$0` `cns housekeep`. Teste a custo `$0` no **[Advanced Test Lab](../../examples/advanced-test-lab/README.md)** (`python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json`) ([Manual do Ciclo Autônomo](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)).

### Escolha Seu Nível de Autonomia (Levels 0–5)

| Nível | Modo | Entrada Principal | Guardrails Principais |
| :--- | :--- | :--- | :--- |
| **0–1** | **Memória Git Solo e Fila Guiada** | `cns new` → `claim` → `verify` → `release`, `/cns-next` | Zero cerimônia, POSIX `flock`, recibos SHA-256 |
| **2** | **Swarms, Times e Painéis Coordenados** | `/swarm`, `/cns-flow`, `/cns-panel`, `cns teams` | Travas `owns_paths`, `13` personas (`can_edit_code: false`), `awaiting: human` |
| **3–4** | **Autopilot Canário e Multi-Onda Limitada** | `/cns-autopilot dry-run` → `start --once` / `--profile engineer` | Worktrees isoladas, tetos de gasto, `Writer != Auditor`, kill switch `<= 5s` |
| **5** | **Autopilot Contínuo por Reflexos** | `cns reflex eval` + `cns service install` + `/cns-govern` | Constituição Layer `0.5`, bloqueio `DEC-*`, Causal Rollback, barreira humana `L4` |

---

## Capacidades da Plataforma em Resumo

| Capacidade | O Que o SwarmCNS Oferece | Saiba Mais |
| :--- | :--- | :--- |
| **Verificação Formal e Test Labs** | **78 módulos Lean 4** (`683` teoremas públicos / `863` totais, `0 sorry`), **13 modelos TLA+** (`26` configs, `2.99M+` estados), catracas AST `<1s`, **Autopilot Test Lab** `$0` (`8/8` suítes, `36/36` checks, `cns sim-lab`) e **Simulação 20–50 Agentes** (`0` claims duplos, `0` corrupção, `0` perdas, `p95 <= 36ms`). | [docs/VERIFICATION.md](../../docs/VERIFICATION.md) · [Manual de Verificação Formal](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) |
| **Servidor MCP e ACP Nativo** | MCP `stdio` e HTTP loopback sem dependências (**`86` ferramentas em `6` perfis**: padrão `core` `20`, `readonly` `43`, `owner_readonly` `43`, `inbox_only` `2`, `cos` `84`, `full` `86`), `16` presets de cliente, receitas de frameworks (`LangGraph`, `CrewAI`, `Google ADK`, `OpenAI Agents SDK`) e `cns acp serve`. | [Manual MCP Chief of Staff](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Perfis MCP](../../docs/CLI_REFERENCE.md#least-privilege-mcp-profiles--tool-tiers) |
| **Plugins IDE Oficiais e Upgrades** | Instalação em **3 camadas sem conflito** para **10 ecossistemas IDE** + **6 marketplaces** (`17` comandos `/cns*`, `18` skills, `0` custo fixo de contexto) e `--upgrade` em `<5s`. | [docs/INSTALLATION.md](../../docs/INSTALLATION.md) · [Manual Plugins IDE](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md) |
| **GraphRAG Local e Busca Rápida** | SQLite FTS5 `0o600` + grafo 2-hop (`cns recall`) e `cns find` com atualização incremental `<100ms` e particionamento estrito `PRIV-06`. | [Knowledge Factory](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md) · [Manual de Recall](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md) |
| **Módulos, Blueprints e `cns_extensions` SPI** | Núcleo leve (`PyYAML` + stdlib), `8` módulos opcionais, `28` templates, `24` blueprints (`19` de engenharia + `5` verticais), `13` personas, `5` times, `4` workflows e `47` Manuais Operacionais. | [Mapa da Plataforma](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [47 Manuais](../../docs/handbooks/README.md) |

---

## Novidades na `v2.5.2`

- **Verificação mais forte de referências privadas e portões de privacidade e auditoria mais seguros (`v2.5.2`):** Todo campo de relacionamento de um cartão agora é verificado quanto a links para cartões e épicos privados, IDs privados exatos são detectados e os logs de CI mostram um código curto `private-ref:` em vez do ID privado. Arquivos de configuração ilegíveis e histórico Git truncado ou raso agora bloqueiam em vez de passar em silêncio, os hooks do Git verificam exatamente o que você faz commit e push, o mascaramento de chaves `age` ficou mais seguro, valores de visibilidade desconhecidos são tratados de forma estrita e o `ssh-keygen` só é procurado em caminhos de sistema confiáveis, incluindo NixOS e Linuxbrew ([`CHANGELOG.md#252--2026-12-18`](../../CHANGELOG.md#252--2026-12-18)).

### Lançamentos Recentes

- **Hooks Nativos OpenCode, Taxa de Acerto de Cache FinOps e Auto-Atribuição, Auto-Importação Opt-In e Serviço Permanente do Dashboard (`v2.5.1`):** Lança o plugin TypeScript zero-dependência para OpenCode (`plugins/opencode-swarmcns/cns.ts` instalado via `scripts/install_plugin.py --target opencode` com guarda `tool.execute.before`, injeção ao vivo de diretivas `.cns-board/` e follow-ons, `cns doctor` `DOC-10` e auditoria `cns verify-repo`); adiciona taxas exatas de cache de prompts para Antigravity, Claude Code e Codex (`cns usage leaderboard --json` + KPI e coluna nos 14 idiomas do Dashboard, `2,731` chaves), auto-atribuição de sessão IDE e janela única de reivindicação, além de preços `gemini-4-hydrogen-tiered-high` (+ variantes Gemini 4); inclui toggle opt-in (OFF por padrão) **Auto-Import IDE Costs** nas Configurações e serviço loopback `cns site service install|uninstall|status|restart` (`launchd`/`systemd --user`) com reinício automático ao atualizar `~/.cns`, além de fixação de IP no transporte remoto e polimento do cabeçalho mobile ([`CHANGELOG.md#251--2026-12-17`](../../CHANGELOG.md#251--2026-12-17)).

- **Radar de Deriva Upstream Opt-In Sem Ruído e Automanutenção Graduada (`v2.5.0`):** Monitora de forma opt-in (desativado por padrão) CLIs externos sem dependências, especificações MCP, integrações de IDE e adaptadores de SDK, filtra o ruído de releases rotineiros para que apenas derivações incompatíveis, de protocolo ou segurança abram alertas deduplicados na caixa de entrada, protege repositórios consumidores por trás de limites rígidos de núcleo e portões Lean 4 (`78` módulos / `683` públicos / `863` teoremas totais) nos modos `report_only`, `approve_pr` e `autopilot_patch` opt-in, adiciona CI semanal isolada Live-SDK Canary (`LangGraph`, `CrewAI`, `Google ADK`, `OpenAI Agents SDK`), adiciona a ferramenta MCP somente leitura `cns_upstream_status` (`86` ferramentas no total mantendo `core=20`), adiciona controles do Radar nos 14 idiomas do Dashboard e melhora a confiabilidade da CI no Ubuntu ([`CHANGELOG.md#250--2026-12-16`](../../CHANGELOG.md#250--2026-12-16) · [Manual do Radar de Deriva Upstream](../../docs/handbooks/UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md)).

- **Melhorias da Comunidade — Avisos de Sobreposição no MCP `cns_claim`, `strict_path_locks` e Carimbos `source_id` (`v2.4.1`):** Retorna avisos de sobreposição entre worktrees e caminhos aditivos compartilhados diretamente nas respostas de MCP `cns_claim` e CLI `cns claim --json`, destaca `strict_path_locks: true`, adiciona carimbos `source_id` seguros para `PRIV-06` em artefatos exportados e acelera a CI no macOS ([`CHANGELOG.md#241--2026-12-16`](../../CHANGELOG.md#241--2026-12-16)).

- **Portão de Coerência Preflight em Dois Níveis, Adoção Leve, Ergonomia de Enxame, Interoperabilidade de Frameworks e QA Local em Devcontainer (`v2.4.0`):** Adiciona verificações de coerência entre épicos em `<200ms` (`cns preflight` / MCP `cns_preflight_check`, `85` ferramentas MCP mantendo `core=20`), perfis `cns init --profile light|full` + `cns upgrade-profile` e dicas discretas `cns hints`, ferramentas diárias e de proveniência (`cns today`, `cns find --since`, `cns knowledge coverage`, ponderação de proveniência no recall, triagem de patches recuperados, `reads_paths` + `cns stale --rerun` opcional, semeadura CoW de worktrees, `shared_additive_paths` + hooks de merge-driver, guarda de rebase no despertar), receitas sem dependências core para **LangGraph, CrewAI, Google ADK e OpenAI Agents SDK** ([examples/integrations/agent-frameworks/](../../examples/integrations/agent-frameworks/README.md)), QA efêmero local em Docker/Colima Devcontainer (`cns qa-gate devcontainer`) e `4` novas matrizes Lean 4 (`77` módulos / `674` públicos / `854` totais, `0 sorry`) ([`CHANGELOG.md#240--2026-12-16`](../../CHANGELOG.md#240--2026-12-16)).
- **Endurecimento de Travessia Hebbiana em GraphRAG Confirmada por Uso (`v2.3.3`):** Substitui o autorreforço em consultas sem uso por coativação real e confirmação de utilidade — reforços em tempo de consulta aplicam-se apenas a pontes âncora-a-âncora diretamente correspondidas, vizinhos não visitados aguardam em uma janela de 15 minutos particionada por `PRIV-06` e só são confirmados ao serem abertos (`cns brief`, MCP `cns_card_read`, Dashboard `/api/doc`) ou citados na entrega (`cns release --status done`), helpers internos passam `reinforce=False` e o portão de sinal de 64 estados é provado formalmente em Lean 4 ([`CHANGELOG.md#233--2026-12-16`](../../CHANGELOG.md#233--2026-12-16)).
- **Auditoria Unificada Next-Batch, Notas de Trabalho Rascunho vs. Revisadas e Banner de Atualização (`v2.3.2`):** Execute `cns next` (ou `cns_next_batch` MCP) para um lote de triagem `$0` em todo o repositório cobrindo entrada em quarentena, cards rápidos, follow-ons abertos, encerramentos, rascunhos e trabalho pronto (níveis de política Autopilot `tier1`/`tier2`/`tier3`), diferencie notas de trabalho de agentes não revisadas com `cns new --draft`, `cns review` e `cns recall --reviewed-only`, e exiba um banner offline dispensável **What's New** e filtro de plataforma de hardware em **Experiments** em todos os 14 idiomas do Dashboard (`2,634` chaves) ([`CHANGELOG.md#232--2026-12-15`](../../CHANGELOG.md#232--2026-12-15)).

- **Clareza Ocioso/Planejado vs. Em Execução, Coletor Mecânico de Follow-Ons e Polimento Mobile (`v2.3.1`):** Classifica pares ambientais como `[running:<card>]`, `[editing:<paths>]` ou `[idle]` com contagens `(R running, E editing)`, exibe o `execution_state` derivado de cada épico (`planned | idle | running | blocked | complete`) no CLI, `cns top` e Dashboard em 14 idiomas, coleta mecanicamente `## Follow-on tasks` via hook `Stop` `$0` + varredura `PreInvocation` `<50ms` + `cns release --followon` e adiciona espaço inferior mobile para o FAB de chat em `#boardChainsFollowonsPanel` ([`CHANGELOG.md#231--2026-12-15`](../../CHANGELOG.md#231--2026-12-15)).
- **Cadeias em Segundo Plano de Orquestrador Único, Registro de Follow-Ons e GraphRAG Hebbiano (`v2.3.0`):** Execute cadeias declarativas multi-stream a partir de um único chat de Orquestrador (`cns chain`), acompanhe registros `cns followon` sem perdas no Chat, Dashboard em 14 idiomas e Autopilot v2, reforce caminhos GraphRAG frequentes com aprendizado hebbiano particionado por privacidade + piso de decaimento `0.20` (`cns recall`), inicie repositórios não técnicos com `5` blueprints verticais, gere resumos estratégicos locais `$0` (`cns digest --strategy`) e verifique com `70` módulos Lean 4 / `13` modelos TLA+ ([`CHANGELOG.md#230--2026-12-14`](../../CHANGELOG.md#230--2026-12-14)).
- **Robustez em Uso Real, Auto-ID Atômico, `cns_card_status` no MCP `core` e `cns status --reopen` (`v2.2.4`):** Bloqueio `--auto-id` concorrente, hash de pin apenas de privacidade para streams não privados, resolução unificada de `--epic` curto, índice `cns find --stream` v3, `cns_card_status` no MCP `core` de `20` ferramentas e reabertura `cns status <ID> todo --reopen` ([`CHANGELOG.md#224--2026-12-14`](../../CHANGELOG.md#224--2026-12-14)).
- **Descoberta Ambiental entre Chats e Ponte OpenAPI 3.x Governada (`v2.2.3`):** Zero ruído no modo solo, negociação automática de sobreposições (`cns_edit_guard.py`), porta-voz único (`cns ambient`), painel em 14 idiomas e ponte REST dry-run por padrão (`cns openapi`) ([`CHANGELOG.md#223--2026-12-14`](../../CHANGELOG.md#223--2026-12-14)).
- **Redesign Zero-Loss do `README.md` e `llms.txt` (`v2.2.2`):** Porta de entrada enxuta com `docs/CLI_REFERENCE.md`, `docs/DASHBOARD_TOUR.md`, `docs/INSTALLATION.md` unificado, [`llms.txt`](../../llms.txt) na raiz e sincronização em 7 idiomas `docs/i18n/README.*.md` ([`CHANGELOG.md#222--2026-12-13`](../../CHANGELOG.md#222--2026-12-13)).
- **Autolimpeza `$0` e Autopilot v2.2 (`v2.2.0`–`v2.2.1`):** Limpeza sem exclusões sob gate Lean 4 de `576` estados (`cns housekeep`), resumos `$0` (`cns autopilot report`), escalação em 4 níveis, leases CAS remotos e Níveis 0–5 ([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)).
- **Fique Atualizado (`updates.swarmcns.ai`):** Inscreva-se em **[https://updates.swarmcns.ai](https://updates.swarmcns.ai)** ou leia o histórico em **[CHANGELOG.md](../../CHANGELOG.md)**.

---

## CLI Essencial (6 Comandos Diários)

| Comando | Finalidade |
| :--- | :--- |
| `cns ready --epic specs/EPIC_001_APP` | Listar cards cujas dependências já foram concluídas |
| `cns claim S1-01 --agent a1 --epic specs/EPIC_001_APP --owns-paths src/a.py` | Bloquear atomicamente um card e declarar arquivos |
| `cns verify S1-01 --epic specs/EPIC_001_APP -- pytest -q` | Registrar um recibo SHA-256 à prova de adulteração |
| `cns release S1-01 --agent a1 --status done --note "Tests green" --epic specs/EPIC_001_APP` | Liberar a trava e concluir o card |
| `cns recall "auth token" --limit 8` / `cns digest --strategy` | Pesquisar memória GraphRAG local ou emitir resumo estratégico local |
| `cns chain status` / `cns followon list` / `cns doctor` | Inspecionar cadeias em segundo plano, follow-ons ou saúde `DOC-01`..`DOC-21` |
| `cns upstream status` / `cns upstream check --dry-run` | Inspecionar monitores opt-in de ecossistemas externos sem ruído |

```sh
# Loop diário em 4 comandos (ou rode `cns ui` para o Dashboard ao vivo)
cns ready --epic specs/EPIC_001_APP
cns claim S1-01 --agent agent-1 --epic specs/EPIC_001_APP --owns-paths src/app.py
cns release S1-01 --agent agent-1 --status done --note "Tests green" --epic specs/EPIC_001_APP
cns checkpoint --epic specs/EPIC_001_APP

# Cadeias de orquestrador único, follow-ons duráveis, resumo estratégico local e radar upstream opcional
cns chain status
cns followon list
cns digest --strategy
cns upstream status
```

Veja todos os subcomandos, quadro Metaswarm, sandbox e flags MCP na **[Referência CLI (`docs/CLI_REFERENCE.md`)](../../docs/CLI_REFERENCE.md)**.

---

## Licença Fair Source, História e Comunidade

### Licença Fair Source (`FSL-1.1-Apache-2.0` Core + `Apache-2.0` Edge)

- **100% gratuito para uso pessoal, acadêmico, de pesquisa e interno empresarial:** Indivíduos, startups e empresas podem usar o SwarmCNS (`FSL-1.1-Apache-2.0`, `Copyright (c) 2026 Nova Spivack`) livremente em repositórios pessoais ou comerciais, convertendo-se para **`Apache-2.0`** após 2 anos ([LICENSE](../../LICENSE) · [Guia de Licenciamento (`docs/LICENSING.md`)](../../docs/LICENSING.md)).
- **Componentes Edge `Apache-2.0`:** Actions de CI (`actions/cns-proof-check/`), plugins IDE (`plugins/`), skills e templates CI (`examples/ci/`) seguem **`Apache-2.0`**. *(Versões históricas `<= v1.10.x` sob `novaspivack/eos` permanecem `AGPL-3.0-only`; licenças comerciais OEM/hosted via **[support@swarmcns.ai](mailto:support@swarmcns.ai)**.)*
- **Limites Operacionais:** O SwarmCNS é um plano de controle Git local — escritas de arquivo usam POSIX `flock` + `fsync` atômicos, checkpoints multi-arquivo são atualizações coordenadas de escritor único e o Dashboard escuta apenas em loopback (`127.0.0.1` / `localhost` / `::1`) em modo somente leitura sem `--writable` ([Architecture](../../docs/ARCHITECTURE.md) · [Security Model](../../SECURITY.md)).

### Como Foi Construído e Créditos Multiagente

O SwarmCNS surgiu da escrita de cerca de **15 milhões de linhas de código agêntico** entre Cursor, Claude Code, Codex e Antigravity — evoluindo depois com o próprio SwarmCNS coordenando Metaswarms multi-IDE em seu código-fonte. Criado e mantido por **Nova Spivack**, construído em colaboração entre:

1. **Antigravity** — Construtor principal e orquestrador Metaswarm de `v0.1` a `v2.5.2`, conduzindo o CLI em Git, servidor MCP, Dashboard local, módulos opcionais e verificação formal.
2. **Claude Code** — Codesenvolvimento multi-IDE, contribuições no módulo Theory & Reasoning e testes multisessão.
3. **Codex** — Testes de coordenação multi-IDE, refinamento de CLI e revisões de código.
4. **Grok Build (ex-Cursor)** — Testes de coordenação, integração de workspace e iteração de UI.

### Contribuições, Segurança e Comunidade

- **Contribuir e Reportar Falhas:** PRs são bem-vindos conforme **[CONTRIBUTING.md](../../CONTRIBUTING.md)** e **[CLA.md](../../CLA.md)**; envie questões de segurança ou suporte privado para **[support@swarmcns.ai](mailto:support@swarmcns.ai)** ([SECURITY.md](../../SECURITY.md)).
- **Star, Cadastro e Discussões:** **[Dê Star no repo](https://github.com/swarmcns/swarmcns)** · **[Cadastre-se em updates.swarmcns.ai](https://updates.swarmcns.ai)** · **[Participe das GitHub Discussions](https://github.com/swarmcns/swarmcns/discussions)**.
