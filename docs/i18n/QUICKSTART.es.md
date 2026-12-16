<!-- cns-i18n-source: QUICKSTART.md -->
<!-- cns-i18n-source-sha256: 549c69a0ff0016010762f986ef9b18b9c3e3a433cf9b41373068d8c45816981d -->

# Inicio rápido de SwarmCNS™ (2 minutos — `v2.5.0`)

> [!TIP]
> **🌐 Idiomas de acceso rápido (8):** 🇺🇸 [English](../../QUICKSTART.md) · 🇨🇳 [简体中文](QUICKSTART.zh-CN.md) · 🇯🇵 [日本語](QUICKSTART.ja.md) · 🇰🇷 [한국어](QUICKSTART.ko.md) · 🇪🇸 **Español** · 🇧🇷 [Português](QUICKSTART.pt-BR.md) · 🇩🇪 [Deutsch](QUICKSTART.de.md) · 🇫🇷 [Français](QUICKSTART.fr.md)
>
> *Estas 8 páginas son la puerta de entrada multilingüe para empezar rápidamente — la **interfaz interactiva del Panel de SwarmCNS** admite **14 idiomas** (incluido RTL para árabe y hebreo) desde **Configuración (Settings) → Idioma**.*

> **SwarmCNS es el sistema nervioso agéntico.**
> **Una innovadora capa de coordinación multiplataforma para agentes de IA y enjambres.**

**Potencia en menos de dos minutos los agentes de programación con IA que ya pagas — con cero servidores en la nube, cero bases de datos y cero claves de API obligatorias.** Tus modelos de código e IDEs son los **cerebros**; **SwarmCNS (CNS)** (`pip install swarmcns`, CLI: `cns` / `scns` / `swarmcns`) los conecta en archivos planos de Git dentro de tu repositorio, otorgando a agentes aislados entre chats, IDEs y máquinas memoria compartida, reflejos locales de `$0`, coordinación a prueba de colisiones y homeostasis de seguridad. **Núcleo ligero por defecto — empieza con `cns init --profile light` o `full`, y añade Verificación entre Modelos (`Writer != Auditor`), personas, equipos, flujos componibles, paneles, puertas y enrutamiento de modelos solo cuando decidas activarlos.** Esta guía sirve tanto para quienes evalúan SwarmCNS por primera vez probando la demostración incluida como para ingenieros que configuran cualquiera de los flujos de trabajo de SwarmCNS (consulta [CHANGELOG.md](../../CHANGELOG.md#250--2026-12-16) para ver las notas de la versión `v2.5.0`).

> [!NOTE]
> La versión en [inglés (`QUICKSTART.md`)](../../QUICKSTART.md) es la fuente canónica de verdad; se agradecen las mejoras mediante PR de hablantes nativos.

> **Requisito previo:** Tu proyecto debe ser un **repositorio Git** (`git init`) ejecutando **Python 3.10+** con `PyYAML` en macOS o Linux.
>
> **Mantente al día (opcional, cero telemetría):** [Registra tu instalación y únete a la lista de correo](https://updates.swarmcns.ai) (o suscríbete al [feed Atom de anuncios](https://updates.swarmcns.ai/feed.atom)). También puedes registrarte en cualquier momento desde **Configuración → General** en el Panel.

## Tabla de contenidos

1. [Opción A: Configuración automatizada con tu agente de programación (Recomendado)](#1-opción-a-configuración-automatizada-con-tu-agente-de-programación-recomendado)
2. [Opción B: Configuración manual y opciones de instalación](#2-opción-b-configuración-manual-y-opciones-de-instalación)
3. [Flujo de trabajo básico del día 1](#3-flujo-de-trabajo-básico-del-día-1)
4. [Prueba la demostración incluida y las actualizaciones seguras](#4-prueba-la-demostración-incluida-y-las-actualizaciones-seguras)
5. [Guías de inicio rápido (los 8 flujos de trabajo principales)](#5-guías-de-inicio-rápido-los-8-flujos-de-trabajo-principales)
6. [Hoja de referencia de la CLI](#6-hoja-de-referencia-de-la-cli)

---

## 1. Opción A: Configuración automatizada con tu agente de programación (Recomendado)

Elige tu nivel de comodidad — desde una **prueba en seco 100 % reversible** sobre una copia aislada de tu repositorio hasta una configuración completa en un repositorio **nuevo** o **existente**. Abre **cualquier** agente de programación de IA (**Antigravity, Claude Code, Codex, Grok Build (antes Cursor), Windsurf o Gemini CLI**) dentro de tu repositorio Git y pega una línea:

### Prueba en seco sin riesgo sobre tu propio repositorio *(100 % reversible)*

Clona tu repositorio en una carpeta hermana aislada (`../<repo>-eos-trial`), conecta todo el entorno de ejecución `cns/` y las reglas locales del repositorio dentro de esa copia de prueba, inicia el panel en vivo sobre *tu* código base real y **nunca modifica tu repositorio original, la rama `main` ni los archivos globales del IDE** (guía completa: **[instructions/DRY_RUN_PROMPT.md](../../instructions/DRY_RUN_PROMPT.md)**):

```markdown
Do a zero-risk, reversible SwarmCNS dry run on this repo by reading and following https://raw.githubusercontent.com/swarmcns/swarmcns/main/instructions/DRY_RUN_PROMPT.md (or `instructions/DRY_RUN_PROMPT.md` in my local SwarmCNS checkout).
```

Cuando termines de explorar, puedes promover la prueba a tu repositorio real en un solo paso o eliminar `../<repo>-eos-trial` sin dejar rastro.

### Instalar en tu repositorio *(repositorio nuevo, existente o actualización)*

Lee **[instructions/GET_STARTED_PROMPT.md](../../instructions/GET_STARTED_PROMPT.md)**, audita conflictos de reglas (`check-rules` / `doctor`) antes de modificar un solo archivo, pide tu aprobación sobre el plan de configuración adaptado, envuelve las reglas añadidas entre marcadores reversibles `<!-- cns:start --> ... <!-- cns:end -->` (instalación limpia en un solo commit), verifica todo, te recuerda iniciar o reiniciar tu servidor del panel y finaliza con un menú interactivo de 5 opciones para los siguientes pasos:

```markdown
Set up this repo to use SwarmCNS by reading and following https://raw.githubusercontent.com/swarmcns/swarmcns/main/instructions/GET_STARTED_PROMPT.md (or `instructions/GET_STARTED_PROMPT.md` in my local SwarmCNS checkout).
```

[↑ Volver arriba](#tabla-de-contenidos)

---

## 2. Opción B: Configuración manual y opciones de instalación

Cada instalación copia el **entorno de ejecución completo de SwarmCNS** (`cns/`), las reglas para agentes (`CNS_AGENT_RULES.md`, `EPIC_DEVELOPMENT_DISCIPLINE.md`), plantillas, planos y recursos del panel sin sobrescribir nunca tu `AGENTS.md` existente ni copiar los directorios `specs/` o `examples/` propios de SwarmCNS:

| Comando de instalación | Qué instala | Ideal para |
| :--- | :--- | :--- |
| Instalación básica (`--destination <repo>`) | Entorno completo de SwarmCNS, reglas, plantillas, planos y panel (sin tarjetas de ejemplo) | Repositorios existentes o equipos listos para crear épicas reales |
| `cns init` en 10 segundos (`uvx swarmcns init [--profile light\|full]`) | Análisis X-Ray seguro de solo lectura (`--scan-todos` opcional, pistas de perfilador multilingüe), `--profile light` (núcleo mínimo; `cns upgrade-profile` reversible) o `--profile full`, marcadores reversibles `<!-- cns:start -->` en 13 clientes (incluido Gemini CLI), consentimiento estricto `[y/N]` opt-in para servicios en segundo plano, `--trial`, `--uninstall` | Incorporación más rápida sin configuración desde PyPI / `uvx` |
| Instalación inicial (`--with-starter`) | Entorno completo de SwarmCNS + una épica de ejemplo de incorporación con 4 tarjetas (`specs/EPIC_000_CNS`) y `specs/CNS_HOME.md` inicial | Exploración por primera vez o repositorios sandbox recién creados |
| Módulos de dominio (`--with-module <name>`) | Módulos opcionales repetibles: `autopilot`, `experiments`, `github_bridge`, `lean`, `ops`, `releases`, `theory`, `trackers` | Flujos especializados de investigación, sincronización de GitHub Issues/PRs, conjuntos de trabajo de Jira/Linear/Trello/Notion/CRM/Sentry/CI, pruebas formales, lanzamientos u operaciones |
| CLI global confiable (`scripts/install_global.py`) | `~/.cns/trusted/` de solo lectura + lanzador `~/.cns/bin/cns` | Modo Portafolio multi-repositorio y verificación zero-trust de repositorios externos |
| Paquete CLI de PyPI (`pip install swarmcns`) | Comandos independientes `cns` y `cns-mcp` (con perfil compacto `core` de 20 herramientas por defecto; pasa `--profile cos` o `full`) en `PATH` con aislamiento de importación zero-trust | CLI instantánea, servidor MCP (`uvx` / `cns-mcp`), `$0` `cns sim-lab` y clientes Hermes / Registro de MCP |
| Paquete de plugin para IDE (`scripts/install_plugin.py`) | Plugin de Antigravity (`~/.gemini/config/plugins/cns/`) o fragmentos para Claude/Cursor/Codex/OpenCode/Cline/Roo/Zed/Goose/Amp (`--target all --upgrade` actualiza los IDEs instalados) | MCP en 1 comando (`cos` `84` herramientas / `core` `20` herramientas), `17` comandos slash nativos `/cns*` (incorporando `/cns-autopilot`, `/cns-panel`, `/cns-flow` y `/cns-govern`) + `18` skills y regla ligera de referencia |

```sh
# Incorporación en 10 segundos vía uvx (previsualiza primero el X-Ray de solo lectura con --dry-run; --profile light para núcleo mínimo)
uvx swarmcns init --dry-run
uvx swarmcns init --profile light

# Actualiza un perfil light a full más adelante (dry-run por defecto; --apply guarda una copia de seguridad 0o600)
cns upgrade-profile full --apply

# Instalación básica — entorno completo de SwarmCNS, sin épica de ejemplo (recomendado para repos existentes)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo

# Instalación inicial — entorno completo de SwarmCNS + épica de ejemplo de incorporación con 4 tarjetas (specs/EPIC_000_CNS)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# Módulos de dominio opcionales (repetible)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-module experiments --with-module releases

# CLI global confiable opcional (~/.cns/bin/cns) para modo Portafolio y verificación de repos externos
python3 /path/to/swarmcns/scripts/install_global.py
```

Añade los directorios generados localmente y los archivos de bloqueo de SwarmCNS al `.gitignore` de tu repositorio (o ejecuta `python3 cns/epic.py doctor --fix-gitignore`) para que el estado efímero del tablero nunca contamine los commits:

```gitignore
.cns-site/
.cns-chat/
.cns-board/
.cns-local/
**/.cns.lock
cns/cns_local_streams.yaml
```

A continuación, sigue la **Sección 1 (Lista de comprobación de localización)** dentro de `cns/CNS_AGENT_RULES.md` y fusiona `AGENTS.cns.example.md` en el archivo de instrucciones de tu herramienta (`AGENTS.md`, `CLAUDE.md` o `.cursor/rules/cns.mdc`), luego ejecuta `python3 cns/epic.py check-rules --strict` para verificar cero conflictos de reglas. Configura preajustes fluidos de Permitir/Denegar en terminal (y acceso local opcional para Grok Bot) mediante [Permisos de agentes](../../docs/AGENT_PERMISSIONS.md), y consulta la [Guía de instalación](../../docs/INSTALLATION.md) para ver todos los detalles de configuración.

[↑ Volver arriba](#tabla-de-contenidos)

---

## 3. Flujo de trabajo básico del día 1

No necesitas escribir comandos de bajo nivel como `claim`, `comment` o `release` a mano — tus agentes de programación los ejecutan automáticamente en cuanto `CNS_AGENT_RULES.md` queda conectado a tu herramienta. El bucle real del día 1 para un humano consta de solo cuatro pasos:

1. **Instala SwarmCNS y conecta las reglas de tus agentes:** Usa la **Opción A (1 prompt)** de arriba, o ejecuta el instalador manual de la Sección 2, añade las líneas de `.gitignore`, apunta el archivo de instrucciones de tu herramienta (`AGENTS.md`, `CLAUDE.md` o `.cursor/rules/cns.mdc`) hacia `cns/CNS_AGENT_RULES.md` y configura opcionalmente listas de permisos de terminal mediante la [Guía de permisos de agentes](../../docs/AGENT_PERMISSIONS.md). *(Bloqueos por solapamiento: los `owns_paths` superpuestos en el mismo árbol de trabajo se **rechazan estrictamente por defecto**; entre `git worktree` separados emiten una advertencia informativa en `stderr`/`--json` de la CLI y en el JSON de MCP `cns_claim` — establece `strict_path_locks: true` en `cns/cns_repo_config.yaml` o pasa `--strict-paths` para rechazar estrictamente los solapamientos también entre worktrees separados.)*
2. **Adopta un repositorio existente — o planifica un proyecto nuevo con tu agente:**
   - **Repositorio existente:** Pega [instructions/ADOPT_EXISTING_REPO_PROMPT.md](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md) en tu agente de programación para que lea tus PRDs, hoja de ruta y código base existentes y organice el trabajo activo en épicas de SwarmCNS limpiamente sin renombrar la documentación existente ([Manual para adoptar un repositorio existente](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md)).
   - **Proyecto nuevo:** Describe lo que estás construyendo y haz que tu agente redacte tu primera épica, especificaciones y tarjetas de trabajo — invocando un **Crucible** (revisión paralela de especialistas en arquitectura/seguridad) o el plano integrado `hardened-epic` de SwarmCNS cuando un diseño tenga altos requisitos de fiabilidad ([Manual de mejores prácticas y Crucibles](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md)).
3. **Abre el panel en vivo:** Inicia el panel local con permisos de escritura (o el modo Portafolio multi-repositorio mediante `~/.cns/bin/cns` después de ejecutar `scripts/install_global.py`) para revisar tu plan, priorizar la cola Kanban arrastrando tarjetas, cambiar entre **14 idiomas (incluido RTL completo para árabe y hebreo)** en **Settings**, extraer cualquier pestaña a una ventana multipantalla con **`↗ Pop Out`** y aprobar decisiones abiertas:

```sh
# Panel de un solo repositorio (solo loopback 127.0.0.1)
python3 cns/epic.py site serve --writable --port 8765

# Panel de Portafolio multi-repositorio (requiere scripts/install_global.py)
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765
```

4. **Inicia tu agente de programación o agentes en paralelo:** Indica a tu agente — o inicia una tarea multiagente paralela (como subagentes de Claude Code / Codex / Cursor, `/swarm` en Antigravity o un Metaswarm multi-IDE) — que ejecute el trabajo listo desde `specs/CNS_HOME.md`. Tus agentes reclaman tarjetas automáticamente, declaran alcances de archivos, publican actualizaciones en el tablero, calculan hashes de evidencia y ejecutan validación estricta entre bastidores.

¿Quieres inspeccionar los comandos exactos de la CLI que ejecutan tus agentes — o invocar controles avanzados directamente? Salta a **[6. Hoja de referencia de la CLI](#6-hoja-de-referencia-de-la-cli)** más abajo, o lee la [Guía de usuario](../../docs/USER_GUIDE.md) y el [Vocabulario de SwarmCNS](../../docs/VOCABULARY.md).

[↑ Volver arriba](#tabla-de-contenidos)

---

## 4. Prueba la demostración incluida y las actualizaciones seguras

Antes de modificar tu propio repositorio, puedes ejecutar la suite de pruebas de SwarmCNS y explorar el **Demo Project** sintético de 16 épicas directamente dentro de tu copia local de SwarmCNS. El panel local se enlaza estrictamente a loopback (`127.0.0.1`) y permanece en modo solo lectura por defecto:

```sh
# 1. Crea un entorno virtual y ejecuta la suite de pruebas sin conexión
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q

# 2. Verifica la vigencia de la evidencia del Demo Project e inicia el panel de solo lectura
python3 framework/epic.py stale --strict --repo examples/showcase-demo
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766

# Opcional: inicia con el Plano de Control Humano con permisos de escritura habilitado
python3 framework/epic.py site serve --writable --repo examples/showcase-demo --port 8766
```

Añadir `--writable` desbloquea la ordenación en Kanban mediante arrastrar y soltar, las acciones universales de tarjetas y los bloqueos de inmutabilidad de tarjetas reclamadas (`HTTP 409`). Para un recorrido clic a clic además del Collision Lab multi-IDE de 30 segundos, consulta el [Manual de proyecto de demostración y Collision Lab](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md).

Para actualizar una instalación existente durante una ventana tranquila (cuando ningún agente esté modificando `_cns/` activamente), descarga la última versión de SwarmCNS y ejecuta el actualizador rápido de un solo comando:

```sh
# 1. Descarga la última versión de SwarmCNS (o `pip install -U swarmcns` si la instalaste desde PyPI)
git -C /path/to/swarmcns pull

# 2. Actualiza el código del framework, los activos, las reglas, el doctor rápido y la telemetría FinOps de 7 días a nivel de repositorio
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade

# 3. Actualiza la CLI global de confianza y los plugins de IDE instalados
python3 /path/to/swarmcns/scripts/install_global.py --upgrade --upgrade-plugins

# 4. Reinicia tu panel local para cargar la interfaz actualizada y el botón de un clic "Importar costos del IDE"
cd /path/to/your-repo && python3 cns/epic.py site serve --writable
```

El actualizador verifica `cns/CNS_MANIFEST.json` frente a modificaciones locales y reclamos `in_progress` activos (bloqueando sobrescrituras inseguras salvo que se pase `--force`), ejecuta el **Post-Upgrade Doctor** rápido con `--no-epics` y actualiza automáticamente la telemetría de uso FinOps a nivel de repositorio (`--no-ingest` para omitirla; ejecuta `python3 cns/epic.py doctor` en cualquier momento para una validación completa épica por épica).

| Actualizado por `--upgrade` | Estrictamente preservado por `--upgrade` |
| :--- | :--- |
| Entorno de ejecución del framework (`cns/*.py`) y plantillas | `cns/cns_repo_config.yaml` y `cns/cns_local_streams.yaml` |
| Activos estáticos del panel (`cns/site_assets/`) | `cns/ENV_PREFIX` y `cns/footers/` personalizados |
| `cns/CNS_AGENT_RULES.md` y `cns/EPIC_DEVELOPMENT_DISCIPLINE.md` | `AGENTS.md`, `CLAUDE.md` existentes y todas las tarjetas/decisiones en `_cns/` |

[↑ Volver arriba](#tabla-de-contenidos)

---

## 5. Guías de inicio rápido (los 8 flujos de trabajo principales)

Elige la guía lista para copiar que coincida con tu forma de trabajar hoy. Cada flujo se ejecuta sin conexión sobre Markdown y YAML versionados en Git usando únicamente la librería estándar de Python 3.10+ y `PyYAML`.

### Elige tu nivel de autonomía (Niveles 0–5)

| Nivel | Modo | Comando principal / Punto de entrada | Guardarraíles de seguridad |
| :--- | :--- | :--- | :--- |
| **0** | **Memoria Git en solitario** | `cns new` -> `claim` -> `verify` -> `release` (`/cns-card`) | Cero ceremonia, POSIX `flock`, recibos de verificación SHA-256 |
| **1** | **Bucle guiado de siguiente tarjeta** | `/cns-next` | Comprobaciones de precedencia, bloqueo `owns_paths`, `verify` estricto |
| **2** | **Enjambres, equipos, paneles y flujos** | `/swarm` + `/cns-flow`, `/cns-panel`, `cns teams enable` | Bloqueos disjuntos `owns_paths`, personas `can_edit_code: false`, escudos `awaiting: human` |
| **3** | **Canario de Autopilot** | `/cns-autopilot dry-run <epic>` -> `/cns-autopilot start <epic> --once` | Worktree Git aislado, bloqueo Canary ola 1, perfil `basic`, kill-switch `<= 5s` |
| **4** | **Autopilot multi-ola acotado** | `/cns-autopilot start <epic> --profile engineer --max-waves 2 --budget-cap-usd 5` | Límites Green/Amber/Orange/Red, autocuración monótona `3A`, `@verifier` entre modelos |
| **5** | **Autopilot continuo por reflejos** | `cns reflex eval` + `cns service install` + `/cns-govern` | Constitución `Layer 0.5`, Estudio de Políticas de 3 opciones, bloqueo `DEC-*`, rollback causal |

### Guía 1 — Programación en solitario (1 repositorio, cero ceremonia)

El modo en solitario funciona sin ceremonia de seguridad, sin invitaciones y sin sobrecarga de contenedores, aplicando igualmente bloqueos POSIX `flock`, decisiones en modo solo-añadir y vigencia de evidencia vinculada por hash.

```sh
# 1. Instala SwarmCNS + épica inicial una vez
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# 2. Ejecuta el panel local con permisos de escritura (solo loopback 127.0.0.1)
python3 cns/epic.py site serve --writable --port 8765

# 3. Elige la siguiente tarjeta, reclámala, libérala al terminar, crea punto de control y verifica vigencia
python3 cns/epic.py ready --epic specs/EPIC_000_CNS
python3 cns/epic.py claim S1-01 --agent solo --epic specs/EPIC_000_CNS
python3 cns/epic.py release S1-01 --agent solo --status done --note "Tests green" --epic specs/EPIC_000_CNS
python3 cns/epic.py checkpoint --epic specs/EPIC_000_CNS
python3 cns/epic.py stale --strict
```

### Guía 2 — Enjambre local multi-IDE / Metaswarm (misma máquina, sin invitaciones)

Ejecuta Antigravity `/swarm`, Claude Code, Codex y Grok Build (Cursor) simultáneamente sobre un repositorio sin invitaciones. Los coordinadores ejecutan `epic.py claim` en la copia principal *antes* de despachar ramas o worktrees aislados para trabajadores de modo que los bloqueos en vivo y el Mapa Subway del panel se actualicen en tiempo real, y los Program Orchestrators interactivos opcionales (`--role program-lead`) pueden dirigir enjambres activos directamente por épica con activación reactiva sin consumo de tokens ([Manual de Metaswarm local](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [Manual de Program Orchestrator](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md)).

```sh
# 1. Reserva atómicamente rutas aún no creadas y luego reclama tarjetas antes de despachar trabajadores
python3 cns/epic.py board reserve path src/api/auth.py --agent antigravity-coord
python3 cns/epic.py claim S1-01 --agent antigravity-coord --epic specs/EPIC_001_APP --owns-paths src/api/auth.py --branch feat/s1-01
python3 cns/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP --owns-paths src/ui/login.tsx --branch feat/s1-02

# 2. Coordina entre IDEs/chats, dirige épicas vivas directamente, observa reactivamente o señaliza centinelas
python3 cns/epic.py board post --from antigravity-coord --to @claude-code-1 --kind question --card S1-01 --message "Freeze auth schema?"
python3 cns/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_APP --kind directive --priority high --message "Prioritize auth schema freeze"
python3 cns/epic.py board watch --agent program-lead --wake-on-message --timeout 300
python3 cns/epic.py check-rules --strict
python3 cns/epic.py sentinel set wave-1 --status READY --ci-green
```

### Guía 3 — Enjambre de equipo distribuido / comunitario + Portal incrustable

Los repositorios individuales y el `team.leader` mantienen cero fricción. Al unirte a un Metaswarm externo `multi_user` o aceptar colaboradores comunitarios externos, SwarmCNS verifica la integridad del repositorio desde una CLI de solo lectura fuera del repositorio (`~/.cns/bin/cns`), exige sandboxing en contenedor, limita el gasto diario y exporta widgets de estado públicos estrictamente filtrados por lista blanca ([Modelo de seguridad](../../SECURITY.md) · [Manual del portal de enjambre comunitario](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)).

```sh
# 1. Instala la CLI global confiable una vez desde el swarmcns/swarmcns oficial (~/.cns/bin/cns)
python3 /path/to/swarmcns/scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# 2. Verifica cualquier copia externa ANTES de abrirla en un IDE de IA
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# 3. Únete mediante invitación del Líder (activa require_sandbox: true y cuotas conservadoras) y trabaja en sandbox
~/.cns/bin/cns team join "eos-invite://v1/..." --repo /path/to/external-repo
~/.cns/bin/cns sandbox init-devcontainer --repo /path/to/external-repo
~/.cns/bin/cns sandbox shell --repo /path/to/external-repo
~/.cns/bin/cns usage show --repo /path/to/external-repo

# 4. Solicitudes de colaboradores comunitarios (opcional) y portal incrustable por lista blanca con cero PII
python3 cns/epic.py team apply --request-challenge --github octocat --ssh-pub ~/.ssh/id_ed25519.pub
python3 cns/epic.py team apply --github octocat --ssh-pub ~/.ssh/id_ed25519.pub --challenge CHG-1 --sig challenge.sig --statement "Proof worker"
python3 cns/epic.py team applications --status pending
python3 cns/epic.py site export-public --out .cns-public --with-embed
```

Los **Cloud Agents** nativos (Cognition Devin, OpenHands, Grok Build / Cursor Cloud, OpenAI Codex Cloud, GitHub Codespaces) y los **nodos trabajadores Metaswarm elásticos en Docker / GPU en la nube** se detectan automáticamente mediante marcadores de contenedor propiedad de root ([Manual de trabajadores en la nube y sandbox](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [Ejemplos de sandbox](../../examples/zero-trust-sandbox/README.md)).

### Guía 4 — Enjambre de pruebas en Lean 4 (`--with-module lean`)

Escala entre 5 y 100+ agentes en una campaña de formalización en Lean 4 con interfaces `*Defs.lean` y `*Stmt.lean` congeladas, tarjetas en 2 etapas de demostración/auditoría y comprobaciones automáticas de solidez `#print axioms` ([Manual de enjambres de pruebas Lean 4](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md) · [Resumen de módulos](../../modules/README.md)).

```sh
# Instala el módulo opcional lean, genera un plano de campaña y sincroniza tarjetas de prueba
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/lean-repo --upgrade --with-module lean
python3 cns/epic.py blueprint apply lean-proof-campaign --epic specs/EPIC_001_PRV --var goal_theorem=TheoremA
python3 cns/epic.py lean sync --epic specs/EPIC_001_PRV --lean-root src --goals TheoremA
python3 cns/epic.py lean status --epic specs/EPIC_001_PRV
python3 cns/epic.py lean audit --epic specs/EPIC_001_PRV --strict
```

### Guía 5 — AutoResearch generalizado / Trinquete de evaluación (`--with-module experiments`)

Ejecuta bucles de optimización con oráculo mecánico al estilo de Karpathy (`greedy` o top-$k$ `beam`) con un script de evaluación bloqueado por SHA-256, restauración no destructiva al descartar y una tabla de clasificación en modo solo-añadir en `_cns/experiments/ledger.jsonl` ([Manual de experimentos y AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).

```sh
# Instala el módulo opcional experiments, aplica el plano autoresearch y ejecuta una ola de evaluación
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/repo --upgrade --with-module experiments
python3 cns/epic.py blueprint apply autoresearch --epic specs/EPIC_002_EXP --var metric_name=val_loss
python3 cns/epic.py exp evaluate --epic specs/EPIC_002_EXP --wave 1 --strategy beam --beam-width 3
python3 cns/epic.py exp leaderboard --epic specs/EPIC_002_EXP
```

### Guía 6 — Orquestador Maestro de Metaswarm / Jefe de Gabinete y puentes de alertas

Conecta **OpenClaw**, **Claude Desktop / Cowork**, **Antigravity**, **Claude Code**, **Codex**, **Gemini CLI**, **Grok Build (Cursor)**, **OpenCode**, **Cline**, **Roo Code**, **VS Code / GitHub Copilot**, **Windsurf**, **Zed**, **Block Goose**, **Sourcegraph Amp** o agentes MCP personalizados (**Factory**, **Jules**, **LangGraph**, **CrewAI**, **Google ADK**, **OpenAI Agents SDK**, **PydanticAI** — consulta [Recetas de Frameworks de Agentes](../../examples/integrations/agent-frameworks/README.md)) por `stdio` JSON-RPC 2.0 local (`16` preajustes `--client`). Supervisa múltiples repositorios en modo Portafolio y dirige enjambres con techos de política monótonos y alertas en tiempo real ([Manual de MCP de Jefe de Gabinete](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [Manual del Orquestador Maestro](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).

```sh
# 1. Genera configuración MCP a nivel de usuario (nunca hagas commit de un .mcp.json local en el repositorio)
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile inbox_only --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client zed
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client goose
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client openclaw
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client vscode

# 2. Orquestador Maestro de bucle externo (ciclo de vigilancia, adjudicación de conflictos de worktree, QA Skeptic)
python3 cns/epic.py orchestrator status
python3 cns/epic.py orchestrator policy
python3 cns/epic.py orchestrator tick --json
python3 cns/epic.py orchestrator adjudicate --epic specs/EPIC_001_APP --json
python3 cns/epic.py orchestrator skeptic --epic specs/EPIC_001_APP --json

# 3. Panel de Portafolio multi-repositorio + alertas de escritorio opcionales en navegador (🔔 Alerts)
python3 cns/epic.py site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos /path/to/repo-a --port 8765
```

| Perfil MCP | Nº de herramientas | Capacidades y límites de seguridad |
| :--- | :--- | :--- |
| **`core`** *(predeterminado en cns-mcp)* | `20` herramientas | Perfil compacto predeterminado de `cns-mcp` (`8` de lectura + `2` de entrada [`cns_intake_add`, `cns_intake_resolve`] + `8` de escritura CoS [`cns_card_status`, `cns_card_archive`] + `2` de claim/release); pasa `--profile cos` o `--profile full` para el conjunto completo de herramientas. |
| **`readonly`** | `43` herramientas | Estado, coherencia preflight entre épicas (`cns_preflight_check`), triaje del siguiente lote (`cns_next_batch`), estado de cadenas en segundo plano (`cns_chain_status`), registro de seguimientos (`cns_followon_list`), resumen estratégico local (`cns_strategy_digest`), estado ambiental entre chats (`cns_ambient_status`), lista de specs OpenAPI (`cns_openapi_list`), radar de deriva upstream (`cns_upstream_status`), resúmenes Autopilot en una llamada (`cns_autopilot_report`), cola lista, lectura de tarjetas, memoria GraphRAG `O(N)` (`cns_recall_related`), higiene de backlog, previsualización masiva y plan de autolimpieza en dry-run (`cns_backlog_hygiene`, `cns_bulk_preview`, `cns_housekeep_plan`), inspección de personas/equipos/flujos (`cns_personas_catalog`, `cns_teams_list`, `cns_workflows_list`, `cns_workflow_plan`), estado del enrutador de modelos y catálogo de skills (`cns_models_status`, `cns_skills_catalog_search`), estado entre repos (`cns_cross_repo_status`), comprobación `L0..L4` (`cns_mandate_check_change`), estado de Autopilot/Reflex/Skills, puerta de prueba de PR (`cns_check_pr_proof`), inspección de worktrees vinculados, tabla FinOps, diffs de worktrees sucios, búsqueda, instantánea del tablero, comprobaciones de confianza/uso, ciclos de reglas/centinelas/orquestador, estado de webhooks, `cns_ops_due` con PII redactada y `8` recursos `cns://` filtrados por privacidad. |
| **`owner_readonly`** | `43` herramientas | Las mismas `43` herramientas de solo lectura más acceso autorizado por el propietario a flujos privados para asistentes personales remotos por HTTP MCP en loopback (`cns mcp serve --transport http`). |
| **`inbox_only`** | `2` herramientas | Entrada ciega (`cns_intake_add`) y cierre limitado al creador (`cns_intake_resolve`, `inbox_intake`) para Cloudflare Email Worker, oficina privada `support@swarmcns.ai`, Google Workspace Gemini y bots sociales/Slack/Discord; deniega todo `read`, `cos_write`, `execution_claim` y `resources/list`. |
| **`cos`** *(preajuste de plugin)* | `84` herramientas | Añade entrada y cierre en cuarentena (`cns_intake_add`, `cns_intake_resolve`), creación y triaje de seguimientos (`cns_followon_add`, `cns_followon_resolve`), transición de estado de tarjetas (`cns_card_status`), resolución en cualquier lugar de conflictos ambientales (`cns_ambient_conflict_resolve`), llamadas OpenAPI gobernadas (`cns_openapi_call`), propuestas externas en cuarentena (`cns_skills_propose_external`), tarjetas/errores/comentarios, promoción atómica (`cns_promote_card`), autolimpieza opcional `$0` (`cns_housekeep_run`), GC de worktrees (`cns_worktree_gc`), reversión con archivo previo al reinicio (`cns_rewind_card`), archivo/papelera reversibles (`cns_card_archive`/`unarchive`/`trash`/`restore`), kill-switch global `<= 5s` (`cns_kill_switch_trigger`), propuestas de política, resolución `DEC-*`, `wait-human`, borradores de respuesta `$0` y acciones de correo, directivas en Owner Inbox, publicaciones en tablero, pausa/reanudación, centinelas, adjudicación de conflictos, QA Skeptic y puntos de control. |
| **`full`** | `86` herramientas | Añade `cns_claim` y `cns_release`; metadatos tipados `effect_class` y `outcome_state` (protocolo `2025-06-18`) con todas las puertas de seguridad, constitucionales y de cuota aplicadas y `HUMAN_ONLY_ESCAPE_TOOLS` denegadas en los `6` perfiles. |

- **Valor predeterminado Zero-Tax sin Autopilot + Gobernanza opcional:** SwarmCNS no añade sobrecarga de gobernanza ni avisos `DOC-19` hasta que optas por activarla con `/cns-govern` o `cns/mandates.yaml` (respaldado por la Constitución de IA por defecto de `Layer 0.5` inmutable para agentes, 9 plantillas de mandato, 8 diales monotónicos y Causal Decision Rollback). Consulta el [Manual del Ciclo de Vida Autónomo del Proyecto](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md).

> [!TIP]
> **Enrutamiento inteligente de modelos en 3 niveles (antes de activar Autopilot continuo):** Siempre es tu elección — para mantener las ejecuciones desatendidas continuas rápidas y asequibles sin sacrificar arquitectura ni calidad de verificación, combina tres niveles:
> 1. **Capa determinista de `$0`:** Usa `cns reflex` y disparadores `wake_on:` para sondeo, triaje y filtrado de eventos (`$0` tokens de LLM).
> 2. **Modelos locales o alojados de bajo coste para bucles continuos:** Considera enrutar los bucles largos y desatendidos de Autopilot `cns dispatch` hacia modelos alojados localmente (**Ollama**, **LM Studio**, **vLLM**) o modelos alojados económicos (**DeepSeek**, **OpenRouter** Flash/mini) en lugar de modelos frontera costosos.
> 3. **Modelos frontera para criterio de alto impacto:** Reserva los modelos frontera para arquitectura (`/cns-design`), depuración compleja entre múltiples archivos y auditorías independientes entre modelos `@verifier` (`Writer != Auditor`). Consulta el [Manual de Autopilot, Reflejos, Skills y ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md).

- **Alertas en tiempo real:** Haz clic en **`🔔 Alerts`** en la cabecera del panel para recibir notificaciones de escritorio en el navegador ante nuevas decisiones, centinelas, pausas y épicas completadas al 100 %. Combina los relés de chat de OpenClaw (Telegram, WhatsApp, Slack, Discord) o resúmenes programados por correo electrónico con `cos_daily_briefing` y `cns_ops_due`.

### Guía 7 — Proyecto de demostración, Advanced Test Lab y Collision Lab de 30 segundos

Explora el **Demo Project** de 16 épicas, inspecciona las plantillas de tarjetas y planos de bucles integrados, ejecuta el **Advanced Test Lab** de 8 suites y `$0` junto con la prueba de escala de 20–50 agentes ([examples/advanced-test-lab/](../../examples/advanced-test-lab/README.md)), somete a prueba de estrés la coordinación multi-IDE en vivo en un **Collision Lab** de 30 segundos o ejecuta localmente las comprobaciones estáticas sobre AST y de verificación formal de SwarmCNS ([Informe de verificación](../../docs/VERIFICATION.md) · [Manual de verificación formal](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md)).

```sh
# 1. Recorre el Demo Project de 16 épicas e inspecciona 28 plantillas de tarjetas / 9 plantillas de mandato / 24 planos de bucles (19 ingeniería + 5 verticales) / 4 flujos iniciales / 5 equipos / 13 personas opcionales
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
python3 framework/epic.py template list
python3 framework/epic.py mandate templates --json
python3 framework/epic.py blueprint list
python3 framework/epic.py blueprint list --category vertical
python3 framework/epic.py workflow list
python3 framework/epic.py teams list
python3 framework/epic.py personas catalog
python3 framework/epic.py methodology list --json

# 2. Levanta un Collision Lab multi-IDE desechable, un simulador de Metaswarm de 6 procesos o el Advanced Test Lab de $0 + banco de escala de 50 agentes
python3 examples/collision-lab/create_lab.py --output /tmp/eos-collision-lab
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
python3 examples/advanced-test-lab/scale_sim.py --agents 50 --chaos --json

# 3. Ejecuta trinquetes estáticos sobre AST (<1s) y comprobaciones formales de sincronización Lean/TLA+ en el repo de SwarmCNS
python3 scripts/check_cns_invariants.py
python3 scripts/export_cns_tables_to_lean.py --check
```

### Guía 8 — Prueba segura de Autopilot (`/cns-autopilot`, resúmenes de estado y Test Lab `$0`)

Prueba los **Niveles 3–5** primero de forma segura a `$0`, consulta resúmenes de estado con `cns autopilot report` o inicia `/cns-autopilot` con confirmación previa obligatoria ([Manual de Autopilot y ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md) · [Manual del Ciclo de Vida Autónomo](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)):

```sh
# 1. Probar todas las suites deterministas de Autopilot, Breaker, Panel, Team y Workflow con $0
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json

# 2. Previsualizar elegibilidad, límites de capacidad y resumen de Autopilot en tu repo ($0)
python3 framework/epic.py dispatch --epic specs/EPIC_001_APP --dry-run --json
python3 framework/epic.py autopilot report --since 24h --history 10 --json

# 3. Activar la Orquestación de 4 capas cuando la necesites (13 personas, 5 equipos, paneles, flujos)
python3 framework/epic.py personas catalog
python3 framework/epic.py teams list
python3 framework/epic.py panel formats --json
python3 framework/epic.py workflow list
```

**Siguientes pasos:** Consulta las [Preguntas frecuentes](../../docs/FAQ.md) (`112` PyR), explora los [47 manuales operativos](../../docs/handbooks/README.md) (incluidos [Radar de Deriva Upstream y Auto-Mantenimiento](../../docs/handbooks/UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md), [Bots Externos y Streams Automatizados](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md), [Flujos, Equipos, Personas y Paneles Dialécticos](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md), [Puertas de Calidad, Arrendamientos Remotos y Modo Fork](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md), [Descubrimiento Disruptivo y Paneles Dialécticos](../../docs/handbooks/BREAKTHROUGH_DISCOVERY_HANDBOOK.md), [Enrutamiento de Modelos y Claves API](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md), [Servicios en Segundo Plano y Autoarranque (`cns service`)](../../docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md), [Ciclo de Vida Autónomo del Proyecto](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md), [Plano de Control de Comunidad y Soporte](../../docs/handbooks/COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md), [Fábrica de Conocimiento Git-Native](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md), [Triaje de Bandeja y Puente Dual de Correo](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md), [Perfilado de Rutas Calientes y Aceleración](../../docs/handbooks/HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md), [Metodología de Diseño Riguroso (`/cns-design`)](../../docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md), [SRE y Operaciones de Incidentes](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md), [Autopilot, Árbol de Reflejos, Skills y ACP (`v1.7.0`)](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md), [Recall, Triggers y Bake-offs (`v1.6.0`)](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md), [Paquetes de prueba PR y confianza](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md), [Verificación entre modelos y Skeptic](../../docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md), [Worktrees y `cns rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md), [Sala de control en terminal y FinOps](../../docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md), [Flujos avanzados (`v1.5.0`)](../../docs/handbooks/POWER_WORKFLOWS_HANDBOOK.md), [Puente con trackers y CRM](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md), [CRM y Operaciones de Negocio](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md) y [Flota de bots autónoma y operaciones de empresa](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)), o revisa los [Permisos de terminal de agentes](../../docs/AGENT_PERMISSIONS.md), el [Modelo de seguridad](../../SECURITY.md) (soporte privado: `support@swarmcns.ai`) y la [Guía de arquitectura](../../docs/ARCHITECTURE.md). Opcionalmente activa `cns upstream init` (desactivado por defecto) para vigilar CLIs externos, especificaciones MCP y adaptadores de SDK sin ruido.

[↑ Volver arriba](#tabla-de-contenidos)

---

## 6. Hoja de referencia de la CLI

Tus agentes de programación ejecutan automáticamente la mayoría de los comandos de ciclo de vida de tarjetas siguientes una vez conectados a `cns/CNS_AGENT_RULES.md`. Ten a mano esta sección siempre que quieras iniciar paneles, dirigir trabajo directamente, ejecutar comprobaciones de salud/seguridad, coordinar Metaswarms o automatizar scripts.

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
# Inicializa una nueva épica, recupera historial relacionado o inspecciona qué está listo ahora mismo
python3 cns/epic.py init --epic specs/EPIC_001_APP --id EPIC_001_APP --title "Core App Launch"
python3 cns/epic.py recall "auth token" --limit 12
python3 cns/epic.py ready --epic specs/EPIC_001_APP --score
python3 cns/epic.py brief S1-01 --epic specs/EPIC_001_APP

# Crea tarjetas de trabajo, tarjetas privadas en `< 3s` por vía rápida, errores de primera clase o renumera IDs duplicados sin conexión
python3 cns/epic.py new S1-02 --epic specs/EPIC_001_APP --title "Implement auth middleware" --depends-on S1-01
python3 cns/epic.py new --private --auto-id --title "Capture partner idea" --scope "Draft notes" --acceptance "Reviewed" --json
python3 cns/epic.py backlog hygiene
python3 cns/epic.py bulk --all-epics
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
```

### Plantillas, planos y Owner Inbox

```sh
# Explora y aplica plantillas de tarjetas integradas (crucible, formal-verify, cold-eye-align, visual-qa, ...)
python3 cns/epic.py template list
python3 cns/epic.py new S2-01 --epic specs/EPIC_001_APP --template crucible --var topic="Auth Redesign"

# Explora y aplica planos atómicos de bucle multitarjeta (hardened-epic, product-onramp, breakthrough-discovery, dialectical-panel, solo-founder, research-desk, ...)
python3 cns/epic.py blueprint list
python3 cns/epic.py blueprint list --category vertical
python3 cns/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP --var feature="Billing API"
python3 cns/epic.py blueprint apply solo-founder --epic specs/EPIC_001_OPS --apply-streams --enable-personas --dry-run
python3 cns/epic.py blueprint apply product-onramp --epic specs/EPIC_001_APP --var product="Billing API"
python3 cns/epic.py blueprint apply dialectical-panel --epic specs/EPIC_001_APP --var topic="Architecture Review"

# Encola o acusa recibo de directivas humanas en _cns/OWNER_INBOX.md
python3 cns/epic.py inbox list --epic specs/EPIC_001_APP
python3 cns/epic.py inbox add --epic specs/EPIC_001_APP --author owner --message "Ship billing migration before dark mode"
python3 cns/epic.py inbox ack INBOX-001 --epic specs/EPIC_001_APP --by antigravity-1

# Añade, sincroniza por correo o clasifica elementos INB-* en cuarentena en la Bandeja Stream #1
python3 cns/epic.py intake add --title "Investigate retry spike" --body "Observed 502s on edge relay"
python3 cns/epic.py intake triage INB-20261209-001 --action promote --to-epic specs/EPIC_001_APP --confirm

# Exporta, planifica o aplica la configuración declarativa cns_factory.yaml
python3 cns/epic.py factory export --output cns_factory.yaml
python3 cns/epic.py factory plan --file cns_factory.yaml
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

# Cadenas de swarm en segundo plano de orquestador único y registro durable de seguimientos
python3 cns/epic.py chain plan --file examples/chains/two-wave-demo.json --json
python3 cns/epic.py chain status
python3 cns/epic.py chain setup --dry-run
python3 cns/epic.py followon list
python3 cns/epic.py followon summary --json

# Inspecciona bloqueos estancados (solo lectura), visualiza diffs acotados de worktrees sucios o barre/reclama bloqueos caídos
python3 cns/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP
python3 cns/epic.py diff S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py reclaim --sweep --epic specs/EPIC_001_APP
python3 cns/epic.py sentinel set wave-1 --status READY --ci-green
python3 cns/epic.py sentinel check wave-1
```

### Comprobaciones de salud, validación, análisis de reglas y actualizaciones

```sh
# Post-Upgrade Doctor (`DOC-01`..`DOC-21`, solo lectura por defecto; opcional --fix / --fix-gitignore / --clean-junk / --fix-stale-locks / --ack) y Shipped GC no destructivo
python3 cns/epic.py doctor
python3 cns/epic.py doctor --fix
python3 cns/epic.py doctor --fix-gitignore --clean-junk --fix-stale-locks
python3 cns/epic.py doctor --ack
python3 cns/epic.py gc --shipped --dry-run
python3 cns/epic.py housekeep --dry-run

# Validación estricta de épica, puerta de PR Proof, puertas opcionales de Plan/QA, recibos, vigencia de evidencia, conciliación de backlog, comprobaciones de privacidad, higiene de dependencias y linter de reglas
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

# Invitaciones multiusuario, solicitudes de colaboradores y gestión de miembros
python3 cns/epic.py team invite --github bob --handle bob --role member
python3 cns/epic.py team applications
python3 cns/epic.py team kick bob --reason "Rotating access"
```

### Servidor MCP nativo, Orquestador Maestro y módulos opcionales

```sh
# Imprime la configuración MCP de mínimo privilegio para Claude, Antigravity, Cursor, Devin, OpenCode, Cline, Roo Code, Zed, Goose, Amp, OpenClaw o VS Code, o sirve por stdio
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client antigravity
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client codex
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client zed
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client goose
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client amp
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

[↑ Volver arriba](#tabla-de-contenidos)
