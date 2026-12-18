<!-- cns-i18n-source: README.md -->
<!-- cns-i18n-source-sha256: 9263d140bda8c86e5fa53ba9f3bfefc81afca5f96827f28c917c99cd81f8e17d -->
<!-- mcp-name: ai.swarmcns/swarmcns -->
![SwarmCNS (CNS) — El Sistema Nervioso Central para Agentes de Programación IA](../../docs/images/swarmcns-cover.png)

# SwarmCNS™ (CNS): Sistema Nervioso Central Fair Source y nativo en Git para agentes IA

[![CI](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml/badge.svg)](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/swarmcns/swarmcns)](https://github.com/swarmcns/swarmcns/releases/latest)
[![PyPI](https://img.shields.io/pypi/v/swarmcns)](https://pypi.org/project/swarmcns/)
[![License: Fair Source (FSL-1.1-Apache-2.0)](https://img.shields.io/badge/License-FSL--1.1--Apache--2.0-blue.svg)](../../LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](../../requirements.txt)
[![GitHub stars](https://img.shields.io/github/stars/swarmcns/swarmcns?style=flat)](https://github.com/swarmcns/swarmcns/stargazers)
[![Verified by SwarmCNS](https://github.com/swarmcns/swarmcns/actions/workflows/cns-pr-proof.yml/badge.svg)](https://github.com/swarmcns/swarmcns)
[![Follow @swarmcns on X](https://img.shields.io/badge/X-@swarmcns-000000?logo=x&logoColor=white)](https://x.com/swarmcns)
[![Follow @novaspivack on X](https://img.shields.io/badge/X-@novaspivack-000000?logo=x&logoColor=white)](https://x.com/novaspivack)

Di *"card this in your CNS"* en cualquier agente de código: **SwarmCNS™ (`CNS`)** (`pip install swarmcns`, CLI: `cns` / `swarmcns`) conecta los agentes de programación IA que ya pagas entre chats, IDEs y máquinas mediante archivos Git planos. Tus modelos e IDEs son los **cerebros**; SwarmCNS es el **Sistema Nervioso Central** que los une con **Memoria** persistente, **Nervios y Sentidos** en vivo, **Reflejos de Seguridad** de `$0` y **Orquestación de Alto Nivel** opcional — sin servidor cloud, sin base de datos y sin claves API obligatorias.

[Inicio Rápido](QUICKSTART.es.md) · [Instalación y Plugins](../../docs/INSTALLATION.md) · [Referencia CLI](../../docs/CLI_REFERENCE.md) · [Tour del Panel](../../docs/DASHBOARD_TOUR.md) · [Mapa de Plataforma](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [Matriz Comparativa](../../docs/COMPARISON_MATRIX.md) · [Manuales (47 Guías)](../../docs/handbooks/README.md) · [FAQ (112 P&R)](../../docs/FAQ.md) · [Seguridad](../../SECURITY.md) · [Verificación](../../docs/VERIFICATION.md)

**Síguenos en X:** **[@swarmcns](https://x.com/swarmcns)** · **[@novaspivack](https://x.com/novaspivack)** | **Estrella, registro y avisos:** **[Star en GitHub](https://github.com/swarmcns/swarmcns)** · **[updates.swarmcns.ai](https://updates.swarmcns.ai)** ([Atom Anuncios](https://updates.swarmcns.ai/feed.atom) · [Atom Lanzamientos](https://github.com/swarmcns/swarmcns/releases.atom) · [Discussions](https://github.com/swarmcns/swarmcns/discussions))

*Idiomas: 🇺🇸 [English](../../README.md) · 🇨🇳 [简体中文](README.zh-CN.md) · 🇯🇵 [日本語](README.ja.md) · 🇰🇷 [한국어](README.ko.md) · 🇪🇸 **Español** · 🇧🇷 [Português](README.pt-BR.md) · 🇩🇪 [Deutsch](README.de.md) · 🇫🇷 [Français](README.fr.md)* *(La interfaz del Dashboard soporta **14 idiomas** incl. árabe y hebreo RTL)*

*Agentes de IA: leed [`llms.txt`](../../llms.txt) para obtener un mapa completo en una sola lectura.*

---

## Panel en Vivo y Recorrido Visual

Inicia el Dashboard local sin CDN (`cns ui` o `python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766` para el **Demo Project** de 16 épicas):

![Vista General del Panel en Vivo SwarmCNS](../../docs/images/dashboard-overview.png)

<table>
  <tr>
    <td width="50%">
      <img src="../../docs/images/dashboard-kanban.png" alt="Kanban y Acciones de Tarjeta">
      <br><b>Kanban y Acciones de Tarjeta</b> — Colas arrastrables, bloqueos por archivo y acciones en vivo.
    </td>
    <td width="50%">
      <img src="../../docs/images/dashboard-board.png" alt="Tablero Metaswarm Multi-IDE y Presencia">
      <br><b>Tablero Metaswarm Multi-IDE y Presencia</b> — Sesiones entre IDEs, reservas y relevos en hilo.
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="../../docs/images/dashboard-autopilot.png" alt="Autopilot v2 Opcional e Interruptor Global">
      <br><b>Autopilot v2 Opcional e Interruptor</b> — Oleadas autónomas acotadas, presupuesto y parada en <code>&lt;= 5s</code>.
    </td>
    <td width="50%">
      <img src="../../docs/images/dashboard-knowledge.png" alt="Grafo de Conocimiento y GraphRAG">
      <br><b>Grafo de Conocimiento y GraphRAG</b> — Grafo interactivo de 353 nodos que enlaza decisiones, specs y código.
    </td>
  </tr>
</table>

Explora las más de 20 capturas en el **[Tour del Panel (`docs/DASHBOARD_TOUR.md`)](../../docs/DASHBOARD_TOUR.md)**.

---

## Por Qué Existe SwarmCNS

Los swarms integrados en Antigravity, Claude Code, Codex y Cursor son efímeros y quedan atrapados en un solo chat. Como un **Sistema Nervioso Central** biológico, SwarmCNS conecta cada agente mediante cuatro capas: **Memoria** (épicas, tarjetas, decisiones y GraphRAG local en Git que sobreviven a reinicios de chat), **Nervios y Sentidos** (tablero Metaswarm entre IDEs, bloqueos atómicos y bots externos leyendo X, correo, CRM y soporte), **Reflejos de Seguridad de `$0`** (reflejos deterministas, Constitución IA `Layer 0.5`, disyuntores de bloqueo/bucles, cuarentena de tarjetas tóxicas, kill switch `<= 5s` y auto-mantenimiento `$0`), y **Orquestación Superior Opcional** (Autopilot v2, Equipos y Personas Especialistas, Flujos Componibles, Paneles Dialécticos / Crucibles, Blueprints YAML y FinOps — núcleo ligero sin ceremonia hasta que decides activarlo).

Estas capas resuelven los siete fallos reales de la ingeniería multiagente:

- **Degradación de contexto y amnesia de sesión:** Los reinicios borran decisiones y restricciones — SwarmCNS guarda `DECISIONS.md`, GraphRAG `cns recall` y Memoria Negativa `cns rewind` en Git.
- **Colisiones entre agentes y deriva de ramas:** Las sesiones paralelas sobrescriben archivos — reclamos atómicos, rechazo estricto de `owns_paths` en el mismo árbol (además de `strict_path_locks: true` / `--strict-paths` para rechazar solapamientos también entre worktrees separados), worktrees enlazados y `ForkedSessionError` evitan conflictos antes del merge.
- **Falsos "terminado" sin verificar:** Los agentes cantan victoria sin re-ejecutar pruebas — SwarmCNS exige recibos `Owned Files SHA-256`, escenarios Holdout ciegos y revisión cruzada `Writer != Auditor`.
- **Costes desbocados y bucles silenciosos:** Los agentes queman tokens en bucles infinitos — disyuntores de reintentos, topes de gasto, cuarentena tóxica y watchdogs detienen el desperdicio.
- **Dependencia de BD en la nube y un solo IDE:** En lugar de encerrarte en SaaS o un único harness, todo reside en archivos Git planos sin servidor ni BD.
- **Bots externos dispersos sin memoria compartida:** Bots de X, correo, CRM y soporte operan aislados — SwarmCNS los unifica en flujos de entrada en cuarentena.
- **Falta de barreras bajo control humano:** Impone una Constitución `Layer 0.5` inmutable para agentes, kill switch `<= 5s` y privacidad local `PRIV-06`.

Compara SwarmCNS frente a factorías cloud y frameworks en la **[Matriz Comparativa (`docs/COMPARISON_MATRIX.md`)](../../docs/COMPARISON_MATRIX.md)**.

---

## Capacidades Clave

- **Metaswarms Multi-IDE y Descubrimiento Ambiental en Git Plano:** Coordina Claude Code, Codex, Antigravity, Cursor (Grok Build), Gemini CLI y OpenClaw simultáneamente en un repositorio con **Descubrimiento Ambiental entre Chats**, negociación previa de ediciones y arbitraje de portavoz único (`cns ambient`) — sin servidor cloud, sin BD y sin claves API ([Manual de Metaswarm Local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
- **Verificación Formal y Pruebas Reales en Laboratorios de Escala:** Lanzamos de 20 a 50 agentes concurrentes — inyectando bloqueos, contención de locks, tarjetas tóxicas y paradas de emergencia a mitad de oleada — y resistió con **cero reclamos perdidos, cero corrupción, parada en `<= 5s` y latencia p95 `<40ms`** (`8/8` suites del Autopilot Test Lab, `cns sim-lab`). Debajo hay rigor matemático real: **`78` módulos Lean 4 sin `sorry` (`863` teoremas)**, **`13` especificaciones TLA+ (`26` configs, `2.99M+` estados)** y trinquete AST `<1s` ([docs/VERIFICATION.md](../../docs/VERIFICATION.md)).
- **Cadenas de Orquestador Único, Seguimientos Durables y Orquestación Opcional:** Empieza sin ceremonia en modo solo, o ejecuta **Cadenas de Swarm en Segundo Plano** multiflujo (`cns chain`) y un **Registro de Seguimiento** sin pérdidas (`cns followon`) en Chat, Panel y **Autopilot v2** — junto con **`13` Personas Especialistas**, **`5` Equipos**, **Flujos Componibles** (`/cns-flow`), **Paneles Dialécticos** (`/cns-panel`), **Blueprints YAML** (`24` bucles: `19` de ingeniería + `5` verticales / `28` plantillas), **Constitución Layer 0.5**, leases CAS remotos y **Auto-mantenimiento `$0`** (`cns housekeep`) ([Manual del Ciclo Autónomo](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)).
- **GraphRAG Local, Búsqueda `<100ms` y Resumen Estratégico Local:** Encuentra soluciones, decisiones y contradicciones al instante mediante SQLite FTS5 + PageRank Personalizado (`cns recall`), `cns find` y **Resúmenes Estratégicos** locales bajo demanda (`cns digest --strategy`) ([Manual Knowledge Factory](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md)).
- **Hub de Bots Externos, Multi-Flujo y OpenAPI 3.x Más Allá del Código:** Enruta X, correo, CRM, soporte y especificaciones **OpenAPI 3.x gobernadas** con dry-run por defecto (`cns openapi`) mediante `cns_routing.yaml`, `cns_intake_add` / `cns_intake_resolve` y webhooks firmados ([Manual de Bots Externos](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md)).
- **Dashboard Offline en 14 Idiomas, FinOps y Servidor MCP/ACP Compacto:** Interfaz sin CDN (`2,731` claves UI × `14` idiomas incl. RTL árabe/hebreo, Mapa tipo Metro, cabina de Cadenas y Seguimientos, Grafo de Conocimiento, resolución de Conflictos Ambientales, Radar de Deriva Upstream), FinOps empírico por tarjeta, SPI `cns_extensions`, `cns acp serve` y **`86` herramientas MCP** (`core` compacto de `20` por defecto) ([Manual MCP Chief of Staff](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)).
- **Privacidad Zero-Trust (`PRIV-06`) y Libertad Fair Source:** Cuatro posturas de privacidad, sandboxing OCI y `FSL-1.1-Apache-2.0` Core + `Apache-2.0` Edge — **100% gratis internamente** para uso personal, investigador y empresarial ([SECURITY.md](../../SECURITY.md) · [docs/LICENSING.md](../../docs/LICENSING.md)).

---

## Inicio Rápido (60 Segundos)

Requiere **Git** y **Python 3.10+** (`PyYAML`) en macOS o Linux.

```sh
# 1. Instala el CLI de SwarmCNS y el servidor MCP desde PyPI
pip install swarmcns

# 2. Inicializa tu repositorio Git (configuración segura y reversible; usa --profile light por defecto o pasa --profile full)
cns init --repo .

# 3. Crea, reclama, verifica con pruebas reales y cierra una tarjeta
cns new S1-01 --epic specs/EPIC_001_APP --title "Implement auth"
cns claim S1-01 --agent agent-1 --epic specs/EPIC_001_APP --owns-paths src/auth.py
cns verify S1-01 --epic specs/EPIC_001_APP -- pytest -q
cns release S1-01 --agent agent-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP

# 4. Abre el Dashboard local en vivo (solo loopback 127.0.0.1)
cns ui
```

O pega el **[Prompt de Inicio](../../instructions/GET_STARTED_PROMPT.md)** en cualquier agente (o prueba primero en una copia aislada con el **[Prompt de Prueba](../../instructions/DRY_RUN_PROMPT.md)**). Consulta **[QUICKSTART](QUICKSTART.es.md)** y **[docs/INSTALLATION.md](../../docs/INSTALLATION.md)** para plugins y actualizaciones seguras.

**Compatible con:** Claude Code · OpenAI Codex · Google Antigravity · Gemini CLI · Grok Build (Cursor) · OpenClaw · Cognition Devin · OpenCode · Cline · Roo Code · Windsurf · Zed · Block Goose · Sourcegraph Amp · VS Code / GitHub Copilot · Claude Desktop · Nous Research Hermes · LangGraph · CrewAI · Google ADK · OpenAI Agents SDK · PydanticAI · y cualquier cliente MCP o ACP.

---

## Formas de Usar SwarmCNS

**Núcleo ligero por defecto** — empieza en Nivel 0 con tarjetas Git simples (`new` → `claim` → `verify` → `release`); equipos, flujos, paneles, Autopilot y auto-mantenimiento son 100% opcionales:

- **Desarrollador Individual:** Tarjetas sin burocracia, `DECISIONS.md` persistente, worktrees y Memoria Negativa `cns rewind` para no perder contexto entre chats ([Guía de Usuario](../../docs/USER_GUIDE.md) · [Manual Worktree & `cns rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md)).
- **Metaswarm Multi-IDE:** Ejecuta Antigravity `/swarm`, Claude Code, Codex, Cursor, Gemini CLI y OpenClaw juntos en un repositorio sin colisiones ([Manual Metaswarm Local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [Seguridad](../../SECURITY.md)).
- **Equipos, Flujos, Paneles Dialécticos y Blueprints (Opcional):** Activa `5` equipos (`core_delivery`, `research_lab`, `product_discovery`, `program_governance`, `design_studio`), `13` personas especialistas, flujos recursivos (`/cns-flow`), Paneles Dialécticos (`/cns-panel`) y `24` blueprints YAML (`19` de ingeniería + `5` bucles iniciales verticales) ([Manual de Flujos, Equipos y Paneles](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)).
- **Hub de Bots Externos (Más Allá del Código):** Conecta bots de X, correo, CRM y soporte mediante `inbox_only` MCP (`cns_intake_add` / `cns_intake_resolve`) ([Manual de Bots Externos](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md) · [Bandeja y Puente Email](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md)).
- **Autopilot v2 Opcional y Auto-mantenimiento `$0`:** Activa `cns dispatch` (`/cns-autopilot`, `cns autopilot report`, `cns_autopilot_report`) en los Niveles 0–5 bajo la Constitución **Layer 0.5**, kill switch `<= 5s` y `$0` `cns housekeep`. Pruébalo a coste `$0` en el **[Advanced Test Lab](../../examples/advanced-test-lab/README.md)** (`python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json`) ([Manual del Ciclo Autónomo](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)).

### Elige Tu Nivel de Autonomía (Levels 0–5)

| Nivel | Modo | Punto de Entrada Principal | Guardarraíles Clave |
| :--- | :--- | :--- | :--- |
| **0–1** | **Memoria Git Solo y Cola Guiada** | `cns new` → `claim` → `verify` → `release`, `/cns-next` | Cero ceremonia, POSIX `flock`, recibos SHA-256 |
| **2** | **Swarms, Equipos y Paneles Coordinados** | `/swarm`, `/cns-flow`, `/cns-panel`, `cns teams` | Bloqueos `owns_paths`, `13` personas (`can_edit_code: false`), `awaiting: human` |
| **3–4** | **Autopilot Canario y Multi-Oleada Acotada** | `/cns-autopilot dry-run` → `start --once` / `--profile engineer` | Worktrees aislados, topes de gasto, `Writer != Auditor`, kill switch `<= 5s` |
| **5** | **Autopilot Continuo por Reflejos** | `cns reflex eval` + `cns service install` + `/cns-govern` | Constitución Layer `0.5`, bloqueo `DEC-*`, Causal Rollback, muro humano `L4` |

---

## Capacidades de la Plataforma de un Vistazo

| Capacidad | Qué Te Da SwarmCNS | Ver Más |
| :--- | :--- | :--- |
| **Verificación Formal y Test Labs** | **78 módulos Lean 4** (`683` teoremas públicos / `863` totales, `0 sorry`), **13 modelos TLA+** (`26` configs, `2.99M+` estados), trinquetes AST `<1s`, **Autopilot Test Lab** `$0` (`8/8` suites, `36/36` checks, `cns sim-lab`) y **Simulación 20–50 Agentes** (`0` dobles reclamos, `0` corrupción, `0` mensajes perdidos, `p95 <= 36ms`). | [docs/VERIFICATION.md](../../docs/VERIFICATION.md) · [Manual de Verificación Formal](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) |
| **Servidor MCP y ACP Nativo** | MCP `stdio` y HTTP loopback sin dependencias (**`86` herramientas en `6` perfiles**: `core` `20` por defecto, `readonly` `43`, `owner_readonly` `43`, `inbox_only` `2`, `cos` `84`, `full` `86`), `16` presets de cliente, recetas de frameworks (`LangGraph`, `CrewAI`, `Google ADK`, `OpenAI Agents SDK`) y `cns acp serve`. | [Manual MCP Chief of Staff](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Perfiles MCP](../../docs/CLI_REFERENCE.md#least-privilege-mcp-profiles--tool-tiers) |
| **Plugins IDE Oficiales y Upgrades** | Instalación en **3 capas sin conflictos** para **10 ecosistemas IDE** + **6 marketplaces** (`17` comandos `/cns*`, `18` skills, `0` sobrecarga de contexto) y `--upgrade` en `<5s`. | [docs/INSTALLATION.md](../../docs/INSTALLATION.md) · [Manual Plugins IDE](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md) |
| **GraphRAG Local y Búsqueda Rápida** | SQLite FTS5 `0o600` + grafo de 2 saltos (`cns recall`) y `cns find` con refresco incremental `<100ms` y partición estricta `PRIV-06`. | [Knowledge Factory](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md) · [Manual de Recall](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md) |
| **Módulos, Blueprints y `cns_extensions` SPI** | Núcleo ligero (`PyYAML` + stdlib), `8` módulos opcionales, `28` plantillas, `24` blueprints (`19` de ingeniería + `5` verticales), `13` personas, `5` equipos, `4` flujos y `47` Manuales Operativos. | [Mapa de Plataforma](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [47 Manuales](../../docs/handbooks/README.md) |

---

## Novedades en `v2.5.2`

- **Comprobación más estricta de referencias privadas y puertas de privacidad y auditoría más seguras (`v2.5.2`):** Cada campo de relación de una tarjeta se revisa ahora en busca de enlaces a tarjetas y épicas privadas, se detectan los ID privados exactos y los registros de CI muestran un código corto `private-ref:` en lugar del ID privado. Los archivos de configuración ilegibles y el historial de Git truncado o superficial ahora bloquean en lugar de pasar en silencio, los hooks de Git comprueban exactamente lo que confirmas y subes, el enmascarado de claves `age` es más seguro, los valores de visibilidad desconocidos se tratan de forma estricta y `ssh-keygen` solo se busca en rutas de sistema de confianza, incluidas NixOS y Linuxbrew ([`CHANGELOG.md#252--2026-12-18`](../../CHANGELOG.md#252--2026-12-18)).

### Lanzamientos Recientes

- **Hooks Nativos de OpenCode, Ratio de Acierto de Caché FinOps y Auto-Atribución, Auto-Importación Opcional y Servicio Permanente del Dashboard (`v2.5.1`):** Incorpora el plugin TypeScript sin dependencias para OpenCode (`plugins/opencode-swarmcns/cns.ts`, instalado con `scripts/install_plugin.py --target opencode`, con guardia `tool.execute.before`, inyección en vivo de directivas `.cns-board/` y seguimientos, `cns doctor` `DOC-10` y auditoría `cns verify-repo`); calcula ratios exactos de caché de prompts para Antigravity, Claude Code y Codex (`cns usage leaderboard --json` + KPI y columna en los 14 idiomas del Dashboard, `2,731` claves), auto-atribución por sesión IDE y ventana de reclamo inequívoca, y tarifas `gemini-4-hydrogen-tiered-high` (+ variantes Gemini 4); añade el interruptor opcional (OFF por defecto) **Auto-Import IDE Costs** en Ajustes y `cns site service install|uninstall|status|restart` en loopback (`launchd`/`systemd --user`) con reinicio automático al actualizar `~/.cns`, además de fijación de IP en transporte remoto y mejoras en cabecera móvil ([`CHANGELOG.md#251--2026-12-17`](../../CHANGELOG.md#251--2026-12-17)).

- **Radar de Deriva Upstream sin Ruido Opcional y Auto-Mantenimiento Graduado (`v2.5.0`):** Supervisa de forma opcional (desactivado por defecto) CLIs externos sin dependencias, especificaciones MCP, integraciones de IDE y adaptadores de SDK, filtra el ruido de lanzamientos rutinarios para abrir alertas deduplicadas en bandeja solo ante cambios incompatibles, de protocolo o seguridad, protege los repositorios consumidores mediante límites estrictos de núcleo y puertas Lean 4 (`78` módulos / `683` públicos / `863` teoremas totales) en los modos `report_only`, `approve_pr` y `autopilot_patch` opcional, añade CI semanal aislada Live-SDK Canary (`LangGraph`, `CrewAI`, `Google ADK`, `OpenAI Agents SDK`), incorpora la herramienta MCP de solo lectura `cns_upstream_status` (`86` herramientas manteniendo `core=20`), añade controles del Radar en los 14 idiomas del Dashboard y mejora la fiabilidad de CI en Ubuntu ([`CHANGELOG.md#250--2026-12-16`](../../CHANGELOG.md#250--2026-12-16) · [Manual de Radar de Deriva Upstream](../../docs/handbooks/UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md)).

- **Mejoras de la Comunidad — Avisos de Solapamiento en MCP `cns_claim`, `strict_path_locks` y Sellos `source_id` (`v2.4.1`):** Devuelve avisos de solapamiento entre worktrees y rutas aditivas compartidas directamente en las respuestas de MCP `cns_claim` y CLI `cns claim --json`, destaca `strict_path_locks: true`, añade sellos `source_id` seguros para `PRIV-06` en artefactos exportados y acelera CI en macOS ([`CHANGELOG.md#241--2026-12-16`](../../CHANGELOG.md#241--2026-12-16)).

- **Puerta de Coherencia Preflight en Dos Niveles, Adopción Ligera, Ergonomía de Enjambre, Interoperabilidad de Frameworks y QA Local en Devcontainer (`v2.4.0`):** Añade comprobaciones de coherencia entre épicas en `<200ms` (`cns preflight` / MCP `cns_preflight_check`, `85` herramientas MCP manteniendo `core=20`), perfiles `cns init --profile light|full` + `cns upgrade-profile` y sugerencias silenciosas `cns hints`, herramientas diarias y de procedencia (`cns today`, `cns find --since`, `cns knowledge coverage`, ponderación de procedencia en recall, triaje de recuperación, `reads_paths` + `cns stale --rerun` opcional, sembrado CoW de worktrees, `shared_additive_paths` + hooks de merge-driver, protección de rebase en despertar), recetas sin dependencias core para **LangGraph, CrewAI, Google ADK y OpenAI Agents SDK** ([examples/integrations/agent-frameworks/](../../examples/integrations/agent-frameworks/README.md)), QA efímero en Docker/Colima Devcontainer (`cns qa-gate devcontainer`) y `4` nuevas matrices Lean 4 (`77` módulos / `674` públicos / `854` totales, `0 sorry`) ([`CHANGELOG.md#240--2026-12-16`](../../CHANGELOG.md#240--2026-12-16)).
- **Endurecimiento del Recorrido Hebbiano en GraphRAG Confirmado por Uso (`v2.3.3`):** Reemplaza el autorrefuerzo por simple consulta con coactivación real y confirmación de uso — los refuerzos en tiempo de consulta solo aplican a puentes ancla-a-ancla coincidentes, los vecinos no visitados esperan en una ventana de 15 minutos particionada bajo `PRIV-06` y se confirman al abrirse (`cns brief`, MCP `cns_card_read`, Dashboard `/api/doc`) o citarse al cerrar (`cns release --status done`), los ayudantes internos pasan `reinforce=False` y la puerta de señal de 64 estados está demostrada en Lean 4 ([`CHANGELOG.md#233--2026-12-16`](../../CHANGELOG.md#233--2026-12-16)).
- **Auditoría Unificada Next-Batch, Notas de Trabajo Borrador vs. Revisadas y Banner de Actualización (`v2.3.2`):** Ejecuta `cns next` (o `cns_next_batch` MCP) para un lote de triaje `$0` en todo el repositorio entre ingesta en cuarentena, tarjetas rápidas, seguimientos abiertos, cierres, borradores y trabajo listo (niveles de política Autopilot `tier1`/`tier2`/`tier3`), distingue notas de trabajo de agentes sin revisar con `cns new --draft`, `cns review` y `cns recall --reviewed-only`, y muestra un banner descartable sin conexión **What's New** y filtro de plataforma hardware en **Experiments** en los 14 idiomas del Dashboard (`2,634` claves) ([`CHANGELOG.md#232--2026-12-15`](../../CHANGELOG.md#232--2026-12-15)).

- **Claridad Inactivo/Planificado vs. En Ejecución, Recolector Mecánico de Seguimientos y Pulido Móvil (`v2.3.1`):** Etiqueta pares ambientales como `[running:<card>]`, `[editing:<paths>]` o `[idle]` con contadores `(R running, E editing)`, muestra el `execution_state` derivado de cada épica (`planned | idle | running | blocked | complete`) en CLI, `cns top` y el Dashboard de 14 idiomas, recolecta mecánicamente `## Follow-on tasks` mediante hook `Stop` `$0` + barrido `PreInvocation` `<50ms` + `cns release --followon`, y añade margen inferior móvil para el botón flotante de chat en `#boardChainsFollowonsPanel` ([`CHANGELOG.md#231--2026-12-15`](../../CHANGELOG.md#231--2026-12-15)).
- **Cadenas en Segundo Plano de Orquestador Único, Registro de Seguimiento y GraphRAG Hebbiano (`v2.3.0`):** Ejecuta cadenas declarativas multiflujo desde un solo chat de Orquestador (`cns chain`), registra seguimientos `cns followon` sin pérdidas en Chat, Dashboard de 14 idiomas y Autopilot v2, refuerza rutas GraphRAG frecuentes mediante aprendizaje hebbiano particionado por privacidad + piso de decaimiento `0.20` (`cns recall`), inicia repositorios no técnicos con `5` blueprints verticales, genera resúmenes estratégicos locales `$0` (`cns digest --strategy`) y verifica con `70` módulos Lean 4 / `13` modelos TLA+ ([`CHANGELOG.md#230--2026-12-14`](../../CHANGELOG.md#230--2026-12-14)).
- **Endurecimiento en Uso Real, Auto-ID Atómico, `cns_card_status` en MCP `core` y `cns status --reopen` (`v2.2.4`):** Bloqueo `--auto-id` concurrente, hash de pin exclusivo de privacidad para streams no privados, resolución unificada de `--epic` corto, índice `cns find --stream` v3, `cns_card_status` en MCP `core` de `20` herramientas y reapertura `cns status <ID> todo --reopen` ([`CHANGELOG.md#224--2026-12-14`](../../CHANGELOG.md#224--2026-12-14)).
- **Descubrimiento Ambiental entre Chats y Puente OpenAPI 3.x Gobernado (`v2.2.3`):** Cero ruido en modo solo, negociación automática de solapamientos (`cns_edit_guard.py`), portavoz único (`cns ambient`), panel de respuesta en 14 idiomas y puente REST dry-run por defecto (`cns openapi`) ([`CHANGELOG.md#223--2026-12-14`](../../CHANGELOG.md#223--2026-12-14)).
- **Rediseño Zero-Loss de `README.md` y `llms.txt` (`v2.2.2`):** Portada clara respaldada por `docs/CLI_REFERENCE.md`, `docs/DASHBOARD_TOUR.md`, `docs/INSTALLATION.md` unificado, [`llms.txt`](../../llms.txt) raíz y sincronización en 7 idiomas `docs/i18n/README.*.md` ([`CHANGELOG.md#222--2026-12-13`](../../CHANGELOG.md#222--2026-12-13)).
- **Auto-Mantenimiento `$0` y Autopilot v2.2 (`v2.2.0`–`v2.2.1`):** Limpieza sin borrados bajo compuerta Lean 4 de `576` estados (`cns housekeep`), resúmenes `$0` (`cns autopilot report`), escalación en 4 niveles, leases CAS remotos y Niveles 0–5 ([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)).
- **Mantente al Día (`updates.swarmcns.ai`):** Suscríbete en **[https://updates.swarmcns.ai](https://updates.swarmcns.ai)** o revisa el historial completo en **[CHANGELOG.md](../../CHANGELOG.md)**.

---

## CLI Esencial (6 Comandos Diarios)

| Comando | Propósito |
| :--- | :--- |
| `cns ready --epic specs/EPIC_001_APP` | Listar tarjetas cuyas dependencias están todas listas |
| `cns claim S1-01 --agent a1 --epic specs/EPIC_001_APP --owns-paths src/a.py` | Bloquear atómicamente una tarjeta y declarar archivos |
| `cns verify S1-01 --epic specs/EPIC_001_APP -- pytest -q` | Registrar un recibo SHA-256 a prueba de manipulaciones |
| `cns release S1-01 --agent a1 --status done --note "Tests green" --epic specs/EPIC_001_APP` | Liberar el bloqueo y marcar la tarea como completada |
| `cns recall "auth token" --limit 8` / `cns digest --strategy` | Buscar memoria GraphRAG local o emitir un resumen estratégico local |
| `cns chain status` / `cns followon list` / `cns doctor` | Inspeccionar cadenas en segundo plano, seguimientos o salud `DOC-01`..`DOC-21` |
| `cns upstream status` / `cns upstream check --dry-run` | Inspeccionar observadores opcionales de ecosistemas externos sin ruido |

```sh
# Bucle diario en 4 comandos (o ejecuta `cns ui` para abrir el Dashboard)
cns ready --epic specs/EPIC_001_APP
cns claim S1-01 --agent agent-1 --epic specs/EPIC_001_APP --owns-paths src/app.py
cns release S1-01 --agent agent-1 --status done --note "Tests green" --epic specs/EPIC_001_APP
cns checkpoint --epic specs/EPIC_001_APP

# Cadenas de orquestador único, seguimientos durables, resumen estratégico local y radar upstream opcional
cns chain status
cns followon list
cns digest --strategy
cns upstream status
```

Consulta cada subcomando, operación del tablero, sandbox y opciones MCP en la **[Referencia CLI (`docs/CLI_REFERENCE.md`)](../../docs/CLI_REFERENCE.md)**.

---

## Licencia Fair Source, Historia y Comunidad

### Licencia Fair Source (`FSL-1.1-Apache-2.0` Core + `Apache-2.0` Edge)

- **100% gratis para uso personal, académico, de investigación e interno empresarial:** Particulares, startups y empresas pueden usar SwarmCNS (`FSL-1.1-Apache-2.0`, `Copyright (c) 2026 Nova Spivack`) libremente en repositorios propios o comerciales; se convierte automáticamente a **`Apache-2.0`** tras 2 años ([LICENSE](../../LICENSE) · [Guía de Licencias (`docs/LICENSING.md`)](../../docs/LICENSING.md)).
- **Componentes Edge `Apache-2.0`:** Las CI Actions (`actions/cns-proof-check/`), plugins IDE (`plugins/`), skills y plantillas CI (`examples/ci/`) se distribuyen bajo **`Apache-2.0`**. *(Las versiones históricas `<= v1.10.x` bajo `novaspivack/eos` siguen siendo `AGPL-3.0-only`; licencias comerciales OEM/hosted vía **[support@swarmcns.ai](mailto:support@swarmcns.ai)**.)*
- **Límites Operativos:** SwarmCNS es un plano de control local en Git — las escrituras de archivo usan `flock` + `fsync` atómicos, los checkpoints multi-archivo son actualizaciones coordinadas de escritor único y el Dashboard local escucha solo en loopback (`127.0.0.1` / `localhost` / `::1`) en modo solo lectura salvo `--writable` ([Architecture](../../docs/ARCHITECTURE.md) · [Security Model](../../SECURITY.md)).

### Cómo Se Construyó y Autoría Multiagente

SwarmCNS nació tras escribir cerca de **15 millones de líneas de código agéntico** entre Cursor, Claude Code, Codex y Antigravity — y evolucionó usando al propio SwarmCNS en Metaswarms multi-IDE sobre su propio repositorio. Creado y mantenido por **Nova Spivack**, con desarrollo colaborativo junto a:

1. **Antigravity** — Constructor principal y orquestador Metaswarm desde `v0.1` hasta `v2.5.2`, impulsando el CLI en Git, servidor MCP, Dashboard local, módulos opcionales y verificación formal.
2. **Claude Code** — Co-desarrollo multi-IDE, contribuciones al módulo Theory & Reasoning y pruebas multisesión.
3. **Codex** — Pruebas de coordinación multi-IDE, refinamiento CLI y revisiones de código.
4. **Grok Build (antes Cursor)** — Pruebas de coordinación, integración en workspace e iteración de UI.

### Contribuir, Seguridad y Comunidad

- **Contribuciones y Seguridad:** Pull requests bienvenidos bajo **[CONTRIBUTING.md](../../CONTRIBUTING.md)** y **[CLA.md](../../CLA.md)**; reporta fallos de seguridad o soporte privado a **[support@swarmcns.ai](mailto:support@swarmcns.ai)** ([SECURITY.md](../../SECURITY.md)).
- **Estrella, Registro y Debate:** **[Dale Star al repo](https://github.com/swarmcns/swarmcns)** · **[Regístrate en updates.swarmcns.ai](https://updates.swarmcns.ai)** · **[Únete a GitHub Discussions](https://github.com/swarmcns/swarmcns/discussions)**.
