<!-- cns-i18n-source: README.md -->
<!-- cns-i18n-source-sha256: 64bb0bede24960eb88fe07af040528cfbe1d86cbb8c537374b64e32cfbb8c2b0 -->
<!-- mcp-name: ai.swarmcns/swarmcns -->
# SwarmCNS™: OS multiagente Fair Source y nativo en Git

[![CI](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml/badge.svg)](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/swarmcns/swarmcns)](https://github.com/swarmcns/swarmcns/releases/latest)
[![PyPI](https://img.shields.io/pypi/v/swarmcns)](https://pypi.org/project/swarmcns/)
[![License: Fair Source (FSL-1.1-Apache-2.0)](https://img.shields.io/badge/License-FSL--1.1--Apache--2.0-blue.svg)](../../LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](../../requirements.txt)
[![GitHub stars](https://img.shields.io/github/stars/swarmcns/swarmcns?style=flat)](https://github.com/swarmcns/swarmcns/stargazers)
[![Verified by SwarmCNS](https://github.com/swarmcns/swarmcns/actions/workflows/cns-pr-proof.yml/badge.svg)](https://github.com/swarmcns/swarmcns)
[![Follow @swarmcns on X](https://img.shields.io/badge/X-@swarmcns-000000?logo=x&logoColor=white)](https://x.com/swarmcns)
[![Follow @novaspivack on X](https://img.shields.io/badge/X-@novaspivack-000000?logo=x&logoColor=white)](https://x.com/novaspivack)

> **SwarmCNS es el sistema nervioso agéntico.**
> **Una innovadora capa de coordinación multiplataforma para agentes de IA y enjambres.**

SwarmCNS es el plano de control 100 % gratuito y nativo en Git que conecta los agentes de programación por los que ya pagas entre chats, IDEs y máquinas en archivos planos de Git — convirtiendo herramientas aisladas en un enjambre de ingeniería con memoria persistente, a prueba de colisiones y verificado formalmente, con cero servidores en la nube, cero bases de datos y cero claves de API.

[Inicio rápido](QUICKSTART.es.md) · [Mapa de plataforma](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [Matriz comparativa](../../docs/COMPARISON_MATRIX.md) · [Hoja de referencia de la CLI](#hoja-de-referencia-de-la-cli) · [Preguntas frecuentes (106 PyR)](../../docs/FAQ.md) · [Manuales (46 guías)](../../docs/handbooks/README.md) · [Modelo de seguridad](../../SECURITY.md) · [Verificación](../../docs/VERIFICATION.md) · [Lanzamientos](https://github.com/swarmcns/swarmcns/releases) · [Registro y lista de correo](https://updates.swarmcns.ai)

![SwarmCNS — The Agentic Nervous System for AI Coding Agents](../../docs/images/swarmcns-cover.png)

- **Metaswarms multi-IDE:** Coordina chats separados, herramientas y portátiles (Claude Code, OpenAI Codex, Antigravity, Cursor, Gemini CLI, OpenClaw) sobre el mismo repositorio mediante reclamos atómicos de tarjetas, bloqueos por alcance de archivos declarado y un tablero sincronizado por Git — sin servidor en la nube y sin claves de API.
- **Pruebas por encima del optimismo:** Las tareas solo se cierran con recibos de verificación SHA-256 a prueba de manipulaciones, Escenarios Holdout ciegos opcionales y revisión mecánica entre modelos (`Writer != Auditor`), respaldados por invariantes formales en Lean 4 y TLA+.
- **Autonomía constitucional:** Trabaja sin ceremonia alguna en programación individual, u opta por Autopilot v2 regido por una Constitución de IA por defecto inmutable para agentes (`Layer 0.5`), reflejos deterministas de `$0` y un kill-switch global de `<= 5s`.

> **Núcleo ligero por defecto — todas las personas, equipos, flujos componibles, paneles, puertas y enrutamiento de modelos son 100 % opcionales (opt-in).** La programación diaria en solitario o en enjambre pequeño no requiere ninguna configuración adicional más allá de simples tarjetas en Git (`new` → `claim` → `verify` → `release`).

**Compatible con:** Claude Code · OpenAI Codex · Google Antigravity · Gemini CLI (incl. Google Workspace Gemini) · Grok Build (Cursor) · OpenClaw · Cognition Devin · OpenCode · Cline · Roo Code · Windsurf · Zed · Block Goose · Sourcegraph Amp · VS Code / GitHub Copilot · Claude Desktop · y cualquier cliente MCP o ACP o framework de agentes (LangGraph, CrewAI, PydanticAI, SDKs de OpenAI y Anthropic). Consulta [Clientes MCP y orquestadores compatibles](#clientes-mcp-y-orquestadores-compatibles).

**Cómo se compara SwarmCNS:** A diferencia de las fábricas de software alojadas o los harnesses de un solo proveedor, SwarmCNS nunca sustituye a tus agentes de programación ni obliga a llevar tu estado a una base de datos en la nube — lee la **[Matriz Comparativa de SwarmCNS (`docs/COMPARISON_MATRIX.md`)](../../docs/COMPARISON_MATRIX.md)** lado a lado.

**Síguenos en X:** **[@swarmcns](https://x.com/swarmcns)** — cuenta oficial en X · **[@novaspivack](https://x.com/novaspivack)** — creador de SwarmCNS

**Dale estrella y sigue el proyecto:** Si SwarmCNS ayuda a tu flujo de trabajo, **[⭐ dale una estrella a este repositorio](https://github.com/swarmcns/swarmcns)**, activa **Watch → Custom → Releases** (o el [feed Atom de Releases](https://github.com/swarmcns/swarmcns/releases.atom)) y únete a [Discussions](https://github.com/swarmcns/swarmcns/discussions).

*También disponible en: [English](../../README.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · **Español** · [Português](README.pt-BR.md) · [Deutsch](README.de.md) · [Français](README.fr.md)* *(y el **Panel UI de SwarmCNS** admite **14 idiomas**, incluido RTL para árabe y hebreo)*

---

## Por qué existe SwarmCNS

Cualquiera que desarrolle software real o proyectos de investigación con agentes de programación de IA (**Antigravity, Claude Code, Codex, Grok Build (antes Cursor)**) choca rápidamente contra cinco muros:

- **Degradación del contexto y amnesia de sesión:** Los chats largos se compactan o reinician, y los agentes olvidan decisiones arquitectónicas, errores abiertos o por qué existía una restricción ayer.
- **Desincronización del estado:** Los planes viven en un archivo Markdown, las casillas de verificación en otro y los resúmenes de chat en un tercero — hasta que nadie sabe qué está realmente terminado, bloqueado o seguro para continuar.
- **Afirmaciones de "terminado" sin verificar:** Los agentes declaran victoria cuando el código cambió después de ejecutar las pruebas o sin comprobaciones independientes.
- **Colisiones entre múltiples agentes y humanos:** Sesiones paralelas sobrescriben los mismos archivos, o un humano reprioriza el trabajo mientras un agente está en mitad de una edición.
- **Chats en silos y dependencia de herramientas:** Chats separados, IDEs distintos y herramientas SaaS externas de gestión de proyectos no tienen una forma compartida de negociar la propiedad de archivos, pausarse limpiamente o mantener el estado dentro de Git.

SwarmCNS surgió directamente de escribir aproximadamente **15 millones de líneas de código agéntico** entre Cursor, Claude Code, Codex y Antigravity ([lee la historia de origen](#cómo-se-construyó-swarmcns)). Tus modelos de código e IDEs son los **cerebros**; SwarmCNS es el **sistema nervioso nativo en Git** que los conecta — aportando memoria compartida (`DECISIONS.md`, GraphRAG `cns recall`, Memoria Negativa `cns rewind`), reflejos locales de `$0` antes de despertar un LLM, coordinación y señalización (`.cns-board/`, bloqueos atómicos, reservas de alcance de archivos) y homeostasis de seguridad (salvaguardas constitucionales, control de ritmo presupuestario, kill-switch `<= 5s`, recibos de verificación a prueba de manipulaciones).

### Por qué SwarmCNS potencia los enjambres integrados en el IDE (no es redundante)

Los enjambres integrados en Antigravity, Claude Code, Codex y Cursor son excelentes para lanzar subagentes en paralelo dentro de un solo chat — pero esos trabajadores siguen siendo efímeros, limitados a una sola herramienta y acotados a una única sesión. SwarmCNS se sitúa por debajo como el plano de control compartido nativo en Git que hace que cada enjambre integrado sea drásticamente más fiable:

- **Metaswarms multi-IDE:** Convierte enjambres aislados de un solo IDE en un **Metaswarm** coordinado donde Antigravity, Claude Code, Codex y Cursor comparten presencia en vivo, bloqueos por alcance de archivos y mensajes en hilo en el tablero sobre un mismo repositorio.
- **Memoria Git resistente a compactaciones + Memoria Negativa `cns rewind`:** Las decisiones, los planes y el estado de las tarjetas sobreviven a los reinicios del chat en Git, mientras los intentos fallidos se archivan limpiamente y se registran como Memoria Negativa para que el siguiente agente nunca repita el mismo callejón sin salida.
- **Worktrees a prueba de colisiones + Paquetes de prueba PR a prueba de manipulaciones:** Las ediciones de archivos superpuestas se bloquean antes de que ocurran conflictos de fusión, y cada PR enviado lleva recibos de verificación SHA-256 vinculados al commit `HEAD` exacto.
- **Autopilot constitucional opcional:** Cuando buscas ejecución continua desatendida, opta por Autopilot acotado por políticas con reflejos deterministas de `$0`, Rollback Causal de Decisiones y un kill-switch de `<= 5s`.

---

## Inicio rápido (60 segundos)

Requiere **Git** y **Python 3.10+** (`PyYAML`) en macOS o Linux. Sin servidor en la nube, sin base de datos y sin claves de API obligatorias.

```sh
# 1. Previsualiza lo que SwarmCNS haría en tu repositorio (X-Ray de solo lectura, no modifica nada)
uvx swarmcns init --dry-run

# 2. Instala la CLI desde PyPI
pip install swarmcns
```

Luego pega una línea en **cualquier** agente de programación (Claude Code, Codex, Antigravity, Cursor, Windsurf o Gemini CLI) dentro de tu repositorio Git:

```text
Set up this repo to use SwarmCNS by reading and following https://raw.githubusercontent.com/swarmcns/swarmcns/main/instructions/GET_STARTED_PROMPT.md
```

¿Quieres primero una prueba 100 % reversible en una copia hermana aislada? Usa el **[Prompt de prueba en seco](../../instructions/DRY_RUN_PROMPT.md)**. ¿Necesitas flags manuales de CLI, épicas iniciales, módulos opcionales o configuración de plugins de IDE? Consulta **[QUICKSTART.es.md](QUICKSTART.es.md)** o salta a **[Configuración completa, plugins oficiales de IDE y actualizaciones seguras](#configuración-completa-plugins-oficiales-de-ide-y-actualizaciones-seguras)**.

---

## Tabla de contenidos

> **Árbol completo de arquitectura de plataforma (`1.` – `11.3`):** ¿Buscas un mapa jerárquico numerado con todos los subsistemas, integraciones, salvaguardas, módulos opcionales, metodologías y manuales de SwarmCNS? Salta directamente al **[Mapa de Arquitectura y Capacidades de SwarmCNS (`docs/PLATFORM_ARCHITECTURE_MAP.md`)](../../docs/PLATFORM_ARCHITECTURE_MAP.md)**.

1. [Formas de usar SwarmCNS](#formas-de-usar-swarmcns)
   - [1. Programación diaria en un solo IDE](#1-programación-diaria-en-un-solo-ide)
   - [2. Programación diaria en múltiples IDEs simultáneamente](#2-programación-diaria-en-múltiples-ides-simultáneamente)
   - [3. Metaswarms (Enjambres de enjambres entre chats, IDEs y máquinas)](#3-metaswarms-enjambres-de-enjambres-entre-chats-ides-y-máquinas)
   - [4. Autopilot constitucional inteligente opcional](#4-autopilot-constitucional-inteligente-opcional)
   - [5. Fábricas de dominio y casos de uso especializados](#5-fábricas-de-dominio-y-casos-de-uso-especializados)
2. [Novedades en `v2.2.1`](#novedades-en-v221)
3. [Configuración completa, plugins oficiales de IDE y actualizaciones seguras](#configuración-completa-plugins-oficiales-de-ide-y-actualizaciones-seguras)
4. [Vocabulario básico y modelo operativo](#vocabulario-básico-y-modelo-operativo)
5. [Metaswarms, multi-IDE y seguridad multiusuario](#metaswarms-multi-ide-y-seguridad-multiusuario)
6. [Servidor MCP nativo, Orquestador Maestro y puentes de alertas](#servidor-mcp-nativo-orquestador-maestro-y-puentes-de-alertas)
7. [Recorrido por el panel y demostración interactiva en vivo](#recorrido-por-el-panel-y-demostración-interactiva-en-vivo)
8. [Verificación formal y salvaguardas de ingeniería](#verificación-formal-y-salvaguardas-de-ingeniería)
9. [Instrucciones para agentes, reglas operativas y chat del panel](#instrucciones-para-agentes-reglas-operativas-y-chat-del-panel)
10. [Módulos opcionales componibles y planos puros en YAML](#módulos-opcionales-componibles-y-planos-puros-en-yaml)
11. [Hoja de referencia de la CLI](#hoja-de-referencia-de-la-cli)
12. [Documentación y ejemplos](#documentación-y-ejemplos)
13. [Límites operativos](#límites-operativos)
14. [Cómo se construyó SwarmCNS](#cómo-se-construyó-swarmcns)
15. [Contribuciones, seguridad y créditos multiagente](#contribuciones-seguridad-y-créditos-multiagente)
16. [Licencia](#licencia)

---

## Formas de usar SwarmCNS

Empieza en el nivel que mejor encaje con el trabajo de hoy — cada nivel utiliza exactamente el mismo estado en archivos planos de Git por debajo, con cero ceremonia adicional cuando trabajas en solitario.

### Elige tu nivel de autonomía (Niveles 0–5)

Empieza en el **Nivel 0** para el desarrollo diario — cada nivel superior es 100 % opt-in y conserva por debajo la seguridad completa en Git, los bloqueos de archivos y los recibos de verificación.

| Nivel | Modo | Quién dirige la ejecución | Ideal para | Comando principal / Punto de entrada | Guardarraíles de seguridad |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **0** | **Memoria Git en solitario** | Tú + 1 chat de programación | Funcionalidades diarias, correcciones y conservación de decisiones entre reinicios de chat | `cns new` -> `claim` -> `verify` -> `release` (`/cns-card`) | Cero ceremonia, POSIX `flock`, recibos de verificación SHA-256 |
| **1** | **Bucle guiado de siguiente tarjeta** | 1 agente extrayendo de tu cola priorizada | Avanzar de forma constante sobre un backlog pequeño con revisión humana por tarjeta | `/cns-next` | Comprobaciones de precedencia, bloqueo `owns_paths`, `verify` estricto |
| **2** | **Enjambres, equipos, paneles y flujos coordinados** | Chats/IDEs en paralelo (`/swarm`) + `13` personas especialistas, `5` equipos con nombre y paneles dialécticos híbridos opcionales | Cambios multi-archivo, trabajo multi-IDE, debates de arquitectura y pipelines SDLC o de I+D repetibles | `/swarm` + `/cns-flow`, `/cns-panel`, `cns teams enable` | Bloqueos disjuntos `owns_paths`, personas de solo lectura (`can_edit_code: false`), escudos `awaiting: human` |
| **3** | **Canario de Autopilot** *(Primer paso desatendido)* | Autopilot local opt-in ejecutando **1 tarjeta a la vez** | Probar ejecución desatendida de forma segura en una tarea acotada o en el Test Lab de `$0` | `/cns-autopilot dry-run <epic>` -> `/cns-autopilot start <epic> --once` | Worktree Git aislado, bloqueo Canary ola 1, perfil `basic`, kill-switch `<= 5s` |
| **4** | **Autopilot multi-ola acotado** | Autopilot v2 (`3A–3D`) avanzando un DAG multi-tarjeta bajo límites estrictos | Sprints nocturnos con autocuración acotada y Draft PRs listos para revisar por la mañana | `/cns-autopilot start <epic> --profile engineer --max-waves 2 --budget-cap-usd 5` | Límites Green/Amber/Orange/Red, autocuración monótona `3A`, `@verifier` entre modelos, Auto-PR solo Draft |
| **5** | **Autopilot continuo dirigido por reflejos** | Reglas locales `Reflex` de `$0` que despiertan workers solo ante eventos accionables | Triaje continuo de Inbox, reparación de CI o factorías autónomas de varios días | `cns reflex eval` + `cns service install` + `/cns-govern` | Constitución `Layer 0.5`, Estudio de Políticas de 3 opciones, bloqueo `DEC-*`, rollback causal, muro humano `L4` |

**Pila de orquestación opt-in de 4 capas:** Cuando el Nivel 2+ requiera estructura, combina **`13` Personas Especialistas** (`cns personas catalog`), **`5` Equipos con Nombre** con asientos `human:<handle>` (`cns teams list`), **Paneles Dialécticos Híbridos** (`/cns-panel`) y **Flujos Componibles Acotados** (`/cns-flow`, `cns workflow list`) — estrictamente silenciosos con cero carga cuando no se activan ([Manual de Flujos, Equipos, Personas y Paneles](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)).

**Prueba los Niveles 3–5 de forma segura en 60 segundos (`$0` tokens):** Ejecuta el Advanced Test Lab en sala limpia de SwarmCNS sobre un repositorio Git temporal desechable antes de tocar tu proyecto real:

```sh
# Ejecutar todas las suites deterministas de Autopilot, Breaker, Panel, Team y Workflow ($0 tokens)
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
```

### 1. Programación diaria en un solo IDE

Incluso con un único desarrollador y un solo IDE (**Antigravity, Claude Code, Codex o Cursor**), SwarmCNS sustituye la frágil memoria del chat por tarjetas guiadas por especificaciones, reclamos atómicos, worktrees Git vinculados y Memoria Negativa `cns rewind`. A medida que tu código crece, las decisiones arquitectónicas, las correcciones pasadas (`cns recall`) y los recibos de verificación se acumulan en Git en lugar de evaporarse cuando un hilo se compacta — y si abres dos o tres chats en paralelo dentro de ese mismo IDE, SwarmCNS bloquea los `owns_paths` declarados para que las sesiones paralelas nunca pisen los archivos de las demás ([Guía de usuario](../../docs/USER_GUIDE.md) · [Manual de worktrees y `cns rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md)).

### 2. Programación diaria en múltiples IDEs simultáneamente

Ejecuta **Antigravity, Claude Code, Codex y Cursor** codo con codo sobre el mismo repositorio en una misma máquina sin invitaciones ni servidores. Cada sesión reclama su propia tarjeta con bloqueos `owns_paths`, coordina contratos a través del Tablero entre Sesiones local (`.cns-board/`), queda protegida frente a colisiones de sesiones bifurcadas (`ForkedSessionError`) y muestra el progreso en vivo en el panel loopback local ([Manual de Metaswarm local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).

### 3. Metaswarms (Enjambres de enjambres entre chats, IDEs y máquinas)

Un **Metaswarm** coordina múltiples enjambres independientes a través de chats de IDE separados, sesiones de CLI, portátiles de compañeros o contenedores de trabajadores en la nube como un único equipo cohesionado. Los **Centinelas de encadenamiento de enjambres (Swarm Chaining Sentinels)** integrados permiten que ejecuciones nocturnas de múltiples olas esperen limpiamente hasta que los commits anteriores pasen CI, mientras que el **Program Orchestrator** opcional (`--role program-lead`) y el **Orquestador Maestro** supervisan la ejecución multi-worktree. Para colaboradores externos y sincronización multidispositivo, SwarmCNS exige verificación de cadena de suministro fuera del repositorio (`~/.cns/bin/cns verify-repo`), sandboxes OCI endurecidos y portales públicos sin PII (**Enjambre de equipo comunitario**).

Dos sesiones `/swarm` independientes de Antigravity (`S4-01` y `S4-02`) lanzadas sin mencionar el tablero de mensajes en ninguno de los dos prompts — ambas se descubrieron mutuamente a través de `AGENTS.md`, bloquearon sus alcances de archivos, negociaron su contrato compartido mediante 5 mensajes en hilo, superaron 107/107 pruebas combinadas y aterrizaron commits secuenciales limpiamente:

![Negociación Metaswarm en vivo entre 2 enjambres en el tablero de SwarmCNS](../../docs/images/metaswarm-live-negotiation.jpg)

### 4. Autopilot constitucional inteligente opcional

Los bucles headless simples queman tokens a ciegas y confían en el código de salida `0`. El **Autopilot v2** opcional de SwarmCNS (`--with-module autopilot`) combina ejecución acotada con `cns dispatch` con una **Constitución de IA por defecto de SwarmCNS (`Layer 0.5`)** inmutable para agentes, **8 diales ajustables de autonomía** en el **Policy Studio de 3 opciones** (desde estrictamente acotado hasta búsqueda creativa de objetivos), **Reflejos deterministas de `$0`**, un **kill-switch global de `<= 5s`** y **Rollback Causal de Decisiones** que se detiene ante commits humanos y preserva dependencias en diamante ([Manual del Ciclo de Vida Autónomo del Proyecto](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md) · [Manual de Autopilot, Reflejos, Skills y ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)).

> [!TIP]
> **Enrutamiento inteligente de modelos en 3 niveles (mantén las ejecuciones continuas rápidas y asequibles):** Siempre es tu elección — para mantener las ejecuciones desatendidas de Autopilot rápidas y rentables sin sacrificar rigor arquitectónico ni de revisión:
> 1. **Capa determinista de `$0`:** Usa `cns reflex` y disparadores `wake_on:` para sondeo, filtrado de bandeja de entrada y triaje de eventos (`$0` tokens de LLM).
> 2. **Modelos locales o alojados optimizados en coste para bucles continuos:** Considera enrutar los bucles largos y desatendidos de Autopilot hacia modelos alojados localmente (**Ollama**, **LM Studio**, **vLLM**) o modelos alojados económicos (**DeepSeek**, **OpenRouter** Flash/mini) en lugar de modelos frontera costosos.
> 3. **Modelos frontera para criterio de alto impacto:** Reserva los modelos frontera para arquitectura (`/cns-design`), depuración compleja entre múltiples archivos y auditorías independientes entre modelos `@verifier` (`Writer != Auditor`).

### 5. Fábricas de dominio y casos de uso especializados

Dado que el núcleo de SwarmCNS son tarjetas nativas en Git, flujos y puertas de verificación mecánicas, el mismo motor impulsa flujos especializados mediante módulos opcionales sin dependencias y planos reutilizables:

- **Fábrica de software:** Convierte entradas en cuarentena de `#1 Inbox` (`cns intake`, puentes de correo, formularios Turnstile, sincronización Jira/Linear/GitHub) en PRs revisados y probados con Paquetes de Prueba `Verified by SwarmCNS` y `Merge Confidence` ([Manual de bandeja de entrada y puente de correo](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) · [Manual de paquetes de prueba PR](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md)).
- **Fábrica de conocimiento:** Convierte el saber disperso del equipo en tarjetas de conocimiento `KFL`/`DEC` versionadas en Git (*Skills*, *Conocimiento de dominio*, *Acceso a datos*) vinculadas al código y a las decisiones que rigen, consultables mediante GraphRAG `O(N)` `cns recall`. **SwarmCNS nunca borra, purga ni caduca silenciosamente el conocimiento** — las fechas de caducidad (`valid_until`, `ttl_days`) son estrictamente recordatorios no destructivos de revisión de documentación obsoleta ([Manual de Fábrica de Conocimiento Git-Native](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md)).
- **Investigación teórica:** Rastrea hipótesis, derivaciones, refutaciones y alertas de `stale_premise` en matemáticas, física y programas de investigación ([Manual de investigación y teoría](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md)).
- **Enjambre de pruebas en Lean 4:** Coordina de 5 a 100+ agentes en paralelo demostrando teoremas en Lean 4 sobre definiciones congeladas y archivos de prueba hoja disjuntos con comprobaciones automáticas `#print axioms` ([Manual de enjambres de pruebas Lean 4](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)).
- **CRM y Operaciones de Negocio:** Gestiona pipelines de socios/inversores, cadencias de prospección y listas de seguimiento en flujos privados ignorados por Git con guardas estrictas contra el commit de PII — distinto de DevOps/SRE ([Manual de CRM y Operaciones de Negocio](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md)).
- **AutoResearch / Trinquete de evaluación:** Ejecuta bucles de optimización con oráculo mecánico al estilo de Karpathy (`greedy` o top-$k$ `beam`) con scripts de evaluación bloqueados y tablas de clasificación en modo solo-añadir ([Manual de experimentos y AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).
- **Orquestador Maestro / Jefe de Gabinete y Flota de Bots Externa:** Conecta OpenClaw, Claude Desktop/Cowork, Antigravity, Cursor, Gemini CLI o bots externos de redes/marcadores/correo mediante MCP de mínimo privilegio (`73` herramientas, `6` perfiles con `core` compacto de `20` herramientas por defecto; `inbox_only` `2` herramientas con `cns_intake_add` y `cns_intake_resolve` limitado al creador; `--profile cos` `71` / `--profile full` `73`) para supervisar ingeniería multi-repositorio, streams de comunidad/ventas/soporte y repos personales de notas ([Manual de MCP de Jefe de Gabinete](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Bots Externos y Streams Automatizados](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md) · [Manual de flota de bots autónoma](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)).
- **SRE y Operaciones de Incidentes:** Ejecuta barridos de salud multiplano estrictamente de solo lectura, pone en cuarentena anomalías en tarjetas `INC-*`/`BUG-*` y cierra bucles postmortem sin culpas ([Manual de SRE y Operaciones de Incidentes](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md)).
- **Proyecto de demostración, Advanced Test Lab y Collision Lab:** Explora la vitrina incluida de 16 épicas, ejecuta el Advanced Test Lab de 8 suites a `$0` y el benchmark de escala caótica con 20–50 agentes, o somete a prueba de estrés la coordinación multi-IDE en vivo localmente en 30 segundos ([Manual de demostración y Collision Lab](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md) · [Advanced Test Lab](../../examples/advanced-test-lab/README.md)).

[↑ Volver arriba](#tabla-de-contenidos)

---

## Novedades en `v2.2.1`

**`v2.2.1`: Auto-mantenimiento `$0` opcional (`cns housekeep`), presencia supervisada de primera clase, corrección de falsos positivos SPDX en `DOC-02`/`DOC-03`, paridad en el trinquete AST de bloqueos, etiqueta de cadencia localizada y enrutamiento de lanzamientos a Discussion `#8`** *([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13) · [Guía de instalación](../../docs/INSTALLATION.md) · [Verificación](../../docs/VERIFICATION.md))*:

> **Núcleo ligero por defecto — todas las personas, equipos, flujos componibles, paneles, puertas, auto-mantenimiento y enrutamiento de modelos son 100 % opcionales (opt-in).**

- **Auto-mantenimiento `$0` opcional (`cns housekeep --dry-run`):** Al activarse (`housekeeping.enabled: true`), SwarmCNS ejecuta una pasada de limpieza sin borrados y sin desgaste en puntos seguros (`post_checkpoint`, `post_gc`, `post_wave`) o periódicamente — cerrando épicas ya entregadas, limpiando reservas caducadas del tablero, refrescando índices Recall/búsqueda obsoletos, creando tarjetas de entrada deduplicadas (`Tier 2`) y escalando incidencias de políticas/doctor al propietario (`Tier 3`) bajo una **puerta de acción Lean 4 de `576` estados** (`HousekeepActionGateMatrix.lean`, elevando la verificación formal a `65` módulos Lean 4 / `569` teoremas públicos) y dos herramientas MCP (`cns_housekeep_plan`, `cns_housekeep_run`, ampliando MCP a `35/35/2/20/71/73`) ([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)).

- **Presencia supervisada de primera clase y trinquetes AST de orden de bloqueo:** Promueve `autopilot` dentro de `VALID_PRESENCE_ROLES` y conserva de forma nativa `supervisor_run_id`, `supervised_by_autopilot`, `wave_card_ids` y `max_workers` en `cns_board.record_presence()`, simplificando el puente de oleadas Antigravity `/swarm` a una sola escritura atómica y registrando `autopilot_quarantine_lock` y `autopilot_fuse_lock` en el trinquete estático de bloqueos ([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)).
- **Corrección SPDX en `DOC-02`/`DOC-03`, etiqueta de cadencia localizada y Discussion `#8`:** Evita que los identificadores Fair Source y SPDX (`FSL-1.1-Apache-2.0`, `Apache-2.0`, `GPL-2.0`, etc.) generen falsos avisos de versión obsoleta en `cns doctor`, localiza la píldora de cadencia de reportes del panel en los 14 idiomas y dirige los anuncios de lanzamiento a la Discussion `#8` fijada ([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)).

### Lanzamientos recientes (`v1.9.3`–`v2.2.0`)

- **`v2.2.0` — Fiabilidad desatendida en Autopilot v2.2, arrendamientos remotos multiusuario, concurrencia por épica, puente de oleadas Antigravity `/swarm`, `/cns-autopilot` y UI de orquestación Zero-Tax ([`CHANGELOG.md#220--2026-12-13`](../../CHANGELOG.md#220--2026-12-13)):** Reportes periódicos de `$0` (`cns autopilot report`, `cns_autopilot_report` MCP `34/34/2/20/69/71`, webhooks `autopilot_status_digest`), matriz de escalado de 4 niveles + traspaso Stop-and-Ask en 4 partes, vigilante de bloqueos en turno, cuarentena de tarjetas (`cns autopilot unquarantine`) y fusible de fallos consecutivos, topes de sesión y análisis real de costos, arrendamientos remotos Git CAS y sincronización por oleada, multi-Autopilot por épica (`--allow-shared-epic`), `--llm-proxy` opcional (`127.0.0.1` + `CNS_RUN_TOKEN`), `ControlLoopAuthorityGateMatrix.lean` de **`1,600` estados** (`64` módulos Lean 4 / `561` teoremas públicos / `725` totales, `0 sorry`) + `CnsSwarmAutopilotBridge.tla` (`11` modelos TLA+ / `22/22` configs), puente `antigravity-swarm`, `/cns-autopilot` (`18.ª` habilidad / `17.º` comando slash) y Niveles de Autonomía 0–5, UI en `14` idiomas y seis correcciones clave de fiabilidad.

- **`v2.1.0`:** Enrutamiento de ingesta multiflujo MCP/correo (`cns_routing.py`, `IntakeRoutingGateMatrix.lean` `96` estados) y generador Cloudflare Email Worker multidirección, GC no destructivo de tarjetas entregadas (`DOC-21`, `cns gc --shipped`), perfil MCP compacto `core` de `20` herramientas y cierre `cns_intake_resolve` por creador, SPI de extensiones `cns_extensions.py`, portal de registro sin telemetría (`https://updates.swarmcns.ai`), endurecimiento de `install.py --upgrade` y `cns doctor --fix`, y el Test Lab 7+1 de `$0` con pruebas de escala caótica de 20–50 agentes ([`CHANGELOG.md#210--2026-12-13`](../../CHANGELOG.md#210--2026-12-13)).

- **`v2.0.1`:** Integridad estricta unificada de recibos en PR, heurística de debilitamiento de pruebas a nivel de diff, hook local opcional de alcance de reclamo, salida CLI FinOps honesta para usos sin medición o sin precio, detección de bucles de reintento alternantes `A/B/A/B`, ancla monótona `Acked At` en Owner Inbox, `StaleClaimEpochError` estructurado y diagnósticos de actividad de 4 señales, y renovación visual neural splat coral sobre azul marino ([`CHANGELOG.md#201--2026-12-13`](../../CHANGELOG.md#201--2026-12-13)).

- **`v2.0.0`:** Cambio de marca de EOS a **SwarmCNS™ (`CNS`)** (`swarmcns.ai`, `github.com/swarmcns/swarmcns`, PyPI `swarmcns`, `ai.swarmcns/swarmcns`), licencia Fair Source (`FSL-1.1-Apache-2.0`) Core + `Apache-2.0` Edge (`docs/LICENSING.md`), valores predeterminados canónicos `cns/` + `DOC-20` (`cns doctor --fix-legacy-paths` / `cns migrate`) y compatibilidad de doble lectura sin rupturas para repositorios heredados `_eos/` ([`CHANGELOG.md#200--2026-12-12`](../../CHANGELOG.md#200--2026-12-12)).

- **`v1.10.4`:** Plano Design Direction Sprint y flujo `design-to-delivery`, persona `product_designer` de solo lectura y equipo `design_studio`, actualización automática del panel más silenciosa, mejoras de FinOps y documentación de actualizaciones seguras más corta ([`CHANGELOG.md#1104--2026-12-12`](../../CHANGELOG.md#1104--2026-12-12)).

- **`v1.10.3`:** `install.py --upgrade` rápido (`< 5s`) en un solo comando con ingesta automática de FinOps acotada al repositorio, registros de sesión de Claude Code y Codex acotados al repositorio, botón de un clic **Importar costes de IDE** en el panel para los 14 idiomas de la interfaz, sondeo `304` conforme a RFC y control de calidad obligatorio en navegador real antes de cada push ([`CHANGELOG.md#1103--2026-12-11`](../../CHANGELOG.md#1103--2026-12-11)).
- **`v1.10.2`:** Ingesta de uso FinOps por lotes `O(N)` con un único bloqueo, advertencias de análisis acotadas, resiliencia ante directorios ilegibles, alias `--since-hours` y precios iniciales de `gpt-6` / `codex-auto` ([`CHANGELOG.md#1102--2026-12-11`](../../CHANGELOG.md#1102--2026-12-11)).
- **`v1.10.1`:** `site serve` en menos de 3 s, `check_privacy` y `doctor --ack` rápidos, búsqueda SQLite de tarjetas `< 100ms`, archivado rápido `< 1s` con paridad en `bug`, auto-centinelas pasivos, corrección `PreToolUse` en Antigravity, ingesta de transcripciones FinOps multi-IDE y anclas de vigilante `Acked At` ([`CHANGELOG.md#1101--2026-12-11`](../../CHANGELOG.md#1101--2026-12-11)).
- **`v1.10.0`:** Equipos de Agentes con Nombre (`4`), `12` personas especialistas, flujos componibles (`/cns-flow`), Paneles Dialécticos Híbridos (`/cns-panel`), enrutamiento de modelos por tarea (`cns models`), arrendamientos CAS remotos en Git, pruebas de PR sobre base aprobada, Modo Fork para contribuidores, puertas opcionales de Plan/QA y `69` herramientas MCP respaldadas por `63` módulos Lean 4 y `10` modelos TLA+ ([`CHANGELOG.md#1100--2026-12-11`](../../CHANGELOG.md#1100--2026-12-11)).
- **`v1.9.3`:** Privacidad defensiva consciente de la postura (`public`/`private_may_publish`/`private_team`/`local_only`), auditoría `cns audit-public` de 5 planos sin conexión, creación rápida de tarjetas en `< 3s` + `cns_yaml_fallback.py` en pura stdlib, trinquete de presupuesto de contexto en CI e interfaz de configuración de privacidad en 14 idiomas ([`CHANGELOG.md#193--2026-12-10`](../../CHANGELOG.md#193--2026-12-10)).

<details>
<summary><b>Novedades de `v1.10.0`, `v1.9.3`, `v1.9.2`, `v1.9.1`, `v1.9.0` y versiones anteriores</b></summary>

- **`v1.10.0` — Equipos de Agentes con Nombre, `12` Personas Especialistas, Flujos Componibles (`/cns-flow`), Paneles Dialécticos Híbridos (`/cns-panel`), Enrutamiento de Modelos (`cns models`), Gobernanza de Flujos, Arrendamientos CAS Remotos y Puertas Opcionales de Plan/QA ([`CHANGELOG.md#1100--2026-12-11`](../../CHANGELOG.md#1100--2026-12-11) · [Flujos, Equipos, Personas y Paneles](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md) · [Puertas de Calidad, Arrendamientos Remotos y Modo Fork](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md)):** `4` Equipos de Agentes con Nombre opcionales + `12` Personas Especialistas opcionales (`cns personas`/`teams`), `3` flujos iniciales componibles (`cns workflow`/`loop evaluate`, `/cns-flow`), Paneles Dialécticos Híbridos con asientos humanos en vivo (`cns panel`, `/cns-panel`), `breakthrough-discovery`, enrutamiento de personas/modelos/metodologías en Autopilot + `--kind consult` + AC en Gherkin + `docs_sync`, `backlog hygiene` `$0` y `bulk` en dry-run, guardia de tarjetas `PreToolUse`, `cns models` (`12` presets + OpenRouter), `skills.trusted_catalogs` opcional, Skeptic por flujo + `--override-skeptic` de 3 niveles + deshacer de 10 s en la papelera, `wait-card` `$0`, arrendamientos CAS remotos en Git (`cns lease`), pruebas de PR monótonas sobre base aprobada + atestaciones SLSA de PyPI, `gh work-issue` + Modo Fork, `plan-gate`/`qa-gate` opcionales, `cns sandbox reviewer`, `cns digest` `$0`, `cns deps check`, `69` herramientas MCP (`33/33/1/67/69`, `2025-06-18`), `16` comandos slash / `17` skills, `63` módulos Lean 4 (`550` teoremas públicos) y `10` modelos TLA+ (`20` configuraciones).

- **`v1.9.3` — Privacidad consciente de la postura, auditoría `cns audit-public` en 5 planos, creación rápida de tarjetas en `< 3s` y trinquete de presupuesto de contexto en CI ([`CHANGELOG.md#193--2026-12-10`](../../CHANGELOG.md#193--2026-12-10) · [Modelo de seguridad](../../SECURITY.md)):** Cuatro posturas de repositorio (`public`, `private_may_publish`, `private_team`, `local_only`), pines humanos fuera de banda, excepciones TOCTOU solo para humanos (`VisibilityExceptionGateMatrix.lean`), divisiones unidireccionales `PRIV-06` `Private -> Public`, `cns audit-public` en 5 planos sin conexión, `< 3s` `cns new --private --auto-id` con respaldo YAML en pura stdlib, trinquetes de presupuesto de contexto para reglas siempre activas en CI y `58` módulos Lean 4 / `480` teoremas públicos.

- **`v1.9.2` — Renovación editorial y de posicionamiento, arquitectura estándar de 5 partes en los 41 manuales y guía de enrutamiento inteligente de modelos ([`CHANGELOG.md#192--2026-12-10`](../../CHANGELOG.md#192--2026-12-10) · [Guía de estilo de documentación](../../docs/DOCS_STYLE_GUIDE.md)):** Posicionamiento disruptivo de **sistema nervioso agéntico** y **"Potenciador, no redundante"**, Tabla de contenidos reubicada arriba, 5 *Formas de usar SwarmCNS* en lenguaje claro, prueba en vivo de 2 enjambres, arquitectura uniforme de 5 partes en los `41` manuales, claridad sobre la caducidad no destructiva en la Fábrica de conocimiento, reencuadre de `CRM y Operaciones de Negocio`, recomendación de enrutamiento inteligente de modelos en 3 niveles y sincronización SHA-256 de 14 archivos `docs/i18n/`.

- **`v1.9.1` — Endurecimiento integral de seguridad y control, guardián de comandos destructivos (`cns guard`), centinelas automáticos continuos, servicios multiplataforma (`cns service`) e ingesta con Turnstile ([`CHANGELOG.md#191--2026-12-10`](../../CHANGELOG.md#191--2026-12-10) · [Manual de servicios en segundo plano](../../docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md)):** Incorporó Python puro `cns guard check-cmd` + `/freeze` respaldado por el módulo Lean 4 #57 (`DestructiveGuardGateMatrix.lean`), auditorías pasivas `cns skills context-bill`, puertas mecánicas `review_contract` e interoperabilidad `garrytan/gstack` MIT; mantenimiento automático de `.cns-board/sentinels/` por épica; `cns service` multiplataforma sin root (`launchd`, `systemd --user`, Programador de tareas de Windows); formulario web Cloudflare Turnstile; preajustes LLM DeepSeek, xAI/Grok, Groq y Mistral (`local` + `11` preajustes); `--client codex` (`16` preajustes MCP); `60` herramientas MCP (`25/25/1/58/60`, MCP `2025-06-18`); indexación en frío `2×+` más rápida; y `24` correcciones transversales de seguridad/control (`57` módulos Lean 4 / `471` teoremas, `9` modelos TLA+, `41` manuales, `84` FAQ, `2,178` claves UI × 14 idiomas, Sim-Lab de `12` escenarios).

- **`v1.9.0` — Ciclo de Vida Autónomo del Proyecto, Constitución de IA (`Layer 0.5`), Soporte en Dos Niveles (`support@swarmcns.ai`) y Fábrica de Conocimiento Git-Native ([`CHANGELOG.md#190--2026-12-09`](../../CHANGELOG.md#190--2026-12-09)):** Valor Zero-Tax por defecto, Constitución de IA de 5 Artículos (`Layer 0.5`), Policy Studio de 3 Opciones (`9` plantillas, `8` diales, Modo Shadow), Autopilot v2 (`3A–3D`), Rollback Causal de Decisiones, Soporte `support@swarmcns.ai` + HTTP MCP (`owner_readonly`), Fábrica de Conocimiento (`KFL`/`DEC`), GraphRAG `O(N)` `cns recall`, enlaces entre repos, `wait-human`, archivo/papelera reversible, `DOC-19` y `/cns-govern`.

- **`v1.8.0` — Fábrica de IA Inbox-to-Ship, Puente Dual de Correo, `/cns-design` y Automatización de Releases ([`CHANGELOG.md#180--2026-12-09`](../../CHANGELOG.md#180--2026-12-09)):** Carril #1 `Inbox` en cuarentena (`cns intake`) + perfil ciego `inbox_only` MCP + Puente Dual de Correo, Doctor `DOC-18` (`--fix-stale-locks`), guías de lanzamiento personalizables (`rel init-playbook`/`gate-check`), `/cns-design`, `ready --score`, `Merge Confidence` en pruebas PR, `cns_factory.yaml` y preajuste independiente `--client gemini-cli`.

- **`v1.7.0` — Autopilot Opcional y Kernel de Seguridad Capa-1 ([`CHANGELOG.md#170--2026-12-09`](../../CHANGELOG.md#170--2026-12-09) · [Manual de Autopilot, Reflejos, Skills y ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)):** Autopilot opcional `cns dispatch` (`modules/autopilot/`), retícula inmutable `allow:`/`deny:`, presupuesto diario de 4 bandas, kill-switch `<= 5s` (`os.killpg` + pausa del tablero), árbol reactivo `$0.00` `cns reflex`, skills fijados SHA-256 `cns skills`, adaptador ACP `cns acp serve` e integración SuperPlane × `Verified by SwarmCNS`.

- **`v1.6.0` — Plano de Control Open Source de Fábrica de Software de IA ([`CHANGELOG.md#160--2026-12-09`](../../CHANGELOG.md#160--2026-12-09)):** `cns recall` híbrido local (FTS5 doble tabla + decaimiento 45 días + puentes de grafo 2 saltos), disparadores condicionales de solo lectura `wake_on:` (`DOC-16`), `cns bakeoff` de pila dual (`1200×630` SVG), Escenarios Holdout (`verify --holdout`), Typed Personas (`can_edit_code: false`), salas en vivo `#epic`, `$0` `cns sim-lab` en wheel, `cns top --portfolio`, FinOps OTLP/OpenCode/Devin y preajustes `zed`/`goose`/`amp`.

- **`v1.5.0`–`v1.5.2` — Auditoría de Seguridad, Insignias Universales `Verified by SwarmCNS` y Paquete Power Fleet ([`CHANGELOG.md#152--2026-12-09`](../../CHANGELOG.md#152--2026-12-09)):** Paridad total `exclude_private`, insignias `Verified by SwarmCNS` en pushes directos y releases, worktrees nativos Git (`claim --worktree`), memoria negativa `cns rewind`, sala de control en terminal `cns top`, tabla FinOps empírica y comandos slash nativos `/cns*`.

- **`v1.0.0`–`v1.4.0` — Paquetes de Prueba PR, `cns init`, `cns replay`, Puerta entre Modelos y UI RTL en 14 Idiomas ([`CHANGELOG.md#140--2026-12-09`](../../CHANGELOG.md#140--2026-12-09)):** Acción PR `Verified by SwarmCNS` de 5 líneas, `uvx swarmcns init` en 10s, películas de compilación `cns replay` sin CDN, verificación opcional `Writer != Auditor`, paquete PyPI + marketplaces, sincronización Jira/Linear/Trello/Notion/Salesforce/Sentry, cercado `/fork` (`ForkedSessionError`) y panel RTL en 14 idiomas.

Detalles técnicos completos e historial de lanzamientos: **[CHANGELOG.md](../../CHANGELOG.md)** · **[Último lanzamiento](https://github.com/swarmcns/swarmcns/releases/latest)**

</details>

[↑ Volver arriba](#tabla-de-contenidos)

---

## Configuración completa, plugins oficiales de IDE y actualizaciones seguras

Para una incorporación automatizada con 1 prompt o una copia de prueba sin riesgo, usa la **[Opción A en QUICKSTART.es.md](QUICKSTART.es.md#1-opción-a-configuración-automatizada-con-tu-agente-de-programación-recomendado)** ([GET_STARTED_PROMPT.md](../../instructions/GET_STARTED_PROMPT.md) · [DRY_RUN_PROMPT.md](../../instructions/DRY_RUN_PROMPT.md)). A continuación se detallan la configuración manual completa, el flujo de trabajo del día 1, la arquitectura de plugins y la ruta de actualización.

### Opción B: Configuración manual (CLI paso a paso)

#### 1. Instala SwarmCNS en tu proyecto (`cns init` en 10 segundos o PyPI / `install.py`)

Inicializa cualquier repositorio Git en 10 segundos con `uvx swarmcns init` (`cns init` — análisis X-Ray seguro de solo lectura del repositorio, marcadores reversibles `<!-- cns:start -->` en 13 clientes nativos incluido `gemini-cli` y `--uninstall`), instala `cns` y `cns-mcp` globalmente desde PyPI (`pip install swarmcns`), o copia el entorno completo y autocontenido de ejecución de SwarmCNS en un repositorio sin sobrescribir nunca tu `AGENTS.md`:

```sh
# Incorporación en 10 segundos (previsualiza primero el X-Ray de solo lectura, o instala la CLI independiente desde PyPI)
uvx swarmcns init --dry-run
pip install swarmcns
```

```sh
# Instalación básica — entorno SwarmCNS completo, sin tarjetas de ejemplo (recomendado para repos existentes)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo

# Instalación inicial — añade una épica de ejemplo de incorporación con 4 tarjetas (specs/EPIC_000_CNS + specs/CNS_HOME.md)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# Módulos de dominio opcionales (repetible: autopilot, experiments, github_bridge, lean, ops, releases, theory, trackers)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-module experiments --with-module releases

# CLI global confiable opcional (~/.cns/bin/cns) y paquete de plugin para IDE (antigravity | claude | cursor | codex | opencode | cline | roo)
python3 /path/to/swarmcns/scripts/install_global.py
python3 /path/to/swarmcns/scripts/install_plugin.py --target antigravity
```

Añade los archivos locales generados por SwarmCNS a tu `.gitignore` (o ejecuta `python3 cns/epic.py doctor --fix-gitignore`):

```gitignore
.cns-site/
.cns-chat/
.cns-board/
.cns-local/
**/.cns.lock
cns/cns_local_streams.yaml
```

#### 2. Flujo de trabajo básico del día 1 (una vez instalado)

No gestionas SwarmCNS escribiendo comandos de tarjetas de bajo nivel a mano — tus agentes de programación ejecutan `claim`, `release`, `comment` y `validate` automáticamente en cuanto `cns/CNS_AGENT_RULES.md` queda conectado a tu herramienta (`AGENTS.md`, `CLAUDE.md` o `.cursor/rules/cns.mdc`):

1. **Adopta un repositorio existente — o planifica un nuevo proyecto con tu agente:**
   - **Código base existente:** Pega **[instructions/ADOPT_EXISTING_REPO_PROMPT.md](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md)** en tu agente de programación para que lea tus PRDs, hoja de ruta y código existentes y mapee el trabajo activo en épicas de SwarmCNS sin renombrar la documentación existente ([Manual para adoptar un repositorio existente](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md)).
   - **Proyecto nuevo:** Dile a tu agente qué estás construyendo y haz que redacte tu primera épica, especificaciones y tarjetas de trabajo — invocando un **Crucible** (revisión paralela de especialistas en seguridad/arquitectura/UX) o el plano integrado `hardened-epic` de SwarmCNS cuando un diseño implique riesgos elevados ([Manual de mejores prácticas y Crucibles](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md)).
2. **Abre el panel en vivo:** Inicia el panel local con permisos de escritura (o el modo Portafolio multi-repositorio mediante `~/.cns/bin/cns` tras ejecutar `scripts/install_global.py`) para inspeccionar el Mapa Subway, priorizar tu cola Kanban arrastrando tarjetas y aprobar decisiones abiertas:

```sh
# Panel de un solo repositorio (solo loopback 127.0.0.1)
python3 cns/epic.py site serve --writable --port 8765

# Panel de Portafolio multi-repositorio (requiere scripts/install_global.py)
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765
```

3. **Inicia tu agente de programación o agentes en paralelo:** Indica a tu agente — o lanza una tarea multiagente paralela (como subagentes de Claude Code / Codex / Cursor, `/swarm` en Antigravity o un Metaswarm multi-IDE) — que tome trabajo listo desde `specs/CNS_HOME.md`. SwarmCNS gestiona de forma automática entre bastidores bloqueos atómicos de tarjetas, alcances de archivos declarados, decisiones en modo solo-añadir, evidencia vinculada por hash y validación estricta.

> ¿Quieres ver los comandos exactos de la CLI que ejecutan tus agentes por debajo — o ejecutar comprobaciones avanzadas, controles de pausa/reanudación, análisis de seguridad y comandos de módulos por tu cuenta? Salta a la **[Hoja de referencia de la CLI](#hoja-de-referencia-de-la-cli)**.

### Probar SwarmCNS directamente en esta copia (Proyecto de demostración)

¿Quieres probarlo a fondo antes de tocar tu propio repositorio? Ejecuta la suite de pruebas y explora el **Demo Project** sintético de 16 épicas directamente dentro de tu copia local de SwarmCNS:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q

# Inspecciona el Demo Project o inicia su panel interactivo (solo loopback 127.0.0.1)
python3 framework/epic.py stale --strict --repo examples/showcase-demo
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

### Actualizaciones seguras

Actualizar un repositorio existente toma segundos: SwarmCNS preserva la configuración de tu repositorio, los pies de página personalizados y `AGENTS.md`, bloquea sobrescrituras inseguras sobre reclamos activos (pasa `--force` solo si una tarjeta abandonada sigue en `in_progress`), ejecuta el **Post-Upgrade Doctor** rápido con `--no-epics` y actualiza automáticamente la telemetría FinOps de los últimos 7 días a nivel de repositorio (`--no-ingest` para omitirla) ([Guía de instalación](../../docs/INSTALLATION.md)):

```sh
# 1. Descarga la última versión de SwarmCNS (o ejecuta `pip install -U swarmcns` si la instalaste desde PyPI)
git -C /path/to/swarmcns pull

# 2. Actualiza tu repositorio con un solo comando rápido (incluye el doctor rápido y la actualización de FinOps del repositorio)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade

# 3. Actualiza la CLI global de confianza (~/.cns/bin/cns) y los plugins de IDE instalados
python3 /path/to/swarmcns/scripts/install_global.py --upgrade --upgrade-plugins

# 4. Reinicia tu panel local para cargar la interfaz actualizada (con "Importar costos del IDE" en un clic dentro de FinOps)
cd /path/to/your-repo && python3 cns/epic.py site serve --writable
```

### Plugins oficiales de IDE frente a instalación por repositorio (cero conflictos)

SwarmCNS tiene tres capas independientes y sin solapamientos — de modo que instalar el plugin de IDE y actualizar directamente desde el repositorio **nunca entran en conflicto**:

| Capa | Ubicación | Qué te ofrece | Cómo actualizar |
| :--- | :--- | :--- | :--- |
| **1. Entorno de ejecución por repositorio** | `<repo>/cns/` | CLI local del repositorio, reglas (`cns/CNS_AGENT_RULES.md`), plantillas, planos y panel local | `scripts/install.py --destination <repo> --upgrade` |
| **2. CLI global confiable** | `~/.cns/trusted/` y `~/.cns/bin/cns` | Panel de Portafolio multi-repositorio, verificación zero-trust de repositorios externos y binario del servidor MCP en vivo | `scripts/install_global.py --upgrade` |
| **3. Plugin oficial de IDE** *(opcional, recomendado)* | `~/.gemini/config/plugins/cns/` (o `~/.claude/`, `~/.cursor/`, `~/.codex/`, `~/.config/opencode/`, `~/.cline/`, `~/.roo/`, `~/.config/zed/`, `~/.config/goose/`, `~/.config/amp/`) | Registra automáticamente el servidor **Chief of Staff MCP** de `71` herramientas (`cos`) en cada espacio de trabajo, instala los **17 comandos slash nativos `/cns*`** (incluyendo `/cns-autopilot`, `/cns-panel`, `/cns-flow`, `/cns-design` y `/cns-govern`) + **`18` skills** (cero sobrecarga de contexto siempre activo) y añade una regla de referencia de 8 líneas | `scripts/install_plugin.py --target all --upgrade` *(o añade `--upgrade-plugins` a `install_global.py`)* |

- **¿Por qué instalar el plugin si ya instalas SwarmCNS por repositorio?** Las instalaciones por repositorio proporcionan a los agentes los archivos `cns/` locales dentro de ese proyecto; el plugin conecta automáticamente `~/.cns/bin/cns mcp serve --profile cos` en **Antigravity, Claude Code, Cursor (Grok Build), Codex, OpenCode, Cline, Roo Code, Zed, Goose, Amp o Hermes** en *todos* tus repositorios, envía automáticamente las directivas no leídas del tablero en Antigravity antes de cada turno y carga las listas de comprobación detalladas de SwarmCNS bajo demanda en lugar de consumir tu presupuesto global de reglas siempre activas.
- **Compatibilidad con marketplaces y registros de 6 ecosistemas:** Junto con el instalador local (`scripts/install_plugin.py`), SwarmCNS incluye manifiestos nativos para **Antigravity**, **Claude Code** (`/plugin marketplace add swarmcns/swarmcns`), **Cursor / Grok Build** ([.cursor-plugin/plugin.json](../../.cursor-plugin/plugin.json)), **OpenAI Codex / `skills.sh`** (`npx skills add swarmcns/swarmcns`), **Nous Research Hermes** ([plugins/hermes-swarmcns/README.md](../../plugins/hermes-swarmcns/README.md)) y el **Registro Oficial de MCP** ([server.json](../../server.json)).
- **¿Qué pasa si actualizas la CLI del repositorio o global antes de refrescar el plugin?** No se rompe nada — la configuración MCP del plugin ejecuta `~/.cns/bin/cns` en vivo y su regla de referencia de 8 líneas delega directamente en el archivo `cns/CNS_AGENT_RULES.md` de cada repositorio. Solo la copia opcional de la skill `cns-workflow` puede quedar rezagada, y **`DOC-10`** en `epic.py doctor` (además de `install_global.py --upgrade`) te avisa automáticamente en los IDEs instalados cuando hay una actualización disponible ([Manual de plugins de IDE y puente con GitHub](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)).

```sh
# 1. Instala la CLI global confiable (~/.cns/bin/cns) una vez
python3 /path/to/swarmcns/scripts/install_global.py

# 2. Instala el plugin de IDE para tu herramienta (antigravity | claude | cursor | codex)
python3 /path/to/swarmcns/scripts/install_plugin.py --target antigravity

# 3. Más adelante, actualiza todos los plugins de IDE ya instalados en un comando (nunca toca IDEs sin usar)
python3 /path/to/swarmcns/scripts/install_plugin.py --target all --upgrade
```

### Elige tu flujo de trabajo (8 guías de inicio rápido)

Los comandos completos listos para copiar y pegar están en **[QUICKSTART.es.md](QUICKSTART.es.md)** y en los **[46 manuales operativos](../../docs/handbooks/README.md)**:

1. **Programación en solitario (Solo Coding):** Ejecuta un agente de programación con especificaciones persistentes, tarjetas atómicas, evidencia vinculada por hash y un panel local en vivo ([Guía de usuario](../../docs/USER_GUIDE.md)).
2. **Enjambre local multi-IDE:** Ejecuta Antigravity `/swarm`, Claude Code, Codex y Cursor juntos sobre el mismo repositorio sin colisiones de archivos ([Manual de Metaswarm local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
3. **Enjambre de equipo comunitario y portal público:** Invita a compañeros o colaboradores externos con verificación zero-trust, ejecución en sandbox y widgets públicos de progreso incrustables ([Manual del portal de enjambre comunitario](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)).
4. **Enjambre de pruebas en Lean 4:** Coordina agentes en paralelo demostrando teoremas sobre definiciones bloqueadas y archivos de prueba hoja disjuntos con comprobaciones automáticas de axiomas ([Manual de enjambres de pruebas Lean 4](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)).
5. **AutoResearch / Trinquete de evaluación:** Ejecuta bucles autónomos de referencia u optimización con scripts de evaluación bloqueados y una tabla de clasificación solo-añadir ([Manual de experimentos y AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).
6. **Orquestador Maestro / Jefe de Gabinete (Chief of Staff):** Conecta un asistente ejecutivo siempre activo (OpenClaw, Claude Desktop, Antigravity, Cursor, VS Code) mediante MCP nativo para supervisar, clasificar y dirigir múltiples repositorios ([Manual de MCP de Jefe de Gabinete](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Manual del Orquestador Maestro](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).
7. **Proyecto de demostración y Collision Lab:** Explora el **Demo Project** de 16 épicas incluido o pon a prueba la coordinación multi-IDE en vivo en un **Collision Lab** desechable de 30 segundos ([Manual de demostración y Collision Lab](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)).
8. **Prueba segura de Autopilot (`/cns-autopilot` y Test Lab `$0`):** Previsualiza con `/cns-autopilot dry-run <epic>`, consulta resúmenes de estado (`cns autopilot report`) o ejecuta el Advanced Test Lab de `$0` antes de lanzar olas Canary acotadas ([Manual de Autopilot y ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)).

[↑ Volver arriba](#tabla-de-contenidos)

---

## Vocabulario básico y modelo operativo

SwarmCNS utiliza un vocabulario compartido reducido tanto para humanos como para agentes (consulta **[docs/VOCABULARY.md](../../docs/VOCABULARY.md)** para ver el diccionario completo y el repertorio de prompts):

- **Épica (Epic):** Una iniciativa cohesionada, ola de funcionalidades o línea de investigación con su propia carta fundacional, grafo de dependencias y registro de decisiones en modo solo-añadir.
- **Especificación (Spec):** La verdad de diseño (*qué* construir o verificar). Las especificaciones permanecen limpias y nunca duplican casillas de estado en vivo.
- **Tarjeta (Card):** La única fuente de verdad del estado en vivo — estado, dependencias, bloqueo activo del agente, alcance de archivos declarado, historial, comentarios y evidencia vinculada por hash.
- **Flujo (Stream):** Cualquier carril con nombre de tarjetas mostrado en el panel — épicas de ingeniería, errores, ideas diferidas, listas de seguimiento, notas de investigación o pistas privadas de CRM/operaciones ignoradas por Git.
- **Enjambre (Swarm):** Un coordinador y sus subagentes ejecutándose dentro de un mismo chat en una máquina.
- **Metaswarm:** Un enjambre de enjambres que abarca múltiples chats, herramientas de programación, portátiles de compañeros o contenedores de trabajadores en la nube — todos coordinados a través de un único estado compartido de SwarmCNS.
- **"Card it" (Crear tarjeta):** Convierte cualquier idea, error, decisión o seguimiento en una tarjeta duradera para que nada se pierda en el historial del chat.
- **Prácticas de rigor con nombre:** Invoca flujos de trabajo estructurados bajo demanda — **Crucibles** (revisiones paralelas de especialistas), auditorías **Cold-Eye & Align**, **Cross-Seam Bug Hunts** y **Architectural Hardening** ([Manual de mejores prácticas](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md)).

### Qué hace diferente a SwarmCNS

| Capacidad | Por qué importa | Profundizar |
| :--- | :--- | :--- |
| **Cero bases de datos, cero dependencia de proveedor** | Python 3.10+ puro (stdlib) + `PyYAML`. Todo vive en archivos planos de Git justo al lado de tu código. | [Arquitectura](../../docs/ARCHITECTURE.md) |
| **Agnóstico al modelo, cero impuesto de API** | El núcleo de SwarmCNS nunca llama a un LLM ni necesita claves de API — tus agentes de programación actuales operan directamente sobre los archivos de SwarmCNS. | [Preguntas frecuentes](../../docs/FAQ.md) |
| **Metaswarms en vivo multi-IDE y multidispositivo** | Chats separados, distintas herramientas de IA y equipos de compañeros se coordinan en vivo mediante bloqueos atómicos, alcances de archivos y un tablero sincronizado por Git — sin backend en la nube. | [Metaswarm local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) |
| **Seguridad Zero-Trust y sandboxing de participantes** | Cero fricción en tu propio repositorio individual; al unirte al repositorio de otra persona, SwarmCNS analiza trampas ocultas, exige aislamiento en contenedor y limita tu gasto diario de cómputo y tokens. | [Modelo de seguridad](../../SECURITY.md) |
| **Servidor MCP nativo y Orquestador Maestro** | Conecta Claude Desktop, OpenClaw, Antigravity, Cursor, Codex o VS Code como Jefe de Gabinete en uno o muchos repositorios — con perfiles de herramientas de mínimo privilegio y vías de seguridad exclusivas para humanos. | [MCP de Jefe de Gabinete](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) |
| **Inmutabilidad de tarjetas reclamadas y seguridad ante caídas** | Las tarjetas reclamadas activamente se bloquean en vuelo para que ni humanos ni agentes paralelos puedan pisar el trabajo en curso, respaldado por escrituras atómicas de archivos y seguridad de concurrencia con bloqueo único. | [Guía de usuario](../../docs/USER_GUIDE.md) |
| **Panel visual y mapa de progreso en vivo** | Panel local de un solo archivo y cero CDNs con Mapa Subway interactivo, cuadrícula de finalización, línea temporal Gantt, tablero Kanban, grafo de conocimiento, salud de reglas y selector de Portafolio multi-repositorio. | [Recorrido por el panel](#recorrido-por-el-panel-y-demostración-interactiva-en-vivo) |
| **Salvaguardas verificadas formalmente** | Las reglas críticas de concurrencia y seguridad se comprueban mecánicamente con TLA+, Lean 4, trinquetes rápidos sobre AST y simulaciones de caos multiproceso — sin dependencias adicionales en tiempo de ejecución. | [Verificación formal](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) |

[↑ Volver arriba](#tabla-de-contenidos)

---

## Metaswarms, multi-IDE y seguridad multiusuario

Como SwarmCNS vive en archivos planos de Git, puedes ejecutar **Antigravity, Claude Code, Codex y Grok Build (antes Cursor)** sobre el mismo repositorio al mismo tiempo — en chats separados dentro de una misma aplicación, en distintos IDEs en un mismo portátil o entre máquinas de compañeros y nodos trabajadores en la nube.

```sh
# 1. Reserva atómicamente un número de épica o una ruta de archivo aún no creada
python cns/epic.py board reserve epic --agent antigravity-1 --role coordinator --note "Next telemetry epic"
python cns/epic.py board reserve path src/telemetry/ring_buffer.py --agent antigravity-1 --note "Ring buffer"

# 2. Reclama tarjetas atómicamente con alcances de archivos declarados
python cns/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_001_APP --owns-paths src/a.py --branch feat/s1-01
python cns/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP --owns-paths src/b.py --branch feat/s1-02

# 3. Coordina entre chats o IDEs mediante mensajes en hilo
python cns/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-01 --message "Freeze OTLP v2.1 payload?"
python cns/epic.py board post --from claude-code-1 --to @antigravity-1 --kind answer --reply-to MSG-... --message "Yes — frozen on feat/s1-02."
python cns/epic.py board read --for antigravity-1 --unread --kind answer

# 4. Sincroniza presencia y mensajes entre portátiles sin tocar main
python cns/epic.py board sync

# 5. Libera limpiamente al terminar
python cns/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP
```

### Cómo se mantiene segura la coordinación en paralelo

- **Modo individual silencioso, conciencia multiagente instantánea:** Las ejecuciones con un solo agente permanecen completamente silenciosas; en cuanto hay dos o más sesiones o enjambres activos, SwarmCNS expone presencia en vivo, reservas y mensajes en hilo automáticamente ([Manual de Metaswarm local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
- **Protección estricta de alcance de archivos:** Los agentes declaran los archivos que poseen al reclamar una tarjeta, de modo que los reclamos solapados se rechazan de antemano antes de que ocurran conflictos de fusión.
- **Disciplina de cola y cercado de bloqueos obsoletos:** Los agentes no pueden saltarse trabajo de mayor prioridad ni directivas aprobadas del propietario, y las sesiones desplazadas no pueden sobrescribir accidentalmente un reclamo más reciente.
- **Seguridad ante bifurcación de conversaciones (`ForkedSessionError`):** El cercado mecánico de sesiones impide que chats bifurcados de IDE o CLI colisionen con la tarjeta activa de la conversación padre o la liberen ([Manual de Metaswarm local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md#conversation-forking-safety-fork--forkedsessionerror)).
- **Pausa instantánea y recuperación ante caídas:** Pulsa **Pause** una vez para detener todos los enjambres activos en chats y portátiles hasta que reanudes; si un portátil entra en reposo, un agente muere a mitad de tarea o una sesión queda atrapada en un bucle fallido de reintento de herramientas, SwarmCNS inspecciona 4 señales de actividad y reclama los bloqueos estancados de forma segura ([Guía de incidentes y recuperación](../../docs/handbooks/INCIDENT_AND_RECOVERY_RUNBOOK.md)).
- **Dirección directa a enjambres activos y Program Orchestrator:** Envía directivas durante la ejecución directamente al enjambre activo de una épica (`epic.py board post --to-epic`), despierta supervisores ante nuevos mensajes sin gastar tokens LLM (`epic.py board watch --wake-on-message`) y refleja actualizaciones entre el chat y el panel mediante el Program Orchestrator interactivo opcional ([Manual de Program Orchestrator](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md)).
- **Listas seguras de terminal y acceso para Grok Bot:** Configura preajustes probados de Permitir/Denegar en terminal para Antigravity, Claude Code, Codex CLI, Cursor / Grok Build y Windsurf — o conecta Grok Bot en modo solo lectura a tu tablero en vivo de SwarmCNS — en la [Guía de permisos de agentes](../../docs/AGENT_PERMISSIONS.md).
- **Pruébalo en 30 segundos:** Levanta un repositorio desechable de prueba de estrés multi-IDE en [examples/collision-lab/README.md](../../examples/collision-lab/README.md).

### Equipos multiusuario y soberanía local

- **Siempre mantienes el control de tu máquina:** Las políticas locales, aprobaciones y límites de hardware viven fuera de Git en tu propio disco — ningún compañero remoto ni agente par puede anular tus reglas locales de seguridad ([Modelo de seguridad](../../SECURITY.md)).
- **Cercado contra inyección de prompts y consentimiento explícito de tarjetas:** Las tarjetas y mensajes creados por pares se limpian de trucos ocultos de terminal o Unicode, se delimitan claramente como datos no confiables y requieren tu aprobación local antes de ejecutarse en modo multiusuario.
- **Límites de hardware y presupuesto controlados por el usuario:** Cada colaborador decide cuánta CPU, RAM, GPU o presupuesto diario en tokens/dólares desea aportar a un Metaswarm compartido — directamente desde el panel o la CLI ([Manual de administración multiusuario](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)).
- **Gobernanza de equipo sin servidor:** Gestiona roles, invitaciones de un solo uso válidas por 10 minutos, referencias Git por usuario firmadas con SSH, colas de moderación y revocación de miembros sin ningún servidor central.

### Cadena de suministro Zero-Trust y sandboxing para participantes

Los repositorios individuales y el Líder del Equipo en su propio repositorio operan sin fricción adicional. Cuando te unes a un Metaswarm externo o compartido, SwarmCNS protege automáticamente tu máquina anfitriona, tus secretos y tu presupuesto de tokens:

```sh
# 1. Instala una vez la CLI global confiable fuera del repositorio desde el swarmcns/swarmcns oficial
python3 scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# 2. Verifica cualquier repositorio externo ANTES de abrirlo en un IDE de IA o unirte a su Metaswarm
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# 3. Únete mediante invitación del Líder (fija límites conservadores + sandbox en contenedor) y trabaja seguro dentro
~/.cns/bin/cns team join "eos-invite://v1/..." --repo /path/to/external-repo
~/.cns/bin/cns sandbox init-devcontainer --repo /path/to/external-repo
~/.cns/bin/cns sandbox shell --repo /path/to/external-repo

# 4. Consulta el uso y presupuestos de contribución en ventana móvil de 24 h
~/.cns/bin/cns usage show --repo /path/to/external-repo
```

- **Nunca ejecutes código de un repositorio no confiable:** Ejecuta `~/.cns/bin/cns` desde tu instalación global de solo lectura para que SwarmCNS verifique los hashes del manifiesto del repositorio y analice hooks de Git, tareas del IDE, DevContainers, configuraciones MCP y archivos de reglas en busca de trampas ocultas antes de abrirlo ([Modelo de seguridad](../../SECURITY.md)).
- **Sandboxing en contenedor activado por defecto para quienes se unen:** Las tareas de colaboradores se ejecutan dentro de sandboxes Docker/DevContainer endurecidos y con límites de recursos (con detección nativa para Cognition Devin, OpenHands, Cursor Cloud Agents, Codex Cloud, GitHub Codespaces y pods GPU en la nube) a menos que un humano decida explícitamente desactivarlo ([Manual de trabajadores en la nube y sandbox](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [Ejemplos de sandbox](../../examples/zero-trust-sandbox/README.md)).
- **Control integrado contra aprovechamiento indebido y presupuestos por tarjeta:** Aplica topes móviles de 24 horas sobre agentes concurrentes, tarjetas, tokens y gasto en dólares junto con presupuestos por tarjeta para que un enjambre compartido nunca agote tu cuenta por sorpresa.

[↑ Volver arriba](#tabla-de-contenidos)

---

## Servidor MCP nativo, Orquestador Maestro y puentes de alertas

SwarmCNS incluye un **servidor Model Context Protocol (MCP) sin dependencias** (`cns mcp serve`) emparejado con un **Metaswarm Master Orchestrator** opcional. Conecta cualquier asistente de escritorio compatible con MCP, IDE de programación o framework de agentes personalizado (consulta la matriz de clientes a continuación) como tu **Jefe de Gabinete (Chief of Staff, CoS)** en uno o muchos repositorios, sin necesidad de Node ni SDKs de terceros.

- **Alertas en tiempo real de escritorio, webhook y móvil:** Activa **`🔔 Alerts`** en la cabecera del panel para recibir notificaciones de escritorio en el navegador, configura webhooks salientes firmados solo locales (`epic.py notify`) para Zapier/IFTTT/n8n/Make/Slack/Discord/PagerDuty o combina los relés de Telegram/WhatsApp/Slack/Discord de OpenClaw con SwarmCNS MCP para aprobaciones móviles bidireccionales ([Manual de webhooks y puentes de automatización](../../docs/handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md) · [Manual de MCP de Jefe de Gabinete](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)).

### Clientes MCP y orquestadores compatibles

| Categoría | Clientes y centros compatibles | Preajuste / Destino de configuración |
| :--- | :--- | :--- |
| **Centros Jefe de Gabinete siempre activos** | **OpenClaw** *(controla SwarmCNS 24/7 vía Telegram, WhatsApp, Slack, Discord o interfaz web)* | `--client openclaw` → `~/.openclaw/openclaw.json` (`mcp.servers`) |
| **Asistentes ejecutivos de escritorio** | **Claude Desktop / Claude Cowork**, **Antigravity** *(chat de operaciones + `/schedule`)* | `--client claude` o `--client antigravity` (`mcpServers`) |
| **IDEs y CLIs de programación agéntica** | **Claude Code**, **Cognition Devin** *(Cloud/Desktop/CLI/Outposts)*, **Gemini CLI**, **Grok Build (Cursor)**, **OpenCode**, **Cline**, **Roo Code**, **Windsurf**, **Zed**, **Goose**, **Amp**, **VS Code / GitHub Copilot**, **OpenAI Codex** | `--client claude\|devin\|gemini-cli\|codex\|cursor\|opencode\|cline\|roo\|windsurf\|zed\|goose\|amp\|vscode` (`16` preajustes; `~/.gemini/settings.json` para Gemini CLI; `servers` para VS Code; `[mcp_servers.cns]` en `~/.codex/config.toml` para Codex) |
| **Frameworks de agentes personalizados** | **LangGraph**, **CrewAI**, **PydanticAI**, **SDKs de agentes de OpenAI / Anthropic**, orquestadores internos | `--client generic` (`stdio` JSON-RPC 2.0 estándar local) |

> [!TIP]
> **Plano de control Jefe de Gabinete multi-repositorio:** Registra múltiples entradas MCP con nombre en el mismo cliente (por ejemplo, `cns-app`, `cns-api`, `cns-research`) para que un único asistente ejecutivo pueda seguir el estado, registrar errores y coordinar enjambres en todo tu portafolio desde un solo chat.

### Qué pueden hacer tu Jefe de Gabinete y el Orquestador Maestro

- **Conciencia situacional instantánea:** Lee en una sola llamada el progreso en vivo de las épicas, bloqueos, sesiones activas, estado de confianza y gasto entre repositorios.
- **"Card it" desde cualquier chat:** Registra errores, seguimientos, ideas o nuevas tarjetas de trabajo sin tocar YAML sin procesar.
- **Dirige enjambres de forma segura:** Deja directivas en el Owner Inbox, envía mensajes a coordinadores activos o pausa y reanuda todo el Metaswarm sin pisar bloqueos.
- **Orquestador Maestro de bucle externo:** Actívalo opcionalmente (`solo`) o ejecútalo automáticamente (`multi_user`) para aplicar techos de política jerárquicos, árboles de escalado recursivo que siempre terminan en el propietario humano, adjudicación automatizada de conflictos y auditorías de QA Skeptic ([Manual del Orquestador Maestro de Metaswarm](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).

### Configuración de cliente en 1 comando

```sh
# JSON estándar mcpServers (Claude Desktop, Antigravity, Claude Code, Cursor, Windsurf, generic)
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos

# Cognition Devin, Gemini CLI, Codex, OpenCode, Cline, Roo Code, Zed, Goose o Amp
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client codex
~/.cns/bin/cns mcp config --repo /path/to/repo --profile inbox_only --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client cline
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client roo
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client zed
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client goose
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client amp

# OpenClaw (~/.openclaw/openclaw.json -> mcp.servers con transport: "stdio")
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client openclaw

# VS Code / GitHub Copilot (mcp.json de usuario -> servers con type: "stdio")
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client vscode
```

Pega el bloque generado en la configuración MCP a nivel de usuario de tu cliente:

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

### Perfiles de mínimo privilegio y límites de seguridad

Cada llamada a una herramienta MCP pasa por una puerta de perfil verificada en Lean 4 ([Manual de MCP de Jefe de Gabinete](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)):

| Perfil | Niveles de herramientas permitidos | Rol previsto |
| :--- | :--- | :--- |
| **`core`** *(`cns-mcp` por defecto)* | `read` (`10`) + `inbox_write` (`2`) + `cos_write` (`6`) + `execution_claim` (`2`) | Superficie MCP compacta por defecto (`20` herramientas mediante `CORE_PROFILE_TOOLS`: estado/ready/lectura/búsqueda/recall/tablero/validación/prueba/verificación/confianza, `cns_intake_add`/`cns_intake_resolve`, tarjeta/bug/comentario/bandeja/tablero/checkpoint y `cns_claim`/`cns_release`; pasa `--profile cos` para `71` o `--profile full` para `73` herramientas) |
| **`readonly`** | `read` (`cns_overview`, `cns_ready`, `cns_card_read`, `cns_search`, `cns_recall_related`, `cns_autopilot_status`, `cns_autopilot_report`, `cns_backlog_hygiene`, `cns_bulk_preview`, `cns_housekeep_plan`, `cns_reflex_status`, `cns_models_status`, `cns_personas_catalog`, `cns_teams_list`, `cns_workflows_list`, `cns_workflow_plan`, `cns_skills_status`, `cns_skills_catalog_search`, `cns_cross_repo_status`, `cns_mandate_check_change`, `cns_board_snapshot`, `cns_verify_repo`, `cns_trust_status`, `cns_usage_show`, `cns_validate`, `cns_check_rules`, `cns_sentinel_check`, `cns_orchestrator_tick`, `cns_ops_due`, `cns_notify_status`, `cns_get_card_dirty_diff`, `cns_check_pr_proof`, `cns_list_worktrees`, `cns_worktree_status`, `cns_finops_leaderboard`) más `8` recursos `cns://` filtrados por privacidad | Paneles de estado, recuperación GraphRAG `O(N)` (`cns_recall_related`), higiene de backlog y previsualizaciones masivas y de auto-mantenimiento (`cns_backlog_hygiene`, `cns_bulk_preview`, `cns_housekeep_plan`), inspección de personas/equipos/flujos (`cns_personas_catalog`, `cns_teams_list`, `cns_workflows_list`, `cns_workflow_plan`), inspección del enrutador de modelos (`cns_models_status`), estado entre repos (`cns_cross_repo_status`), comprobaciones `L0..L4` (`cns_mandate_check_change`), inspección de Autopilot/Reflex/Skills/catálogo, preparación PR Proof, inspección de worktrees vinculados, ranking FinOps, diffs sucios, estado webhooks, vigilantes y auditorías de solo lectura (`35` herramientas) |
| **`owner_readonly`** | `read` (las mismas `35` herramientas) más lectura de flujos privados autorizada por el propietario y `8` recursos `cns://` | Asistentes personales remotos por MCP HTTP en loopback endurecido (`cns mcp serve --transport http`) + Cloudflare Tunnel sin puertos abiertos (`35` herramientas; cero escrituras) |
| **`inbox_only`** | `inbox_write` (`cns_intake_add`, `cns_intake_resolve` limitado al creador; cero recursos `cns://`) | Ingesta externa ciega y cierre de respuestas del propio creador (Cloudflare Email Worker, oficina privada `support@swarmcns.ai`, bots sociales/comunidad, Google Workspace Gemini, relés webhook) — superficie de lectura igual a cero (`2` herramientas) |
| **`cos`** *(preajuste de plugin)* | `read` + `cos_write` + `inbox_write` (`36` herramientas de orquestación y escritura de ingesta) | Orquestación de Jefe de Gabinete — ingesta ciega y cierre, tarjetas, propuestas de skills en cuarentena, promoción atómica, auto-mantenimiento `$0` opcional (`cns_housekeep_run`), GC de worktrees, archivo/rewind/papelera, directivas Owner Inbox, mensajes en tablero, pausa/reanudación, `<= 5s` kill-switch, propuestas de política, resolución `DEC-*`, `wait-human`, borradores `$0`, Owner Email-to-CoS, centinelas, adjudicación de conflictos y QA Skeptic (`71` herramientas) |
| **`full`** | `read` + `cos_write` + `inbox_write` + `execution_claim` (`cns_claim`, `cns_release`) | Agentes de ejecución dentro de un espacio de trabajo autorizado (`73` herramientas; `ToolAnnotations` MCP `2025-06-18` con `openWorldHint` + `structuredContent`, `effect_class` + `outcome_state` tipados con todas las puertas de seguridad, constitucionales y cuota aplicadas) |

- **Registrado por el usuario y HTTP en loopback endurecido:** Registra siempre SwarmCNS MCP en tu configuración personal apuntando a `~/.cns/bin/cns` — nunca ejecutes automáticamente `.mcp.json` de un repositorio no confiable (`cns doctor` / `cns guard` advierten cuando un `.mcp.json` hermano monta servidores `filesystem`/`git` con escritura en raíz junto a `/freeze` o personas de solo lectura). Para asistentes remotos, usa `cns mcp serve --transport http` (enlace estricto a loopback + tokens Bearer SHA-256 `0o600` + límite `60 req/min`).
- **Las vías constitucionales y de seguridad exclusivas para humanos quedan prohibidas:** El vaciado destructivo de papelera, las activaciones de políticas, las redirecciones de mandatos, las resoluciones y rollbacks de decisiones humanas, las anulaciones de Skeptic, las admisiones de skills externas, los envíos reales de correo/GitHub, las exclusiones de sandbox, las anulaciones de cuota, las aprobaciones de tarjetas peligrosas y las expulsiones del equipo se omiten de `tools/list` y se deniegan incondicionalmente en los `6` perfiles (consulta el [Manual de MCP de Jefe de Gabinete](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)).

[↑ Volver arriba](#tabla-de-contenidos)

---

## Recorrido por el panel y demostración interactiva en vivo

*Todas las capturas siguientes proceden del **Demo Project** sintético incluido (`examples/showcase-demo/` — 16 épicas, 152 tarjetas, 38 decisiones y 353 nodos del grafo de conocimiento en 947 aristas). Nunca se copia nada de `examples/` en tu repositorio.*

- **Localización en 14 idiomas y RTL completo:** Cambia el panel entre inglés, español, francés, alemán, portugués, japonés, chino simplificado y tradicional, árabe (RTL), coreano, hindi, italiano, neerlandés y hebreo (RTL) desde **Settings** en compilaciones con escritura, de solo lectura y estáticas sin conexión — incluidos los widgets públicos incrustados `<cns-progress-map>` localizados.
- **Pestañas emergentes multipantalla y reacoplamiento:** Haz clic en **`↗ Pop Out`** junto a **Collapse All** para flotar cualquier pestaña activa (incluida **Modules**) en su propia ventana compacta con **`↙ Dock Back`** y sincronización en vivo entre ventanas para temas, idiomas y actualizaciones de tarjetas o del tablero.

Inicia la demostración interactiva completa en local con un solo comando (consulta el **[Manual de proyecto de demostración y Collision Lab](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)**):

```sh
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

*(Añade `--writable` para probar el Plano de Control Humano, el Kanban arrastrable para priorizar y las acciones de tarjetas en vivo.)*

### Vista general y mapa de progreso en vivo de 3 modos
![Panel de SwarmCNS Vista general — Modo oscuro](../../docs/images/dashboard-overview.png)

<details>
<summary>Vista previa de Vista general en modo claro, cuadrícula de finalización, línea temporal Gantt, diálogo de incrustación en 1 clic e incrustación independiente</summary>

![Panel de SwarmCNS Vista general — Modo claro](../../docs/images/dashboard-overview-light.png)
![Panel de SwarmCNS Mapa de progreso — Cuadrícula de finalización](../../docs/images/dashboard-progress-grid.png)
![Panel de SwarmCNS Mapa de progreso — Línea temporal Gantt](../../docs/images/dashboard-progress-gantt.png)
![Panel de SwarmCNS Diálogo de incrustación en 1 clic](../../docs/images/dashboard-embed-dialog.png)
![Widget de incrustación independiente de SwarmCNS](../../docs/images/dashboard-embed-standalone.png)

</details>

### Selector de Portafolio multi-repositorio y menú dinámico `Modules ▾`
<details>
<summary>Vista previa del cajón de Portafolio multi-repositorio y menú desplegable Modules</summary>

![Panel de SwarmCNS Portafolio multi-repositorio](../../docs/images/dashboard-portfolio.png)
![Panel de SwarmCNS Menú desplegable de módulos](../../docs/images/dashboard-modules-dropdown.png)

</details>

### Tablero Kanban y acciones universales de tarjetas
![Panel de SwarmCNS Kanban](../../docs/images/dashboard-kanban.png)

<details>
<summary>Vista previa del cajón universal de detalles de tarjeta (Message @agent, Discuss on Board, Comments y Force Release)</summary>

![Panel de SwarmCNS Cajón de detalles de tarjeta](../../docs/images/dashboard-card-actions.png)

</details>

### Lector de Épicas y Especificaciones
![Panel de SwarmCNS Épicas y especificaciones](../../docs/images/dashboard-epics.png)

### Grafos — DAG de dependencias
![Panel de SwarmCNS Grafo de dependencias — Última épica](../../docs/images/dashboard-dag-latest.png)

![Panel de SwarmCNS Grafo de dependencias — Atlas de clústeres de todas las épicas](../../docs/images/dashboard-dag.png)

### Grafos — Grafo de conocimiento y búsqueda universal (353 nodos · 947 aristas)
![Panel de SwarmCNS Grafo de conocimiento](../../docs/images/dashboard-knowledge.png)

### Auditoría y reglas — Decisiones, auditoría de evidencia y salud de reglas en 4 capas
![Panel de SwarmCNS Decisiones y auditoría — Modo oscuro](../../docs/images/dashboard-audit.png)

<details>
<summary>Vista previa de Decisiones y auditoría en modo claro</summary>

![Panel de SwarmCNS Decisiones y auditoría — Modo claro](../../docs/images/dashboard-audit-light.png)

</details>

### Línea temporal cronológica
![Panel de SwarmCNS Línea temporal cronológica](../../docs/images/dashboard-chronology.png)

### Tablero y enjambres — Presencia en vivo, centinelas, Orquestador Maestro y bandeja de entrada
![Panel de SwarmCNS Tablero y enjambres](../../docs/images/dashboard-board.png)

### Bandeja de entrada humana y lector de mensajes
![Panel de SwarmCNS Lector de bandeja de entrada humana](../../docs/images/dashboard-inbox-tray.png)

### Gobernanza de equipo, confianza en cadena de suministro y límites de hardware/presupuesto
Desde **Identity & Team Governance**, el Líder del Equipo puede emitir enlaces de invitación de un solo uso válidos por 10 minutos, aprobar nuevos participantes, gestionar políticas de mensajería y recuperación de bloqueos estancados e inspeccionar el estado en vivo de confianza de la cadena de suministro. Cada colaborador también puede limitar localmente su CPU, RAM, GPU y presupuestos diarios o por tarjeta en tokens y dólares con un clic ([Manual de administración multiusuario](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)).

![Panel de SwarmCNS Identidad y gobernanza de equipo](../../docs/images/dashboard-governance.png)

<details>
<summary>Vista previa de Límites de capacidad del dispositivo local y cuotas de contribución</summary>

![Panel de SwarmCNS Capacidad del dispositivo local](../../docs/images/dashboard-device-capacity.png)

</details>

### Configuración, gobernanza de flujos y enrutamiento opcional de modelos (`cns models`)
Usa el modo local sin conexión de `$0` integrado en SwarmCNS, o configura el enrutamiento opcional por tarea entre Ollama, LM Studio (con detección de modelos en 1 clic), OpenRouter, OpenAI, Anthropic, Gemini, DeepSeek, xAI / Grok, Groq, Mistral o un endpoint Custom OpenAI-Compatible (`12` preajustes) usando únicamente nombres de variables de entorno — nunca claves de API sin cifrar ([Manual de enrutamiento de modelos y claves API](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md) · [Guía de usuario](../../docs/USER_GUIDE.md)). Gestiona prefijos por flujo (`card_id_prefix`) y comprobaciones de calidad (`skeptic_policy`) en **Settings → Streams**.

![Panel de SwarmCNS Configuración y configuración de modelos](../../docs/images/dashboard-settings.png)

<details>
<summary>Vista previa del menú de exportación sin CDNs (Captura PNG, JSON, Markdown y PDF)</summary>

![Panel de SwarmCNS Menú de exportación](../../docs/images/dashboard-export-menu.png)

</details>

### Paleta de comandos instantánea `⌘K` / `Ctrl+K`
![Panel de SwarmCNS Paleta de comandos](../../docs/images/dashboard-cmd-palette.png)

[↑ Volver arriba](#tabla-de-contenidos)

---

## Verificación formal y salvaguardas de ingeniería

**Las copias instaladas de `cns/` en repositorios consumidores permanecen estrictamente libres de dependencias externas (solo stdlib de Python 3.10+ + `PyYAML`).** Dentro del repositorio fuente de SwarmCNS, los bloqueos críticos, protocolos de concurrencia y límites de seguridad se verifican mecánicamente en cuatro capas en CI ([Flujo de CI formal](../../.github/workflows/formal.yml) · [Manual de verificación formal](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) · [Registro de verificación](../../docs/VERIFICATION.md#formal-proof--benchmark-inventory)):

- **Modelos de concurrencia TLA+:** Once modelos exhaustivos de TLC (`2,992,474` estados aprobados en `22/22` configuraciones Fixed+Buggy) demuestran bloqueos sin interbloqueos, reclamos atómicos de tarjetas, dominancia causal de pausa/reanudación, revocación de invitaciones, aislamiento CSRF entre repositorios, épocas de rewind en worktrees, bucles de kill-switch y auto-sanación, recuperación de bloqueos obsoletos, bloqueo por época de política, arrendamientos CAS remotos y propiedad de supervisión Autopilot `/swarm`. Cada especificación aprobada se empareja con un contraejemplo intencionalmente roto que confirma que las invariantes detectan carreras reales de concurrencia.
- **Pruebas de matrices de decisión en Lean 4:** Las tablas vivas de seguridad, gobernanza y autorización en Python se exportan automáticamente a **65 módulos de Lean 4 con `569` teoremas públicos** (`480` `decide`, `165` privados, `734` totales, `0 sorry`, `0 axiom`, sin Mathlib) y se comprueban contra desviaciones en cada PR.
- **Trinquetes estáticos sobre AST y seguridad:** Comprobaciones en stdlib de menos de un segundo hacen cumplir pureza sin dependencias, aislamiento entre módulos, serialización segura, guardas HTTP Host/CSRF/SSRF, protección de privacidad y fugas de secretos, inmutabilidad constitucional, fijación de cadena de suministro en CI y sincronización de la interfaz en 14 idiomas (`2,472` claves × `14` idiomas) y modelos formales.
- **Fuzzing de caos con semilla, Eval Gates y E2E de carreras en vivo:** Fuzzers deterministas de trazas y reductores de UI, puertas cuantitativas de regresión de evaluación, un simulador vivo de colisiones a nivel de SO con 6 procesos (`623` operaciones concurrentes con cero violaciones), un laboratorio de estrés con 12 agentes en worktrees, un Advanced Test Lab de 8 suites a `$0` y benchmarks de escala con 20–50 agentes bajo `flock` POSIX + `--chaos` verifican de extremo a extremo el comportamiento real en disco y navegador.

### Test Lab y Benchmarks de Escala del Enjambre

Benchmarks reproducibles sin conexión en [examples/advanced-test-lab/README.md](../../examples/advanced-test-lab/README.md) (telemetría completa en [docs/VERIFICATION.md](../../docs/VERIFICATION.md)):

| Benchmark | Escala y coste | Resultado clave verificado |
| :--- | :--- | :--- |
| **Advanced Test Lab (`--bench all`)** | `8/8` suites (`36/36` comprobaciones), `$0.00`, `~47–51s` | Auto-sanación Autopilot `3A`, derivación teórica, diales de autonomía, 6 disyuntores (`<= 5s` kill-switch), carreras multiusuario, Paneles Dialécticos Híbridos, 13 Personas, 5 Equipos y 4 Flujos Componibles |
| **Simulación de escala y caos (20 agentes)** | `20` procesos concurrentes del SO (`~17–24s`, `24–26 claim ops/s`) | `0` dobles reclamos, `0` tarjetas corruptas, `0` mensajes perdidos en `.cns-board/` |
| **Simulación de escala y caos (50 agentes)** | `50` procesos concurrentes del SO (`~25–34s`, `27–34 claim ops/s`) | `720` mensajes de tablero, `138` rechazos por época obsoleta/solapamiento, `0` dobles reclamos, `0` tarjetas corruptas, `0` mensajes perdidos, recuperación completa del caos (`validate --strict` PASS) |

```sh
# Reproduce el Advanced Test Lab de 8 suites a $0 y el benchmark de escala caótica de 50 agentes
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
python3 examples/advanced-test-lab/scale_sim.py --agents 50 --chaos --json
```

<details>
<summary><b>Ver el inventario detallado de pruebas formales y benchmarks (estados TLA+, 65 módulos Lean 4 y suites de caos)</b></summary>

Todos los detalles se encuentran en [docs/VERIFICATION.md](../../docs/VERIFICATION.md#formal-proof--benchmark-inventory) y el [Manual de verificación formal](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md).

#### Modelos de concurrencia TLA+ / TLC ([`formal/tla/`](../../formal/tla/) · [`scripts/run_tlc.py`](../../scripts/run_tlc.py))

| Modelo | Resultado verificado (`11` modelos / `22` configuraciones, `2,992,474` estados Fixed) |
| :--- | :--- |
| `CnsClaimReorder.tla` | `11,448` estados **PASS** (`NoDoubleClaim`, `NoOverlappingActivePaths`, `ClaimedCardImmutable`, `PrecedenceRespected`, `NoNestedLockDeadlock`, `ClaimEpochFencing`); `_Buggy` detecta `NoNestedLockDeadlock` en `22` estados |
| `CnsControlSync.tla` | `2,922,408` estados **PASS** (`PauseBeatsConcurrentResume`, `PausedBlocksNewClaims`, `SingleWinnerReservation`, `NoCrossUserMessageTamper`); `_Buggy` detecta `PauseBeatsConcurrentResume` en `1,824` estados |
| `CnsCommunityApplicationFlow.tla` | `401` estados **PASS**; `_Buggy` detecta `RevokedNeverReplaysInvite` en `192` estados |
| `CnsPortfolioCsrfIsolation.tla` | `270` estados **PASS**; `_Buggy` detecta `NoCrossRepoCsrfMutation` en `39` estados |
| `CnsRemoteCasLease.tla` | `4,568` estados **PASS**; `_Buggy` viola `InvSingleActiveFencedWriter` en `24` estados |
| `CnsSwarmAutopilotBridge.tla` | `136` estados **PASS**; `_Buggy` detecta `InvSingleActiveOwnerPerEpic` ante colisión de 1 enjambre |
| `CnsWorktreeRewind.tla`, `CnsAutopilotKillSwitch.tla`, `CnsStaleLockRace.tla`, `CnsAutopilotSelfHealLoop.tla`, `CnsPolicyEpochDecisionBlock.tla` | Las `5` configuraciones Fixed **PASS** con contraejemplos `_Buggy` que fallan según lo previsto |

#### Matrices de decisión finitas en Lean 4 ([`formal/lean/`](../../formal/lean/) · [`scripts/export_cns_tables_to_lean.py`](../../scripts/export_cns_tables_to_lean.py))

Exportado automáticamente desde tablas vivas en Python (`0` desviación) con `569` teoremas públicos (`480` `decide`, `165` privados, `734` totales, `0 sorry`, `0 axiom`, sin Mathlib):

- **Gobernanza, autoridad y confianza (`13`):** `GovernanceMatrix.lean`, `ControlLattice.lean`, `ZeroTrustClaimMatrix.lean`, `McpProfileMatrix.lean` (`30` estados incl. `core` y `owner_readonly`), `McpHttpAuthGateMatrix.lean`, `McpResourcePrivacyMatrix.lean`, `CommunityMembershipMatrix.lean`, `OrchestratorAuthorityMatrix.lean`, `ControlLoopAuthorityGateMatrix.lean` (`1,600` estados), `MandateEnforcementGateMatrix.lean`, `PolicyAmendmentGateMatrix.lean`, `DecisionBlockGateMatrix.lean`, `OwnerEmailCosGateMatrix.lean`
- **Privacidad, exportación y salvaguardas (`12`):** `PublicExportFilterMatrix.lean`, `PortfolioHttpGateMatrix.lean`, `CardPrivacyGateMatrix.lean`, `VisibilityExceptionGateMatrix.lean`, `ReplayExportFilterMatrix.lean`, `RecallPrivacyBridgeMatrix.lean`, `RecallEmbeddingSsrfMatrix.lean`, `WebhookSsrfMatrix.lean`, `DestructiveGuardGateMatrix.lean`, `DirtyDiffGateMatrix.lean`, `InitSafetyGateMatrix.lean`, `LeanProofAuditMatrix.lean`
- **Ciclo de vida de tarjetas, arrendamientos y puertas Git/CI (`18`):** `SkepticDoneGateMatrix.lean`, `ForkedSessionGateMatrix.lean`, `RetryLoopStallGateMatrix.lean`, `BacklogPromotionGateMatrix.lean`, `CrossModelAuditGateMatrix.lean`, `PrProofGateMatrix.lean`, `WorktreeReleaseGateMatrix.lean`, `RewindGateMatrix.lean`, `StaleLockRemediationGateMatrix.lean`, `ReleaseGateDriftMatrix.lean`, `CardArchiveTrashGateMatrix.lean`, `HumanWaitGateMatrix.lean`, `CrossRepoLinkGateMatrix.lean`, `KnowledgeCurationGateMatrix.lean`, `RemoteCasLeaseGateMatrix.lean`, `ForkContributorClaimGateMatrix.lean`, `PlanAndQaGateMatrix.lean`, `AutoPrGateMatrix.lean`
- **Autopilot, reflejos, ingesta, enrutamiento, auto-mantenimiento y skills (`22`):** `AutopilotCapabilityGateMatrix.lean`, `BudgetPacingBandGateMatrix.lean`, `ReflexDispatchGateMatrix.lean`, `AutopilotDispatchGateMatrix.lean`, `SelfHealRetryGateMatrix.lean`, `AdmittedSkillPromotionGateMatrix.lean`, `SkillPolicySandboxGateMatrix.lean`, `ExternalSkillAdmissionGateMatrix.lean`, `ModelRoutingBudgetGateMatrix.lean`, `CapabilityPreflightGateMatrix.lean`, `BakeoffDispatchGateMatrix.lean`, `WakeOnTriggerGateMatrix.lean`, `InboxQuarantineGateMatrix.lean`, `EmailIntakeGateMatrix.lean`, `IntakeRoutingGateMatrix.lean` (`96` estados), `HousekeepActionGateMatrix.lean` (`576` estados), `OutboundReplyGateMatrix.lean`, `FactoryApplyPolicyMatrix.lean`, `TrackerImportGateMatrix.lean`, `TopControlGateMatrix.lean`, `FinopsAttributionGateMatrix.lean`, `OtlpReceiverGateMatrix.lean`

#### Trinquetes estáticos AST y suites de caos / estrés con semilla

- **Trinquetes estáticos sobre AST e higiene ([`scripts/check_cns_invariants.py`](../../scripts/check_cns_invariants.py)):** Comprobaciones `<1s` que exigen pureza stdlib+PyYAML, aislamiento de módulos, listas blancas `importlib`, prohibición de APIs peligrosas y SDKs de LLM, orden seguro de bloqueos, guardas Host/CSRF/escritura en HTTP `POST`, transporte seguro contra SSRF y puertas únicamente loopback para OTLP/embedding/HTTP-MCP, muros constitucionales `Layer 0.5` y `HUMAN_ONLY_ESCAPE_TOOLS`, comprobaciones PII `PRIV-05`/`PRIV-06` y `ops`, fijación SHA-40 en CI, presupuestos de contexto siempre activo, paridad de localización UI en 14 idiomas, higiene sin CDN/XSS y sincronización TLA+/Lean.
- **Fuzzers de caos, Eval Gates y simuladores:** [`tests/test_chaos_and_sim.py`](../../tests/test_chaos_and_sim.py), [`tests/test_v191_eval_regression_gate.py`](../../tests/test_v191_eval_regression_gate.py), [`tests/test_v191_hardening_chaos.py`](../../tests/test_v191_hardening_chaos.py), [`tests/test_v191_stress_sim_and_wheel_e2e.py`](../../tests/test_v191_stress_sim_and_wheel_e2e.py), [`tests/test_v120_formal_and_fuzz.py`](../../tests/test_v120_formal_and_fuzz.py), [`tests/test_v130_formal_and_chaos.py`](../../tests/test_v130_formal_and_chaos.py), [`tests/test_v140_chaos_fuzz.py`](../../tests/test_v140_chaos_fuzz.py), [`tests/test_worktree_rewind_chaos.py`](../../tests/test_worktree_rewind_chaos.py), [`tests/test_top_finops_chaos.py`](../../tests/test_top_finops_chaos.py), [`tests/test_v160_formal_and_chaos.py`](../../tests/test_v160_formal_and_chaos.py), [`tests/test_v170_formal_and_chaos.py`](../../tests/test_v170_formal_and_chaos.py), [`tests/test_v18_chaos_fuzz.py`](../../tests/test_v18_chaos_fuzz.py) y [`examples/collision-lab/metaswarm_sim.py`](../../examples/collision-lab/metaswarm_sim.py) (`623` ops concurrentes multiproceso con `0` violaciones, laboratorio de estrés en worktrees de 12 agentes, Sim-Lab de `12` escenarios a `$0`, E2E aislado con wheel para usuarios nuevos y `--scale-bench` de 50 épicas / 1,500 tarjetas).

</details>

Ejecuta la suite de verificación localmente (consulta [docs/VERIFICATION.md](../../docs/VERIFICATION.md)):

```sh
python3 scripts/check_cns_invariants.py
python3 scripts/export_cns_tables_to_lean.py --check
python3 scripts/run_tlc.py --jar /path/to/tla2tools.jar --workers auto
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json
python3 examples/collision-lab/metaswarm_sim.py --scale-bench --json
python3 -m pytest -q tests/test_formal_tla.py tests/test_formal_lean.py tests/test_chaos_and_sim.py
```

[↑ Volver arriba](#tabla-de-contenidos)

---

## Instrucciones para agentes, reglas operativas y chat del panel

Instalar únicamente la CLI de Python no es suficiente — SwarmCNS es un **contrato compartido entre humanos y agentes de programación**. Sin reglas claras cargadas en las instrucciones de tu agente, los agentes recurren a la memoria del chat, omiten puntos de control o colisionan en sus ediciones.

SwarmCNS incluye cuatro archivos de instrucciones limpios e independientes del repositorio bajo [`instructions/`](../../instructions/):

| Archivo | Rol | Cómo usarlo |
| :--- | :--- | :--- |
| **[`instructions/CNS_AGENT_RULES.md`](../../instructions/CNS_AGENT_RULES.md)** | Contrato central **obligatorio** de SwarmCNS | Conéctalo en todo repositorio con SwarmCNS; define rehidratación, tarjetas, puntos de control, bloqueos atómicos y disciplina del Owner Inbox. |
| **[`instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`](../../instructions/EPIC_DEVELOPMENT_DISCIPLINE.md)** | Manual de ingeniería **opcional** | Instalado pasivamente con cero coste de contexto; cubre diseño spec-first, Crucibles, verificación formal y capas ligeras de reglas. |
| **[`instructions/AGENTS.example.md`](../../instructions/AGENTS.example.md)** | Plantilla inicial de reglas de repositorio | Fusiónala en tu `AGENTS.md`, `CLAUDE.md` o `.cursor/rules/cns.mdc`. |
| **[`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md)** | Prompt de incorporación para repos existentes | Pégalo en tu agente de programación para adoptar SwarmCNS limpiamente sin mover la documentación existente. |

### Precedencia de reglas y analizador de conflictos (`epic.py check-rules`)

SwarmCNS nunca sobrescribe tu `AGENTS.md`, `CLAUDE.md` ni tus reglas personales del IDE. Usa una **Pila de precedencia de 4 capas** clara (`Local Host Safety` → `SwarmCNS Mechanical Invariants` → `Shared Repo Contract` → `Personal User Rules`) e incluye un analizador de solo lectura para detectar reglas en conflicto, archivos siempre activos demasiado grandes o nombres de especificaciones duplicados antes de que causen desviaciones ([Manual de reglas y analizador de conflictos](../../docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md)):

```sh
# Audita las reglas del repositorio y la nomenclatura de épicas/especificaciones (añade --strict para CI, --include-global para reglas personales del IDE)
python3 cns/epic.py check-rules
~/.cns/bin/cns check-rules --repo /path/to/repo --include-global --strict
```

### Chat del panel y memoria continua

- **Funciona sin conexión por `$0` desde el primer momento:** El modo local responde preguntas y redacta propuestas `[Approve & Apply]` directamente desde el estado vivo de SwarmCNS sin claves de API.
- **Trae tu propio modelo (`cns models`):** Mantén el modo local de `$0` o configura perfiles con nombre entre Ollama, LM Studio, OpenRouter, OpenAI, Anthropic, Gemini, DeepSeek, xAI / Grok, Groq, Mistral o Custom OpenAI-Compatible (`12` preajustes) en `.cns-local/models.json` (`0o600`) usando únicamente nombres de variables de entorno, con cadenas de respaldo y topes diarios en USD ([Manual de enrutamiento de modelos](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md)).
- **Historial continuo por fases:** Las conversaciones largas permanecen rápidas y consultables sellando las fases completadas en resúmenes locales compactos de relevo ([Guía de usuario](../../docs/USER_GUIDE.md)).

[↑ Volver arriba](#tabla-de-contenidos)

---

## Módulos opcionales componibles y planos puros en YAML

SwarmCNS funciona desde el primer instante en proyectos de software normales sin habilitar ningún módulo opcional. Cuando necesitas flujos especializados, acopla cualquiera de los ocho módulos opcionales sin dependencias (todos **desactivados por defecto** y verificados con SHA-256):

- **`autopilot`** — Activado bajo petición con `--with-module autopilot`: despacho automático en worktrees hermanos aislados (`cns dispatch`) protegido por el kernel Capa-1 y un kill-switch `<= 5s`, árbol reactivo de cero tokens (`cns reflex`), biblioteca de skills admitidos separada de observaciones en cuarentena (`cns skills`) y `cns acp serve` en stdlib puro ([Manual de Autopilot, Reflejos, Skills y ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)).

- **`theory`** — Rastrea hipótesis, demostraciones, refutaciones y premisas obsoletas en repositorios de investigación teórica ([Manual de investigación y teoría](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md)).
- **`lean`** — Coordina de 5 a 100+ agentes demostrando teoremas en Lean 4 con definiciones bloqueadas, archivos de prueba hoja disjuntos y auditoría automática de axiomas ([Manual de enjambres de pruebas Lean 4](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)).
- **`experiments`** — Ejecuta bucles de optimización estilo AutoResearch de Karpathy con scripts de evaluación bloqueados, estrategias greedy/beam y tabla de clasificación en modo solo-añadir ([Manual de experimentos y AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).
- **`releases`** — Gestiona trenes de lanzamiento, changelogs automatizados, puertas de severidad y análisis postmortem sin culpas ([Manual de lanzamientos y postmortems](../../docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md)).
- **`ops`** — Ejecuta pipelines de CRM, prospección con socios/inversores y operaciones de negocio no técnicas en flujos privados ignorados por Git con guardas estrictas contra el envío de PII ([Manual de CRM y Operaciones de Negocio](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md)).
- **`github_bridge`** — Sincroniza GitHub Issues etiquetados en tarjetas de SwarmCNS de forma idempotente y publica comentarios de resumen de verificación en PRs respaldados por hashes de evidencia SHA-256 y recibos de `epic.py verify` ([Manual de plugins de IDE y puente con GitHub](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)).
- **`trackers`** — Sincroniza conjuntos de trabajo activos filtrados desde Jira (incluido ADF), Linear, Trello, Notion, CRM de Salesforce/HubSpot y JSON genérico en tarjetas ligeras, cercadas y protegidas contra PII de SwarmCNS, y exporta recibos compactos de verificación ([Manual de puente con trackers y CRM](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md)).

SwarmCNS también incluye un catálogo opcional de plantillas, flujos, equipos, personas y herramientas de presentación visual — accesible tanto desde la CLI como desde el menú **`+ Quick Add`** del panel ([Manual de plantillas, planos y presentaciones](../../docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) · [modules/README.md](../../modules/README.md)):

| Catálogo | Bloques constructivos opcionales incluidos |
| :--- | :--- |
| **Plantillas y Planos** | `28` plantillas de tarjetas reutilizables, `9` plantillas de mandato de gobernanza y `19` planos de bucle multitarjeta |
| **Flujos Componibles (`4`)** | `research-to-spec`, `full-sdlc-delivery`, `iterative-refinement-loop` y `design-to-delivery` |
| **Equipos con Nombre (`5`) y Personas (`13`)** | `core_delivery`, `product_discovery`, `program_governance`, `research_lab` y `design_studio` junto con `13` personas especialistas |
| **Vitrina Visual** | Generador opcional de **UI Highlight Deck** sin CDNs (`cns showcase build`) |

```sh
# Instala o actualiza con módulos opcionales
python /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-module theory --with-module lean
python /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade --with-module experiments

# Aplica un plano de bucle multitarjeta o consulta relaciones de teoría
python cns/epic.py blueprint apply autoresearch --epic specs/EPIC_001_EXP --var metric_name=val_loss
REL="python cns/modules/theory/relations.py"
$REL relate S2-L2 derives_from S2-L1 --epic specs/EPIC_001_THY --note "uses Lemma 1"
$REL contested
```

[↑ Volver arriba](#tabla-de-contenidos)

---

## Hoja de referencia de la CLI

Tus agentes de programación ejecutan automáticamente la mayoría de los comandos de ciclo de vida de tarjetas siguientes una vez conectados a `cns/CNS_AGENT_RULES.md`. Usa esta referencia siempre que quieras iniciar paneles, inspeccionar o dirigir trabajo directamente, ejecutar comprobaciones de salud/seguridad, gestionar Metaswarms o automatizar scripts.

### Panel, Portafolio multi-repositorio y exportación pública

```sh
# Inicia el panel local en modo solo lectura o escritura (estrictamente loopback 127.0.0.1)
python3 cns/epic.py site serve --port 8765
python3 cns/epic.py site serve --writable --port 8765

# Sirve múltiples repositorios en un selector de Portafolio multi-repositorio
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765

# Genera una instantánea HTML estática de un solo archivo, repetición de compilación sin CDN + tarjeta SVG, o Portal de progreso público por lista blanca
python3 cns/epic.py site build --out .cns-site/index.html
python3 cns/epic.py replay --out .cns-site/build-replay.html --svg-out .cns-site/build-replay.svg
python3 cns/epic.py site export-public --out ./public-status --with-embed
```

### Ciclo de vida de épicas y tarjetas (lo que ejecutan los agentes automáticamente)

```sh
# Inicializa una nueva épica o inspecciona qué está listo ahora mismo
python3 cns/epic.py init --epic specs/EPIC_001_APP --id EPIC_001_APP --title "Core App Launch"
python3 cns/epic.py recall "auth token" --limit 12
python3 cns/epic.py find --status open --epics --json
python3 cns/epic.py find "auth token" --status open --severity P0 --json
python3 cns/epic.py bug --repo /path/to/repo --title "Fix crash on reload" --severity P0 --scope "Repro steps" --json
python3 cns/epic.py ready --epic specs/EPIC_001_APP
python3 cns/epic.py brief S1-01 --epic specs/EPIC_001_APP

# Crea tarjetas de trabajo, errores de primera clase o renumera IDs duplicados sin conexión
python3 cns/epic.py new S1-02 --epic specs/EPIC_001_APP --title "Implement auth middleware" --depends-on S1-01
python3 cns/epic.py bug --epic specs/EPIC_001_APP --title "Token refresh race" --severity P1
python3 cns/epic.py renumber S1-02 S1-09 --epic specs/EPIC_001_APP

# Reclama atómicamente con propiedad de archivos declarada (opcionalmente creando un worktree hermano), comenta, revierte, libera, promueve elementos del backlog y crea punto de control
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

### Plantillas, planos y Owner Inbox

```sh
# Explora y aplica plantillas de tarjetas integradas (crucible, formal-verify, cold-eye-align, visual-qa, ...)
python3 cns/epic.py template list
python3 cns/epic.py new S2-01 --epic specs/EPIC_001_APP --template crucible --var topic="Auth Redesign"

# Explora y aplica planos atómicos de bucle multitarjeta (hardened-epic, product-onramp, breakthrough-discovery, dialectical-panel, ...)
python3 cns/epic.py blueprint list
python3 cns/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP --var feature="Billing API"
python3 cns/epic.py blueprint apply product-onramp --epic specs/EPIC_001_APP --var product="Billing API"
python3 cns/epic.py blueprint apply dialectical-panel --epic specs/EPIC_001_APP --var topic="Architecture Review"

# Activa flujos componibles, equipos con nombre, paneles dialécticos con asientos humanos, bucles acotados y recomendaciones de metodología de $0
python3 cns/epic.py teams list
python3 cns/epic.py workflow list
python3 cns/epic.py workflow plan research-to-spec --var topic="Architecture Review"
python3 cns/epic.py panel formats --json
python3 cns/epic.py methodology list --json
python3 cns/epic.py methodology recommend "stalled after 2 rewinds" --json
python3 cns/epic.py loop evaluate S1-03 --epic specs/EPIC_001_APP --passed --reason "Rubric >= 0.85"

# Encola, clasifica o acusa recibo de directivas humanas e ingesta externa (_cns/OWNER_INBOX.md + Stream #1 Inbox)
python3 cns/epic.py inbox list --epic specs/EPIC_001_APP
python3 cns/epic.py inbox add --epic specs/EPIC_001_APP --author owner --message "Ship billing migration before dark mode"
python3 cns/epic.py inbox ack INBOX-001 --epic specs/EPIC_001_APP --by antigravity-1
python3 cns/epic.py intake add --source-channel email_gmail --title "Urgent billing fix" --body "..."
python3 cns/epic.py intake sync-email --dry-run --stdin
python3 cns/epic.py intake routes --json
python3 cns/epic.py intake render-worker --domain example.com
python3 cns/epic.py board watch --agent coordinator --wake-on-message --watch-inbox --inbox-poll-seconds 60
```

### Tablero de Metaswarm, reservas, pausa / reanudación y recuperación ante caídas

```sh
# Comprueba presencia en vivo, lee/busca hilos del tablero y publica mensajes entre IDEs o directos a una épica
python3 cns/epic.py board status
python3 cns/epic.py board presence
python3 cns/epic.py board read --limit 20
python3 cns/epic.py board search "schema"
python3 cns/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-02 --message "Ready for S2?"
python3 cns/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_APP --kind directive --priority high --message "Prioritize auth fix"
python3 cns/epic.py board watch --agent program-lead --wake-on-message --timeout 300
python3 cns/epic.py wait-card S1-01 --epic specs/EPIC_001_APP --timeout 120

# Reserva atómicamente números de épica, IDs de tarjetas o rutas de archivos aún no creadas
python3 cns/epic.py board reserve epic --agent antigravity-coord
python3 cns/epic.py board reserve path src/api/auth.py --agent antigravity-coord
python3 cns/epic.py board reservations
python3 cns/epic.py board unreserve path:src/api/auth.py --agent antigravity-coord

# Pausa / Reanudación de emergencia, espera reactiva de pausa, archivado no destructivo del tablero y sincronización Git
python3 cns/epic.py board pause --message "Hold for schema review"
python3 cns/epic.py board watch --agent antigravity-1 --timeout 60
python3 cns/epic.py board resume --message "Schema approved"
python3 cns/epic.py board archive --confirm --reason "End of Wave 1"
python3 cns/epic.py board sync

# Inspecciona bloqueos estancados (solo lectura), visualiza diffs acotados de worktrees sucios o barre/reclama bloqueos caídos
python3 cns/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP
python3 cns/epic.py diff S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py reclaim --sweep --epic specs/EPIC_001_APP
python3 cns/epic.py sentinel set wave-1 --status READY --ci-green
python3 cns/epic.py sentinel check wave-1
```

### Comprobaciones de salud, validación, análisis de reglas y actualizaciones

```sh
# Post-Upgrade Doctor (`DOC-01`..`DOC-21`, solo lectura por defecto; opcional --fix / --fix-gitignore / --clean-junk / --fix-stale-locks / --ack), GC no destructivo de tarjetas entregadas y auto-mantenimiento opcional
python3 cns/epic.py doctor
python3 cns/epic.py doctor --fix
python3 cns/epic.py doctor --fix-gitignore --clean-junk --fix-stale-locks
python3 cns/epic.py doctor --ack
python3 cns/epic.py gc --shipped --dry-run
python3 cns/epic.py housekeep --dry-run

# Automatización del Release Playbook (cuando modules/releases está instalado)
python3 cns/epic.py rel init-playbook --profile standard --json
python3 cns/epic.py rel gate-check REL-01 --epic specs/EPIC_001_REL

# Policy Studio, Constitución de IA Capa 0.5, Decisiones Bloqueantes, Fábrica de Conocimiento, Wait-Human y Archivo Reversible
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

# Validación estricta de épica, puerta de PR Proof, puertas opcionales de Plan/QA, recibos, vigencia de evidencia, conciliación de backlog, comprobaciones de privacidad, higiene de dependencias y linter de reglas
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

# Incorporación en 10 segundos, instala/actualiza de forma segura o refresca tu CLI global confiable (~/.cns/trusted/)
python3 cns/epic.py init --dry-run
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade
python3 /path/to/swarmcns/scripts/install_global.py --upgrade
```

### Seguridad Zero-Trust, presupuestos de dispositivo, sandbox y gobernanza de equipo

```sh
# Verifica cualquier repositorio externo desde tu CLI global confiable de solo lectura ANTES de abrirlo en un IDE de IA
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# Inspecciona política de confianza, perfil de hardware del dispositivo, sala de control en terminal en vivo, tabla de clasificación e ingesta FinOps y sandbox Docker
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

# Arrendamientos CAS remotos en Git opcionales (desactivados por defecto; habilitar con leases.remote_enabled: true)
python3 cns/epic.py lease status S1-01 --epic specs/EPIC_001_APP

# Invitaciones multiusuario, solicitudes de colaboradores y gestión de miembros
python3 cns/epic.py team invite --github bob --handle bob --role member
python3 cns/epic.py team applications
python3 cns/epic.py team kick bob --reason "Rotating access"
```

### Servidor MCP nativo, Orquestador Maestro y módulos opcionales

```sh
# Imprime la configuración MCP de mínimo privilegio para Claude, Antigravity, Cursor, Devin, OpenCode, Cline, Roo Code, Zed, Goose, Amp, OpenClaw o VS Code, o sirve por stdio
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client antigravity
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client zed
~/.cns/bin/cns mcp serve --repo /path/to/your-repo --profile cos
~/.cns/bin/cns mcp serve --repo /path/to/your-repo --transport http --host 127.0.0.1 --port 8768 --profile owner_readonly

# Bucle externo del Orquestador Maestro (estado, techo de política, ciclo de vigilancia, adjudicación, QA Skeptic)
python3 cns/epic.py orchestrator status
python3 cns/epic.py orchestrator policy
python3 cns/epic.py orchestrator tick --json
python3 cns/epic.py orchestrator skeptic --solo --json

# Módulos opcionales (cuando están habilitados vía --with-module), Autopilot/Reflex/Skills/ACP, webhooks firmados, plugins de IDE y presentaciones destacadas de UI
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

[↑ Volver arriba](#tabla-de-contenidos)

---

## Documentación y ejemplos

- **[docs/FAQ.md](../../docs/FAQ.md)** — Preguntas frecuentes (`106` PyR) sobre configuración, coordinación multi-IDE, posturas de privacidad, gobernanza de Autopilot, perfiles MCP, enrutamiento de modelos, solución de problemas y licenciamiento Fair Source.
- **[docs/handbooks/README.md](../../docs/handbooks/README.md)** — **46 manuales operativos paso a paso:**

| Área | Manuales operativos |
| :--- | :--- |
| **Coordinación, ciclo de vida, Autopilot y memoria** | [Flujos, Equipos, Personas y Paneles Dialécticos](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md) · [Puertas de Calidad, Arrendamientos Remotos y Modo Fork](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md) · [Descubrimiento Disruptivo y Paneles Dialécticos](../../docs/handbooks/BREAKTHROUGH_DISCOVERY_HANDBOOK.md) · [Enrutamiento de modelos y claves API](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md) · [Servicios en Segundo Plano y Autoarranque (`cns service`)](../../docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md) · [Ciclo de Vida Autónomo del Proyecto](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md) · [Plano de Control de Comunidad y Soporte](../../docs/handbooks/COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md) · [Fábrica de Conocimiento Git-Native](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md) · [Triaje de Bandeja y Puente Dual de Correo](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) · [Autopilot, Árbol de Reflejos, Skills y ACP (`v1.7.0`)](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md) · [Metaswarm local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [Worktrees y `cns rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md) · [Sala de control en terminal y FinOps](../../docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md) · [Recall, Triggers y Bake-offs (`v1.6.0`)](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md) · [Flujos avanzados (`v1.5.0`)](../../docs/handbooks/POWER_WORKFLOWS_HANDBOOK.md) · [Program Orchestrator](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md) · [Administración multiusuario](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md) · [Orquestador Maestro](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md) · [MCP de Jefe de Gabinete](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Trabajadores en la nube y sandbox](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [Portal de enjambre comunitario](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md) |
| **Puentes del ecosistema, trackers y plugins** | [Webhooks y puentes de automatización](../../docs/handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md) · [Plugins de IDE y puente con GitHub](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md) · [Puente con trackers y CRM](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md) · [OpenResearch y enjambres científicos](../../docs/handbooks/OPENRESEARCH_AND_SCIENTIFIC_SWARMS_HANDBOOK.md) |
| **Ingeniería, diseño, SRE y calidad** | [Paquetes de prueba de PR y confianza](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md) · [Verificación entre modelos y Skeptic](../../docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md) · [Metodología de Diseño Riguroso (`/cns-design`)](../../docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md) · [Perfilado de Rutas Calientes y Aceleración](../../docs/handbooks/HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md) · [SRE y Operaciones de Incidentes](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md) · [Mejores prácticas y Crucibles](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md) · [Verificación formal](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) · [Incidentes y recuperación](../../docs/handbooks/INCIDENT_AND_RECOVERY_RUNBOOK.md) · [Adopción de un repo existente](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md) · [Reglas y analizador de conflictos](../../docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md) · [Proyecto de demostración y Collision Lab](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md) |
| **Plantillas, módulos y dominios** | [Plantillas, planos y presentaciones](../../docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) · [Módulos personalizados](../../docs/handbooks/CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md) · [Lanzamientos y postmortems](../../docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md) · [Investigación y teoría](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md) · [Experimentos y AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md) · [Enjambres de pruebas Lean 4](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md) · [CRM y Operaciones de Negocio](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md) · [Base de conocimiento y repos sin código](../../docs/handbooks/KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md) · [Flota de bots autónoma y operaciones de empresa](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md) |

- **Documentos de referencia principales:** [QUICKSTART.es.md](QUICKSTART.es.md) · [Mapa de Arquitectura de Plataforma](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [Matriz Comparativa](../../docs/COMPARISON_MATRIX.md) · [Permisos de agentes y Grok Bot](../../docs/AGENT_PERMISSIONS.md) · [Prompt de prueba en seco](../../instructions/DRY_RUN_PROMPT.md) · [Prompt de inicio](../../instructions/GET_STARTED_PROMPT.md) · [Vocabulario](../../docs/VOCABULARY.md) · [Instalación](../../docs/INSTALLATION.md) · [Guía de usuario](../../docs/USER_GUIDE.md) · [Arquitectura](../../docs/ARCHITECTURE.md) · [Modelo de seguridad](../../SECURITY.md) · [Verificación](../../docs/VERIFICATION.md) · [Guía de estilo de documentación](../../docs/DOCS_STYLE_GUIDE.md) · [Guía de licencias en lenguaje claro](../../docs/LICENSING.md) · [CLA](../../CLA.md) · [CHANGELOG.md](../../CHANGELOG.md) (`v0.1.0` → `v2.2.1`)
- **Ejemplos y entornos de prueba:**
  - *Entornos de prueba, sandboxes y CI:* [Demo Project](../../examples/showcase-demo/README.md) · [Advanced Test Lab](../../examples/advanced-test-lab/README.md) · [Collision Lab](../../examples/collision-lab/README.md) · [Sandbox Zero-Trust](../../examples/zero-trust-sandbox/README.md) · [Worktrees](../../examples/worktrees/README.md) · [Módulos](../../modules/README.md) · [Plantillas de CI de GitHub Actions](../../examples/ci/README.md) · [Flujo de trabajo de CI formal](../../.github/workflows/formal.yml)
  - *Recetas de IDE, grafos de código y automatización:* [Formulario de contacto Cloudflare Turnstile](../../examples/integrations/cloudflare-turnstile-contact-form/README.md) · [SuperPlane × `Verified by SwarmCNS`](../../examples/integrations/superplane-verified-by-cns.md) · [Guía de integración con Devin](../../examples/integrations/devin-cns-integration.md) · [OpenCode](../../examples/integrations/opencode-cns-integration.md) · [OpenHands](../../examples/integrations/openhands-cns-integration.md) · [Cline y Roo Code](../../examples/integrations/cline-roo-cns-integration.md) · [Factory y Jules](../../examples/integrations/factory-and-jules.md) · [Repomix, DeepWiki y LangGraph](../../examples/integrations/code-graph-repomix-deepwiki-langgraph.md) · [Alook y Discord Factory](../../examples/integrations/alook-and-discord-factory.md) · [The Harness y ACP](../../examples/integrations/the-harness-and-acp.md) · [Ingesta de errores de Sentry y CI](../../examples/integrations/sentry-ci-bug-intake.md) · [Puentes de grafo de código](../../examples/integrations/code-graph-cns-bridges.md) · [Más clientes (recetas de la ola 2)](../../examples/integrations/wave2-clients-cns-setup.md) · [Recetas de sincronización con trackers](../../examples/integrations/trello-linear-salesforce-sync.md) · [Recetas de integración](../../examples/integrations/mobile-approval-relay.md)

[↑ Volver arriba](#tabla-de-contenidos)

---

## Límites operativos

SwarmCNS es una herramienta local nativa de Git para flujos de trabajo, evidencia y coordinación — no un SaaS multiusuario alojado ni un planificador de trabajos distribuido. Las escrituras individuales de estado son atómicas ante caídas bajo bloqueos de archivo POSIX, mientras que los puntos de control multiarchivo siguen siendo actualizaciones coordinadas de un solo escritor. El panel local se enlaza estrictamente a loopback (`127.0.0.1` / `localhost` / `::1`) y se ejecuta en modo solo lectura por defecto salvo que pases `--writable` para activar el Plano de Control Humano protegido contra CSRF ([Arquitectura](../../docs/ARCHITECTURE.md) · [Modelo de seguridad](../../SECURITY.md)).

[↑ Volver arriba](#tabla-de-contenidos)

---

## Cómo se construyó SwarmCNS

SwarmCNS no se diseñó sobre una pizarra — nació de aproximadamente un año de programación agéntica intensiva y práctica, escribiendo cerca de **15 millones de líneas de código** entre **Cursor, Claude Code, Codex** y **Antigravity** en aplicaciones empresariales, aplicaciones de consumo y proyectos personales de investigación. Por el camino choqué de frente con todos los muros que encuentran los equipos con agentes de programación de IA: degradación del contexto, decisiones olvidadas, afirmaciones obsoletas de "terminado", hilos perdidos entre sesiones y agentes paralelos pisándose el trabajo unos a otros.

Primero construí el sistema de tarjetas de SwarmCNS para mantener la disciplina del desarrollo guiado por especificaciones a lo largo de sesiones largas con agentes, y después formalicé esos patrones en este repositorio independiente de SwarmCNS. Una vez que existió el repositorio central, empecé a **usar SwarmCNS para construir y mejorar el propio SwarmCNS**. Ese bucle de uso propio (*dogfooding*) es donde nacieron las capacidades Metaswarm basadas en Git de SwarmCNS — convirtiendo enjambres separados ejecutándose en chats distintos dentro de Antigravity (junto con sesiones entre IDEs en Claude Code, Codex y Cursor) en equipos coordinados que comparten bloqueos en vivo, decisiones en modo solo-añadir, evidencia vinculada por hash y puertas de revisión automatizadas sobre el mismo código base.

[↑ Volver arriba](#tabla-de-contenidos)

---

## Contribuciones, seguridad y créditos multiagente

¿Tienes una idea, solicitud de funcionalidad o informe de error? Únete a [GitHub Discussions](https://github.com/swarmcns/swarmcns/discussions), abre un informe en [GitHub Issues](https://github.com/swarmcns/swarmcns/issues) o escribe para soporte privado o seguridad a **[support@swarmcns.ai](mailto:support@swarmcns.ai)** (encaminado al back office privado `support_public_quarantined` de SwarmCNS). Las PRs de la comunidad son muy bienvenidas — consulta **[CONTRIBUTING.md](../../CONTRIBUTING.md)** y **[SECURITY.md](../../SECURITY.md)**.

### Procedencia multiagente

SwarmCNS es creado y mantenido por **Nova Spivack**, y se **usa activamente sobre sí mismo** (*dogfooding*) utilizando el propio SwarmCNS en flujos multiagente y entre distintos IDEs. Junto con la arquitectura, el diseño y la revisión humana de Nova Spivack, SwarmCNS ha sido construido de forma colaborativa a través de múltiples agentes e IDEs de programación con IA:

1. **Antigravity** — Constructor principal y orquestador de Metaswarms multiagente desde SwarmCNS `v0.1` hasta `v2.2.1`, impulsando la CLI central nativa en Git, el servidor MCP, el panel local, los módulos opcionales y la suite de verificación formal.
2. **Claude Code** — Codesarrollo multi-IDE, contribuciones al módulo opcional de Teoría y Razonamiento y pruebas multisesión.
3. **Codex** — Pruebas de coordinación multi-IDE, refinamiento de la CLI y revisiones de código.
4. **Grok Build (antes Cursor)** — Pruebas de coordinación multi-IDE, integración con el espacio de trabajo e iteración de interfaz.

[↑ Volver arriba](#tabla-de-contenidos)

---

## Licencia

El núcleo de SwarmCNS es **Fair Source (`FSL-1.1-Apache-2.0`)** (`Copyright (c) 2026 Nova Spivack`) — gratuito para uso interno comercial y personal ilimitado, convirtiéndose automáticamente en **`Apache-2.0`** después de 2 años (consulta [fsl.software](https://fsl.software), [fair.io](https://fair.io) y la **[Guía de licencias en lenguaje claro (`docs/LICENSING.md`)](../../docs/LICENSING.md)**).

Planeamos desarrollar productos comerciales y premium opcionales sobre el núcleo Fair Source en el futuro, manteniendo el núcleo gratuito para uso personal, de investigación y empresarial interno.

- **Uso interno comercial y personal gratuito e ilimitado:** Individuos, investigadores, startups y empresas pueden instalar y usar libremente SwarmCNS como herramienta de desarrollo y flujo de trabajo dentro de repositorios personales o comerciales.
- **Componentes Edge bajo `Apache-2.0`:** Las acciones de CI que interactúan con el repositorio (`actions/cns-proof-check/`), los plugins de IDE (`plugins/`), las skills y las plantillas de CI (`examples/ci/`) están licenciados bajo **`Apache-2.0`**.
- **Versiones históricas (`<= v1.10.x`):** Las versiones `<= v1.10.x` publicadas bajo el nombre anterior (`novaspivack/eos`) permanecen irrevocablemente bajo **`AGPL-3.0-only`**.
- **Licencias Comerciales:** Existen licencias comerciales independientes (para integración OEM, derivados propietarios, ofertas comerciales/premium competidoras o servicios comerciales alojados durante la ventana FSL de 2 años) disponibles a través de Nova Spivack — escribe a **[support@swarmcns.ai](mailto:support@swarmcns.ai)**.
- **Contribuciones externas (`CLA.md`):** Los pull requests externos requieren aceptar el **[Acuerdo de Licencia de Colaborador (`CLA.md`)](../../CLA.md)** en lenguaje claro. Consulta **[CONTRIBUTING.md](../../CONTRIBUTING.md)** para más detalles.

[↑ Volver arriba](#tabla-de-contenidos)
