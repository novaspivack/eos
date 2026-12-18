<!-- cns-i18n-source: README.md -->
<!-- cns-i18n-source-sha256: 9263d140bda8c86e5fa53ba9f3bfefc81afca5f96827f28c917c99cd81f8e17d -->
<!-- mcp-name: ai.swarmcns/swarmcns -->
![SwarmCNS (CNS) — AI 코딩 에이전트를 위한 중앙 신경계](../../docs/images/swarmcns-cover.png)

# SwarmCNS™ (CNS): Fair Source, Git 네이티브 AI 에이전트 중앙 신경계

[![CI](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml/badge.svg)](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/swarmcns/swarmcns)](https://github.com/swarmcns/swarmcns/releases/latest)
[![PyPI](https://img.shields.io/pypi/v/swarmcns)](https://pypi.org/project/swarmcns/)
[![License: Fair Source (FSL-1.1-Apache-2.0)](https://img.shields.io/badge/License-FSL--1.1--Apache--2.0-blue.svg)](../../LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](../../requirements.txt)
[![GitHub stars](https://img.shields.io/github/stars/swarmcns/swarmcns?style=flat)](https://github.com/swarmcns/swarmcns/stargazers)
[![Verified by SwarmCNS](https://github.com/swarmcns/swarmcns/actions/workflows/cns-pr-proof.yml/badge.svg)](https://github.com/swarmcns/swarmcns)
[![Follow @swarmcns on X](https://img.shields.io/badge/X-@swarmcns-000000?logo=x&logoColor=white)](https://x.com/swarmcns)
[![Follow @novaspivack on X](https://img.shields.io/badge/X-@novaspivack-000000?logo=x&logoColor=white)](https://x.com/novaspivack)

어떤 코딩 에이전트에서든 *"card this in your CNS"*라고 말해 보세요 — **SwarmCNS™ (`CNS`)**(`pip install swarmcns`, CLI: `cns` / `swarmcns`)는 이미 비용을 지불해 사용 중인 AI 코딩 에이전트들을 채팅, IDE, 머신 너머로 순수 Git 파일 안에서 연결합니다. 모델과 IDE가 **두뇌**라면 SwarmCNS는 이를 잇는 **중앙 신경계(CNS)**로서 클라우드 서버·DB·API 키 없이 영구 **기억**, 실시간 **신경 및 감각**, `$0` **안전 반사**, 그리고 선택형 **고차 오케스트레이션**을 제공합니다.

[빠른 시작](QUICKSTART.ko.md) · [설치 및 플러그인](../../docs/INSTALLATION.md) · [CLI 레퍼런스](../../docs/CLI_REFERENCE.md) · [대시보드 투어](../../docs/DASHBOARD_TOUR.md) · [플랫폼 아키텍처 맵](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [비교 매트릭스](../../docs/COMPARISON_MATRIX.md) · [핸드북 (47개 가이드)](../../docs/handbooks/README.md) · [FAQ (112 문답)](../../docs/FAQ.md) · [보안 모델](../../SECURITY.md) · [검증 기록](../../docs/VERIFICATION.md)

**X 팔로우:** **[@swarmcns](https://x.com/swarmcns)** · **[@novaspivack](https://x.com/novaspivack)** | **Star·등록·구독:** **[GitHub Star](https://github.com/swarmcns/swarmcns)** · **[updates.swarmcns.ai](https://updates.swarmcns.ai)** ([공지 Atom](https://updates.swarmcns.ai/feed.atom) · [릴리스 Atom](https://github.com/swarmcns/swarmcns/releases.atom) · [Discussions](https://github.com/swarmcns/swarmcns/discussions))

*언어: 🇺🇸 [English](../../README.md) · 🇨🇳 [简体中文](README.zh-CN.md) · 🇯🇵 [日本語](README.ja.md) · 🇰🇷 **한국어** · 🇪🇸 [Español](README.es.md) · 🇧🇷 [Português](README.pt-BR.md) · 🇩🇪 [Deutsch](README.de.md) · 🇫🇷 [Français](README.fr.md)* *(대시보드 UI는 아랍어·히브리어 RTL 포함 **14개 언어** 지원)*

*AI 코딩 에이전트용: 전체 1회 스캔 맵은 [`llms.txt`](../../llms.txt)를 읽으세요.*

---

## 라이브 대시보드 및 비주얼 투어

제로 CDN 로컬 대시보드를 실행하세요(`cns ui` 또는 16개 에픽 **Demo Project**용 `python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766`):

![SwarmCNS 라이브 대시보드 개요](../../docs/images/dashboard-overview.png)

<table>
  <tr>
    <td width="50%">
      <img src="../../docs/images/dashboard-kanban.png" alt="칸반 및 카드 작업">
      <br><b>칸반 및 카드 작업</b> — 드래그 우선순위 큐, 파일 범위 잠금, 실시간 카드 액션.
    </td>
    <td width="50%">
      <img src="../../docs/images/dashboard-board.png" alt="크로스 IDE Metaswarm 보드 및 프레즌스">
      <br><b>크로스 IDE Metaswarm 보드 및 프레즌스</b> — 멀티 IDE 세션, 예약, 스레드 핸드오프.
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="../../docs/images/dashboard-autopilot.png" alt="선택형 Autopilot v2 및 킬 스위치">
      <br><b>선택형 Autopilot v2 및 킬 스위치</b> — 경계 자율 웨이브, 예산 구간, <code>&lt;= 5s</code> 전역 중지.
    </td>
    <td width="50%">
      <img src="../../docs/images/dashboard-knowledge.png" alt="지식 그래프 및 GraphRAG 리콜">
      <br><b>지식 그래프 및 GraphRAG 리콜</b> — 결정·명세·코드를 잇는 353노드 대화형 그래프.
    </td>
  </tr>
</table>

20개 이상의 전체 스크린샷은 **[대시보드 투어(`docs/DASHBOARD_TOUR.md`)](../../docs/DASHBOARD_TOUR.md)**에서 확인하세요.

---

## 왜 SwarmCNS가 필요한가

Antigravity, Claude Code, Codex, Cursor의 내장 스웜은 일회성이며 단일 채팅창 안에 갇혀 있습니다. 생물학적 **중앙 신경계**처럼 SwarmCNS는 네 가지 계층으로 모든 에이전트를 연결합니다: **기억**(채팅 초기화에도 유지되는 Git 네이티브 에픽·카드·결정·로컬 GraphRAG), **신경 및 감각**(크로스 IDE Metaswarm 보드, 원자적 잠금, X·이메일·CRM·지원을 감시하는 외부 봇), **`$0` 안전 반사**(결정론적 리플렉스, Layer 0.5 AI 헌법, 정체/루프 차단기, 독성 카드 격리, `<= 5s` 킬 스위치, 선택형 `$0` 자가 정리), 그리고 **선택형 고차 오케스트레이션**(Autopilot v2, 전문가 팀 및 페르소나, 조합형 재귀 워크플로우, 변증법 패널 / Crucibles, 순수 YAML 블루프린트, FinOps — 선택 전까지 의식 없는 경량 코어).

이 계층들이 실전 멀티 에이전트 개발의 7가지 난제를 해결합니다:

- **컨텍스트 부패 및 세션 기억 상실:** 채팅 초기화나 압축으로 아키텍처 결정과 제약이 사라집니다 — `DECISIONS.md`, GraphRAG `cns recall`, `cns rewind` 부정 메모리를 Git에 영구 보존합니다.
- **에이전트 충돌 및 브랜치/워크트리 드리프트:** 병렬 세션이 같은 파일을 덮어쓰지 않도록 원자적 카드 점유, 동일 작업 트리 내 `owns_paths` 기본 강제 거부(또한 `strict_path_locks: true` / `--strict-paths`로 별도 워크트리 간 겹침도 강제 거부), 연결된 워크트리, `ForkedSessionError` 펜싱으로 사전에 차단합니다.
- **검증 없는 "가짜 완료" 주장:** 수정 후 테스트 재실행 없이 완료를 선언하지 못하도록 `Owned Files SHA-256` 검증 영수증, 블라인드 Holdout, `Writer != Auditor` 교차 모델 검토를 강제합니다.
- **비용 폭주 및 침묵 정체 루프:** 실패 루프에서 토큰을 낭비하거나 중간에 멈추는 에이전트를 재시도 차단기, 예산 상한, 독성 카드 격리, 정체 워치독으로 즉시 차단합니다.
- **클라우드 DB 및 단일 벤더 IDE 종속:** SaaS나 단일 하네스에 갇히지 않고 서버·DB·API 키 없는 순수 Git 파일로 100% 동작합니다.
- **기억을 공유하지 못하는 분산된 외부 봇:** X, 이메일, CRM, 지원 봇을 격리된 인테이크 스트림과 구조화된 핸드오프로 통합합니다.
- **인간 소유 안전 가드레일 부재:** 에이전트가 수정할 수 없는 `Layer 0.5` AI 헌법, `<= 5s` 전역 킬 스위치, Fail-closed `PRIV-06` 로컬 프라이버시를 적용합니다.

호스티드 팩토리 및 다른 프레임워크와의 비교는 **[비교 매트릭스(`docs/COMPARISON_MATRIX.md`)](../../docs/COMPARISON_MATRIX.md)**를 참조하세요.

---

## 핵심 혁신 기능

- **순수 Git 기반 크로스 IDE Metaswarm 및 앰비언트 탐색:** Claude Code, Codex, Antigravity, Cursor(Grok Build), Gemini CLI, OpenClaw를 하나의 저장소에서 동시에 조율하며 **앰비언트 교차 채팅 탐색**, 편집 전 충돌 협상 및 단일 대변인 중재(`cns ambient`)를 제공합니다 — 서버·DB·API 키 불필요([로컬 Metaswarm 핸드북](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
- **형식 검증과 라이브 테스트 랩으로 입증된 안정성:** 20~50개의 동시 에이전트에 의도적인 정체, 잠금 경합, 독성 카드, 웨이브 중간 킬 스위치를 주입해도 **점유 손실 0건, 상태 손상 0건, `<= 5s` 강제 정지, `<40ms` p95 지연**을 유지했습니다(Autopilot 테스트 랩 `8/8` 스위트, `cns sim-lab`). 프롬프트 수준의 기대가 아닌 수학적 증명이 뒷받침합니다: **`78`개 `sorry` 제로 Lean 4 증명 모듈(`863`개 정리)**, **`13`개 TLA+ 모델(`26`개 구성, `299만+` 상태)**, `<1s` AST 래칫([docs/VERIFICATION.md](../../docs/VERIFICATION.md)).
- **단일 오케스트레이터 체인, 영속 후속 원장 및 선택형 오케스트레이션:** 단독 코딩에서는 제로 오버헤드로 시작하거나, 단일 오케스트레이터 채팅에서 멀티 스트림 **백그라운드 스웜 체인**(`cns chain`)을 실행하고 채팅·14개 언어 대시보드·**Autopilot v2** 전반에서 누락 없는 **후속 작업 원장**(`cns followon`)을 추적하세요. **`13`개 전문가 페르소나**, **`5`개 팀**, **조합형 워크플로우**(`/cns-flow`), **변증법 패널**(`/cns-panel`), **순수 YAML 블루프린트**(`24`개 루프: `19`개 엔지니어링 + `5`개 버티컬 / `28`개 템플릿), **Layer 0.5 AI 헌법**, 원격 Git CAS 리스, `$0` **자가 정리**(`cns housekeep`)도 함께 제공합니다([자율 라이프사이클 핸드북](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)).
- **로컬 GraphRAG 리콜, `<100ms` 검색 및 로컬 전략 브리프:** 로컬 SQLite FTS5 + Personalized PageRank(`cns recall`), 고속 검색(`cns find`), 풀 방식 로컬 전용 **전략 다이제스트**(`cns digest --strategy`)로 과거 수정·결정·모순을 즉시 조회합니다([지식 팩토리 핸드북](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md)).
- **코드를 넘어선 외부 봇·멀티 스트림 & OpenAPI 3.x 허브:** `cns_routing.yaml`, `cns_intake_add` / `cns_intake_resolve`, 기본 dry-run **거버넌스 적용 OpenAPI 3.x 브리지**(`cns openapi`), 서명된 웹훅으로 X·이메일·CRM·지원 알림을 격리된 워크플로우로 연결합니다([외부 봇 핸드북](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md)).
- **14개 언어 오프라인 대시보드, FinOps 및 컴팩트 MCP/ACP 서버:** 제로 CDN UI(아랍어/히브리어 RTL 포함 `14`개 로케일 × `2,731`개 UI 키, 서브웨이 맵, 체인·후속 작업 조종실, 지식 그래프 및 커버리지 보고서, 앰비언트 피어 충돌 해결기, 업스트림 드리프트 레이더), 실증 카드당 비용 FinOps, `cns_extensions` SPI, `cns acp serve`, **`86`개 MCP 도구**(기본 `core` `20`개 도구)([Chief of Staff MCP 핸드북](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)).
- **제로 트러스트 프라이버시(`PRIV-06`) 및 Fair Source 자유:** 4가지 프라이버시 포스처, OCI 샌드박스, `FSL-1.1-Apache-2.0` Core + `Apache-2.0` Edge — **개인·연구·기업 내부 사용 100% 무료**([SECURITY.md](../../SECURITY.md) · [docs/LICENSING.md](../../docs/LICENSING.md)).

---

## 빠른 시작 (60초)

macOS 또는 Linux의 **Git** 및 **Python 3.10+**(`PyYAML`)가 필요합니다.

```sh
# 1. PyPI에서 SwarmCNS CLI 및 MCP 서버 설치
pip install swarmcns

# 2. Git 저장소 초기화 (안전하고 되돌릴 수 있는 설정; 기본값 --profile light, 필요 시 --profile full)
cns init --repo .

# 3. 작업 카드 생성, 점유, 실제 테스트 검증 및 완료 릴리스
cns new S1-01 --epic specs/EPIC_001_APP --title "Implement auth"
cns claim S1-01 --agent agent-1 --epic specs/EPIC_001_APP --owns-paths src/auth.py
cns verify S1-01 --epic specs/EPIC_001_APP -- pytest -q
cns release S1-01 --agent agent-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP

# 4. 로컬 라이브 대시보드 실행 (127.0.0.1 루프백 전용)
cns ui
```

또는 **[시작 프롬프트](../../instructions/GET_STARTED_PROMPT.md)**를 아무 코딩 에이전트에 붙여넣으세요(복사본에서 먼저 테스트하려면 **[드라이런 프롬프트](../../instructions/DRY_RUN_PROMPT.md)**). 전체 설정과 플러그인·안전한 업그레이드는 **[QUICKSTART](QUICKSTART.ko.md)** 및 **[docs/INSTALLATION.md](../../docs/INSTALLATION.md)**를 참조하세요.

**지원 도구:** Claude Code · OpenAI Codex · Google Antigravity · Gemini CLI · Grok Build (Cursor) · OpenClaw · Cognition Devin · OpenCode · Cline · Roo Code · Windsurf · Zed · Block Goose · Sourcegraph Amp · VS Code / GitHub Copilot · Claude Desktop · Nous Research Hermes · LangGraph · CrewAI · Google ADK · OpenAI Agents SDK · PydanticAI · 모든 MCP / ACP 클라이언트.

---

## SwarmCNS 활용 방법

**기본은 경량 코어** — Level 0의 순수 Git 카드(`new` → `claim` → `verify` → `release`)로 시작하며 팀·워크플로우·패널·Autopilot·자가 정리는 모두 100% 선택 사항입니다:

- **솔로 빌더:** 의식 없는 Git 카드, 영구 `DECISIONS.md`, 워크트리, `cns rewind` 부정 메모리로 세션이 초기화되어도 맥락을 잃지 않습니다([사용자 가이드](../../docs/USER_GUIDE.md) · [워크트리 & `cns rewind` 핸드북](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md)).
- **멀티 IDE Metaswarm:** Antigravity `/swarm`, Claude Code, Codex, Cursor, Gemini CLI, OpenClaw를 한 저장소에서 충돌 없이 동시 실행합니다([로컬 Metaswarm 핸드북](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [보안 모델](../../SECURITY.md)).
- **팀, 워크플로우, 변증법 패널 & 블루프린트(선택형):** `5`개 팀(`core_delivery`, `research_lab`, `product_discovery`, `program_governance`, `design_studio`), `13`개 페르소나, 유한 재귀 워크플로우(`/cns-flow`), 하이브리드 변증법 패널(`/cns-panel`), `24`개 순수 YAML 블루프린트(`19`개 엔지니어링 + `5`개 버티컬 스타터 루프)를 조합하세요([워크플로우·팀·페르소나·패널 핸드북](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)).
- **외부 봇 허브(코딩 외 업무 통합):** 블라인드 쓰기 전용 `inbox_only` MCP(`cns_intake_add` / `cns_intake_resolve`)로 X, 이메일, CRM, 지원 알림을 격리 스트림으로 연결합니다([외부 봇 핸드북](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md) · [인박스 & 이메일 브리지](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md)).
- **선택형 Autopilot v2 및 `$0` 자가 정리:** 자율성 레벨 0~5에서 `cns dispatch`(`/cns-autopilot`, `cns autopilot report`, `cns_autopilot_report`)를 켜고 `Layer 0.5` 헌법, `<= 5s` 킬 스위치, `$0` `cns housekeep`으로 통제하세요. **[고급 테스트 랩](../../examples/advanced-test-lab/README.md)**(`python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json`)에서 `$0`로 안전하게 체험할 수 있습니다([자율 라이프사이클 핸드북](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md)).

### 자율성 레벨 선택 (Levels 0–5)

| 레벨 | 모드 | 주요 진입점 | 핵심 가드레일 |
| :--- | :--- | :--- | :--- |
| **0–1** | **솔로 Git 메모리 & 가이드 큐** | `cns new` → `claim` → `verify` → `release`, `/cns-next` | 제로 세레모니, POSIX `flock`, SHA-256 영수증 |
| **2** | **협업 스웜, 팀 & 패널** | `/swarm`, `/cns-flow`, `/cns-panel`, `cns teams` | 비중복 `owns_paths` 잠금, `13` 페르소나(`can_edit_code: false`), `awaiting: human` |
| **3–4** | **Autopilot 카나리 & 경계 멀티 웨이브** | `/cns-autopilot dry-run` → `start --once` / `--profile engineer` | 격리 워크트리, 예산 상한, `Writer != Auditor`, `<= 5s` 킬 스위치 |
| **5** | **리플렉스 기반 연속 Autopilot** | `cns reflex eval` + `cns service install` + `/cns-govern` | Layer `0.5` 헌법, `DEC-*` 차단, 인과적 롤백, `L4` 인간 전용 장벽 |

---

## 플랫폼 역량 한눈에 보기

| 역량 | SwarmCNS 제공 기능 | 자세히 보기 |
| :--- | :--- | :--- |
| **형식 검증 및 라이브 테스트 랩** | **78개 Lean 4 모듈**(`683` 공개 / `863` 전체 정리, `0 sorry`), **13개 TLA+ 모델**(`26` 구성, `299만+` 상태), `<1s` AST 래칫, `$0` **Autopilot 테스트 랩**(`8/8` 스위트, `36/36` 체크, `cns sim-lab`), **20~50 에이전트 규모 시뮬레이션**(이중 점유 `0`, 손상 `0`, 누락 `0`, `p95 <= 36ms`). | [docs/VERIFICATION.md](../../docs/VERIFICATION.md) · [형식 검증 핸드북](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) |
| **네이티브 MCP & ACP 서버** | 제로 의존성 `stdio` & 루프백 HTTP MCP(**`6`개 프로필·`86`개 도구**: 기본 `core` `20`, `readonly` `43`, `owner_readonly` `43`, `inbox_only` `2`, `cos` `84`, `full` `86`), `16` `--client` 프리셋, 에이전트 프레임워크 레시피(`LangGraph`, `CrewAI`, `Google ADK`, `OpenAI Agents SDK`), 네이티브 `cns acp serve`. | [Chief of Staff MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [MCP 프로필](../../docs/CLI_REFERENCE.md#least-privilege-mcp-profiles--tool-tiers) |
| **공식 IDE 플러그인 및 업그레이드** | **10개 IDE 생태계** 및 **6개 마켓플레이스**용 비충돌 **3계층 설치**(`17`개 `/cns*` 명령, `18`개 스킬, 상시 컨텍스트 부담 제로) 및 `<5s` `--upgrade`. | [docs/INSTALLATION.md](../../docs/INSTALLATION.md) · [IDE 플러그인 핸드북](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md) |
| **로컬 GraphRAG 리콜 & 고속 검색** | `0o600` SQLite FTS5 + 2-hop 그래프 리콜(`cns recall`) 및 `cns find`, `<100ms` 지연 증분 갱신, 엄격한 `PRIV-06` 프라이버시 분할. | [지식 팩토리](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md) · [리콜 핸드북](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md) |
| **모듈, 블루프린트 & `cns_extensions` SPI** | 경량 코어(`PyYAML` + 표준 라이브러리만) + `8`개 선택 모듈, `28`개 템플릿, `24`개 블루프린트(`19`개 엔지니어링 + `5`개 버티컬), `13`개 페르소나, `5`개 팀, `4`개 워크플로우, `47`개 운영 핸드북. | [아키텍처 맵](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [47개 핸드북](../../docs/handbooks/README.md) |

---

## `v2.5.2` 새로운 기능

- **강화된 비공개 참조 검사와 더 안전한 개인정보/감사 게이트(`v2.5.2`):** 카드의 모든 관계 필드에서 비공개 카드·에픽 참조를 검사하고, 정확한 비공개 ID를 찾아내며, CI 로그에는 비공개 ID 대신 짧은 `private-ref:` 코드를 표시합니다. 읽을 수 없는 설정 파일이나 잘리거나 얕은 Git 기록은 이제 조용히 통과하지 않고 차단되며, Git 훅은 실제로 커밋·푸시하는 내용을 검사합니다. 또한 `age` 키 마스킹이 더 안전해지고, 알 수 없는 공개 범위 값은 가장 엄격하게 처리되며, `ssh-keygen`은 NixOS와 Linuxbrew를 포함한 신뢰할 수 있는 시스템 경로에서만 찾습니다([`CHANGELOG.md#252--2026-12-18`](../../CHANGELOG.md#252--2026-12-18)).

### 최근 릴리스

- **네이티브 OpenCode 라이프사이클 훅, FinOps 캐시 적중률 및 자동 귀속, 옵트인 비용 자동 가져오기 및 상시 대시보드 서비스(`v2.5.1`):** 제로 의존성 TypeScript OpenCode 플러그인(`plugins/opencode-swarmcns/cns.ts`, `scripts/install_plugin.py --target opencode` 설치, `tool.execute.before` 카드 가드·실시간 `.cns-board/` 지시 및 후속 항목 주입·`cns doctor` `DOC-10`·`cns verify-repo` 공급망 감사)을 제공합니다. Antigravity·Claude Code·Codex 벤더별 정확한 프롬프트 캐시 적중률(`cns usage leaderboard --json` 및 14개 언어 대시보드 KPI/열, `2,731`개 키), 자동 IDE 세션/단일 클레임 창 귀속, `gemini-4-hydrogen-tiered-high` 등 계층형 Gemini 4 요금, 기본 OFF **Auto-Import IDE Costs** 설정, 루프백 전용 `cns site service install|uninstall|status|restart`(`launchd`/`systemd --user`, `~/.cns` 업그레이드 시 자동 재시작), 원격 전송 IP 고정 및 모바일 헤더 개선을 포함합니다([`CHANGELOG.md#251--2026-12-17`](../../CHANGELOG.md#251--2026-12-17)).

- **옵트인 제로 노이즈 업스트림 드리프트 레이더 및 단계적 자동 유지보수(`v2.5.0`):** 제로 의존성 외부 CLI, MCP 사양, IDE 통합 및 SDK 어댑터를 옵트인(기본 비활성)으로 감시하고 일반 릴리스 노이즈를 걸러 호환성 파괴·프로토콜·보안 드리프트만 중복 제거된 수신함 알림으로 생성합니다. `report_only`, `approve_pr`, 옵트인 `autopilot_patch` 모드 전반에서 엄격한 코어 경계 및 Lean 4(`78`개 모듈 / `683` 공개 / `863` 전체 정리) 게이트로 소비 저장소를 보호하며, 주간 격리 Live-SDK 카나리 CI(`LangGraph`, `CrewAI`, `Google ADK`, `OpenAI Agents SDK`), 읽기 전용 `cns_upstream_status` MCP 도구(총 `86`개 도구, `core=20` 유지), 14개 언어 대시보드 레이더 제어를 추가하고 Ubuntu CI 안정성을 개선했습니다([`CHANGELOG.md#250--2026-12-16`](../../CHANGELOG.md#250--2026-12-16) · [업스트림 드리프트 레이더 핸드북](../../docs/handbooks/UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md)).

- **커뮤니티 개선 — MCP `cns_claim` 겹침 경고, `strict_path_locks` 문서 강화 및 내보내기 `source_id` 스탬프(`v2.4.1`):** 워크트리 간 및 공유 추가 경로 겹침 경고를 MCP `cns_claim` 및 CLI `cns claim --json` 응답에 직접 표시하고 `strict_path_locks: true`를 강조하며, 내보내기 산출물에 `PRIV-06` 안전한 `source_id` 스탬프를 추가하고 macOS CI 속도를 개선했습니다([`CHANGELOG.md#241--2026-12-16`](../../CHANGELOG.md#241--2026-12-16)).

- **2단계 프리플라이트 정합 게이트, 라이트 도입, 스웜 사용성, 에이전트 프레임워크 연동 및 로컬 Devcontainer QA(`v2.4.0`):** `<200ms` 에픽 간 일관성 검사(`cns preflight` / MCP `cns_preflight_check`, 총 `85`개 MCP 도구, `core=20` 유지), 라이트/풀 온보딩(`cns init --profile light|full`, `cns upgrade-profile`, 조용히 닫을 수 있는 `cns hints`), 일일 활동 및 출처 도구(`cns today`, `cns find --since`, `cns knowledge coverage`, 출처 가중치 리콜, 리클레임 의도 트리아지, `reads_paths` + 옵트인 `cns stale --rerun`, CoW 워크트리 시딩, `shared_additive_paths` + 머지 드라이버 훅, 리베이스 중 웨이크 가드), 제로 코어 의존성 **LangGraph, CrewAI, Google ADK, OpenAI Agents SDK** 레시피([examples/integrations/agent-frameworks/](../../examples/integrations/agent-frameworks/README.md)), 임시 로컬 Docker/Colima Devcontainer QA(`cns qa-gate devcontainer`), 신규 Lean 4 행렬 `4`개(`77`개 모듈 / `674` 공개 / `854` 전체 정리, `0 sorry`)를 제공합니다([`CHANGELOG.md#240--2026-12-16`](../../CHANGELOG.md#240--2026-12-16)).
- **실사용 확인 기반 Hebbian GraphRAG 탐색 강화(`v2.3.3`):** 검색만으로 미방문 이웃을 자기 강화하던 에코 챔버를 제거하고 실제 공동 활성화와 사용 확인으로 전환했습니다 — 쿼리 시점 강화는 직접 매칭된 앵커-앵커 브리지에만 적용되며, 미방문 이웃은 15분 `PRIV-06` 분리 노출 창에 보관되어 실제 열람(`cns brief`, MCP `cns_card_read`, 대시보드 `/api/doc`) 또는 완료 시 인용(`cns release --status done`)될 때만 강화됩니다. 내부 앵커 전용 도우미는 `reinforce=False`를 전달하며 64-상태 신호 게이트를 Lean 4로 형식 증명했습니다([`CHANGELOG.md#233--2026-12-16`](../../CHANGELOG.md#233--2026-12-16)).
- **통합 Next-Batch 감사, 초안 vs 검토 완료 작업 노트 및 대시보드 업그레이드 배너(`v2.3.2`):** `cns next`(또는 `cns_next_batch` MCP)를 실행해 격리 인테이크·간편 등록 카드·미완료 후속 항목·마감 항목·초안·준비 작업을 아우르는 `$0` 저장소 전체 트리아지 배치(`tier1`/`tier2`/`tier3` Autopilot 정책 계층 지원)를 받고, `cns new --draft`, `cns review`, `cns recall --reviewed-only`로 미검토 에이전트 작업 노트를 구분하며, 14개 대시보드 로케일(`2,634`개 키) 전반에 오프라인 닫기 가능한 **What's New** 배너와 **Experiments** 하드웨어 플랫폼 필터를 제공합니다([`CHANGELOG.md#232--2026-12-15`](../../CHANGELOG.md#232--2026-12-15)).

- **유휴·계획 vs 실행 중 상태 구분, 기계식 후속 수집기 및 모바일 여백 개선(`v2.3.1`):** 앰비언트 피어를 `[running:<card>]` / `[editing:<paths>]` / `[idle]` 및 `(R running, E editing)` 카운트로 분류하고, CLI·`cns top`·14개 언어 대시보드에 파생 에픽 `execution_state`(`planned | idle | running | blocked | complete`)를 표시하며, `$0` `Stop` 훅 + `<50ms` `PreInvocation` 스위퍼 + `cns release --followon`으로 대화 후속 항목을 자동 수집하고 모바일 `#boardChainsFollowonsPanel` 하단 FAB 여백을 확보합니다([`CHANGELOG.md#231--2026-12-15`](../../CHANGELOG.md#231--2026-12-15)).
- **단일 오케스트레이터 백그라운드 스웜 체인, 영속 후속 원장 및 Hebbian GraphRAG(`v2.3.0`):** 단일 오케스트레이터 채팅에서 선언형 멀티 스트림 체인(`cns chain`)을 실행하고, 채팅·14개 언어 대시보드·Autopilot v2 전반에서 누락 없는 `cns followon` 기록을 추적하며, 프라이버시 분할 Hebbian 학습과 `0.20` 감쇠 하한으로 자주 탐색되는 GraphRAG 경로를 강화하고(`cns recall`), `5`가지 버티컬 블루프린트로 비엔지니어링 저장소를 시작하며, 로컬 전용 `$0` 전략 브리프(`cns digest --strategy`)를 생성하고, `70`개 Lean 4 모듈 / `13`개 TLA+ 모델로 검증합니다([`CHANGELOG.md#230--2026-12-14`](../../CHANGELOG.md#230--2026-12-14)).
- **실전 도그푸딩 강화, 원자적 자동 ID, `core` MCP `cns_card_status` 추가 및 `cns status --reopen`(`v2.2.4`):** 동시성 안전 `--auto-id` 잠금, 비공개 아닌 스트림용 프라이버시 전용 핀 해시, 통합 `--epic` 해석, `cns find --stream` v3 인덱스, `20`개 도구 `core` MCP 내 `cns_card_status`, 원커맨드 `cns status <ID> todo --reopen`([`CHANGELOG.md#224--2026-12-14`](../../CHANGELOG.md#224--2026-12-14)).
- **앰비언트 교차 채팅 탐색 및 거버넌스 OpenAPI 3.x 브리지(`v2.2.3`):** 단독 작업 무소음, 다중 IDE 편집 겹침 자동 협상(`cns_edit_guard.py`), 단일 대변인 에스컬레이션(`cns ambient`), 14개 언어 대시보드 해결기, 기본 dry-run REST 브리지(`cns openapi`)([`CHANGELOG.md#223--2026-12-14`](../../CHANGELOG.md#223--2026-12-14)).
- **제로 로스 `README.md` 개편 및 `llms.txt`(`v2.2.2`):** `docs/CLI_REFERENCE.md`, `docs/DASHBOARD_TOUR.md`, 통합 `docs/INSTALLATION.md`, 루트 [`llms.txt`](../../llms.txt), 7개 언어 `docs/i18n/README.*.md` 동기화([`CHANGELOG.md#222--2026-12-13`](../../CHANGELOG.md#222--2026-12-13)).
- **선택형 `$0` 자가 정리 및 Autopilot v2.2(`v2.2.0`–`v2.2.1`):** `576` 상태 Lean 4 게이트 보호 자동 정리(`cns housekeep`), `$0` 상태 요약(`cns autopilot report`), 4단계 에스컬레이션, 원격 Git CAS 리스, 자율성 레벨 0~5([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)).
- **업데이트 구독(`updates.swarmcns.ai`):** **[https://updates.swarmcns.ai](https://updates.swarmcns.ai)**에서 릴리스 알림과 Atom 피드를 구독하거나 **[CHANGELOG.md](../../CHANGELOG.md)**에서 전체 변경 이력을 확인하세요.

---

## 핵심 CLI (매일 쓰는 6개 명령)

| 명령 | 용도 |
| :--- | :--- |
| `cns ready --epic specs/EPIC_001_APP` | 선행 의존성이 모두 완료된 작업 카드 목록 확인 |
| `cns claim S1-01 --agent a1 --epic specs/EPIC_001_APP --owns-paths src/a.py` | 카드를 원자적으로 잠그고 소유 파일 경로 선언 |
| `cns verify S1-01 --epic specs/EPIC_001_APP -- pytest -q` | 위변조 방지 SHA-256 검증 영수증 기록 |
| `cns release S1-01 --agent a1 --status done --note "Tests green" --epic specs/EPIC_001_APP` | 잠금 해제 및 작업 완료 표시 |
| `cns recall "auth token" --limit 8` / `cns digest --strategy` | 로컬 GraphRAG 메모리 검색 또는 로컬 전용 전략 브리프 생성 |
| `cns chain status` / `cns followon list` / `cns doctor` | 백그라운드 스웜 체인, 후속 원장 또는 `DOC-01`..`DOC-21` 상태 점검 |
| `cns upstream status` / `cns upstream check --dry-run` | 노이즈 없이 옵트인 외부 생태계 감시 상태 점검 |

```sh
# 4개 명령으로 끝나는 일일 에이전트 루프(라이브 대시보드는 `cns ui`)
cns ready --epic specs/EPIC_001_APP
cns claim S1-01 --agent agent-1 --epic specs/EPIC_001_APP --owns-paths src/app.py
cns release S1-01 --agent agent-1 --status done --note "Tests green" --epic specs/EPIC_001_APP
cns checkpoint --epic specs/EPIC_001_APP

# 단일 오케스트레이터 체인, 영속 후속 작업, 로컬 전략 브리프 및 선택형 업스트림 레이더
cns chain status
cns followon list
cns digest --strategy
cns upstream status
```

모든 하위 명령, Metaswarm 보드, 샌드박스, MCP 플래그는 **[CLI 레퍼런스(`docs/CLI_REFERENCE.md`)](../../docs/CLI_REFERENCE.md)**를 참조하세요.

---

## Fair Source 라이선스, 개발 배경 및 커뮤니티

### Fair Source 라이선스 (`FSL-1.1-Apache-2.0` Core + `Apache-2.0` Edge)

- **개인, 학술, 연구 및 기업 내부 사용 100% 무료:** 개인, 스타트업, 대기업 모두 개인·상업용 저장소에서 SwarmCNS(`FSL-1.1-Apache-2.0`, `Copyright (c) 2026 Nova Spivack`)를 무료로 사용할 수 있으며, 2년 후 자동으로 **`Apache-2.0`**으로 전환됩니다([LICENSE](../../LICENSE) · [라이선스 가이드(`docs/LICENSING.md`)](../../docs/LICENSING.md)).
- **`Apache-2.0` 엣지 구성 요소:** 저장소에 연결되는 CI Action(`actions/cns-proof-check/`), IDE 플러그인(`plugins/`), 스킬, CI 템플릿(`examples/ci/`)은 **`Apache-2.0`** 라이선스를 따릅니다. *(구 명칭 `novaspivack/eos`의 `<= v1.10.x` 릴리스는 `AGPL-3.0-only`를 유지하며, 상용 OEM·호스티드 라이선스는 **[support@swarmcns.ai](mailto:support@swarmcns.ai)**로 문의하세요.)*
- **운영 경계:** SwarmCNS는 로컬 Git 네이티브 제어 평면입니다 — 개별 파일 쓰기는 POSIX `flock` + `fsync` 크래시 원자성을 보장하고, 다중 파일 체크포인트는 조정된 단일 쓰기 업데이트이며, 로컬 대시보드는 루프백(`127.0.0.1` / `localhost` / `::1`)에만 바인딩되고 `--writable` 없이 읽기 전용으로 실행됩니다([Architecture](../../docs/ARCHITECTURE.md) · [Security Model](../../SECURITY.md)).

### 개발 배경 및 멀티 에이전트 제작진

SwarmCNS는 Cursor, Claude Code, Codex, Antigravity를 넘나들며 약 **1,500만 줄의 에이전트 코드**를 작성한 실전 경험에서 태어났으며, 이후 SwarmCNS 자체로 멀티 IDE Metaswarm을 조율하며 개발되었습니다. **Nova Spivack**이 창시하고 유지보수하며 다음 에이전트들과 함께 구축되었습니다:

1. **Antigravity** — `v0.1`부터 `v2.5.2`까지 코어 Git 네이티브 CLI, MCP 서버, 로컬 대시보드, 선택 모듈, 형식 검증 스위트를 주도한 주 구축자 겸 Metaswarm 오케스트레이터.
2. **Claude Code** — 크로스 IDE 공동 개발, Theory & Reasoning 모듈 기여 및 멀티 세션 테스트.
3. **Codex** — 크로스 IDE 조율 테스트, CLI 개선 및 코드 리뷰.
4. **Grok Build (구 Cursor)** — 크로스 IDE 조율 테스트, 워크스페이스 통합 및 UI 반복 개선.

### 기여, 보안 및 커뮤니티

- **기여 및 보안 제보:** **[CONTRIBUTING.md](../../CONTRIBUTING.md)** 및 **[CLA.md](../../CLA.md)**에 따라 PR을 환영합니다. 보안 취약점이나 비공개 문의는 **[support@swarmcns.ai](mailto:support@swarmcns.ai)**로 보내주세요([SECURITY.md](../../SECURITY.md)).
- **Star, 등록 및 토론:** **[저장소 Star](https://github.com/swarmcns/swarmcns)** · **[updates.swarmcns.ai 등록](https://updates.swarmcns.ai)** · **[GitHub Discussions 참여](https://github.com/swarmcns/swarmcns/discussions)**.
