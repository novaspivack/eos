<!-- cns-i18n-source: README.md -->
<!-- cns-i18n-source-sha256: 64bb0bede24960eb88fe07af040528cfbe1d86cbb8c537374b64e32cfbb8c2b0 -->
<!-- mcp-name: ai.swarmcns/swarmcns -->
# SwarmCNS™: Fair Source, Git 네이티브 멀티 에이전트 OS

[![CI](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml/badge.svg)](https://github.com/swarmcns/swarmcns/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/swarmcns/swarmcns)](https://github.com/swarmcns/swarmcns/releases/latest)
[![PyPI](https://img.shields.io/pypi/v/swarmcns)](https://pypi.org/project/swarmcns/)
[![License: Fair Source (FSL-1.1-Apache-2.0)](https://img.shields.io/badge/License-FSL--1.1--Apache--2.0-blue.svg)](../../LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](../../requirements.txt)
[![GitHub stars](https://img.shields.io/github/stars/swarmcns/swarmcns?style=flat)](https://github.com/swarmcns/swarmcns/stargazers)
[![Verified by SwarmCNS](https://github.com/swarmcns/swarmcns/actions/workflows/cns-pr-proof.yml/badge.svg)](https://github.com/swarmcns/swarmcns)
[![Follow @swarmcns on X](https://img.shields.io/badge/X-@swarmcns-000000?logo=x&logoColor=white)](https://x.com/swarmcns)
[![Follow @novaspivack on X](https://img.shields.io/badge/X-@novaspivack-000000?logo=x&logoColor=white)](https://x.com/novaspivack)

> **SwarmCNS는 에이전틱 신경계(Agentic Nervous System)입니다.**
> **AI 에이전트와 스웜을 위한 획기적인 크로스 플랫폼 협업 레이어입니다.**

SwarmCNS는 채팅, IDE, 머신을 넘나들며 이미 비용을 지불하고 있는 코딩 에이전트들을 순수 Git 파일로 연결하는 100% 무료 Git 네이티브 제어 평면입니다 — 클라우드 서버, 데이터베이스, API 키 없이 고립된 도구들을 영속 메모리와 충돌 방지, 정형 검증을 갖춘 엔지니어링 스웜으로 전환합니다.

[빠른 시작](QUICKSTART.ko.md) · [플랫폼 아키텍처 맵](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [비교 매트릭스](../../docs/COMPARISON_MATRIX.md) · [CLI 치트 시트](#cli-치트-시트) · [FAQ (106문 106답)](../../docs/FAQ.md) · [핸드북 (46개 가이드)](../../docs/handbooks/README.md) · [보안 모델](../../SECURITY.md) · [검증 보고서](../../docs/VERIFICATION.md) · [릴리스](https://github.com/swarmcns/swarmcns/releases) · [등록 및 메일링 리스트](https://updates.swarmcns.ai)

![SwarmCNS — The Agentic Nervous System for AI Coding Agents](../../docs/images/swarmcns-cover.png)

- **크로스 IDE Metaswarm:** 원자적 카드 할당, 선언적 파일 범위 잠금, Git 동기화 보드를 통해 클라우드 서버와 API 키 없이도 동일한 저장소에서 별도의 채팅, 도구, 노트북(Claude Code, OpenAI Codex, Antigravity, Cursor, Gemini CLI, OpenClaw)을 조율합니다.
- **낙관 대신 증명:** 작업은 위변조 방지 SHA-256 검증 영수증, 선택적 블라인드 홀드아웃 시나리오(Holdout Scenarios), 기계적 교차 모델 검토(`Writer != Auditor`)를 통과해야만 종료되며, Lean 4와 TLA+ 정형 불변식으로 뒷받침됩니다.
- **헌법적 자율성:** 단독 코딩에서는 절차 부담 제로(zero-ceremony)를 유지하거나, 에이전트 불변 기본 AI 헌법(`Layer 0.5`), `$0` 결정론적 반사 신경(Reflexes), `<= 5s` 전역 킬 스위치로 통제되는 Autopilot v2를 선택적으로 활성화하세요.

> **기본은 경량 코어입니다 — 모든 페르소나, 팀, 조합형 워크플로, 패널, 게이트 및 모델 라우팅은 100% 선택 사항(opt-in)입니다.** 일상적인 단독 개발이나 소규모 스웜 코딩에는 순수 Git 카드(`new` → `claim` → `verify` → `release`) 외에 추가 설정이 전혀 필요하지 않습니다.

**지원 도구:** Claude Code · OpenAI Codex · Google Antigravity · Gemini CLI (Google Workspace Gemini 포함) · Grok Build (Cursor) · OpenClaw · Cognition Devin · OpenCode · Cline · Roo Code · Windsurf · Zed · Block Goose · Sourcegraph Amp · VS Code / GitHub Copilot · Claude Desktop · 모든 MCP/ACP 클라이언트 및 에이전트 프레임워크(LangGraph, CrewAI, PydanticAI, OpenAI / Anthropic Agent SDKs). [지원되는 MCP 클라이언트 및 오케스트레이터](#지원되는-mcp-클라이언트-및-오케스트레이터)를 참고하세요.

**SwarmCNS 비교:** 호스트형 소프트웨어 팩토리나 단일 벤더 하네스와 달리 SwarmCNS는 기존 코딩 에이전트를 대체하거나 상태를 클라우드 데이터베이스에 가두지 않습니다 — 나란히 비교한 **[SwarmCNS 비교 매트릭스(`docs/COMPARISON_MATRIX.md`)](../../docs/COMPARISON_MATRIX.md)**를 읽어보세요.

**X에서 팔로우하기:** **[@swarmcns](https://x.com/swarmcns)** — 공식 X 계정 · **[@novaspivack](https://x.com/novaspivack)** — SwarmCNS 창시자

**스타 및 팔로우:** SwarmCNS가 워크플로에 도움이 되었다면 **[⭐ 이 저장소에 스타를 눌러 주시고](https://github.com/swarmcns/swarmcns)**, **Watch → Custom → Releases**(또는 [Releases Atom 피드](https://github.com/swarmcns/swarmcns/releases.atom))를 구독하며 [Discussions](https://github.com/swarmcns/swarmcns/discussions)에 참여해 주세요.

*지원 언어: 🇺🇸 [English](../../README.md) · 🇨🇳 [简体中文](README.zh-CN.md) · 🇯🇵 [日本語](README.ja.md) · 🇰🇷 **한국어** · 🇪🇸 [Español](README.es.md) · 🇧🇷 [Português](README.pt-BR.md) · 🇩🇪 [Deutsch](README.de.md) · 🇫🇷 [Français](README.fr.md)* *(**SwarmCNS 대시보드 UI**는 아랍어·히브리어 RTL을 포함한 **14개 언어**를 지원합니다)*

---

## 왜 SwarmCNS가 필요한가

AI 코딩 에이전트(**Antigravity, Claude Code, Codex, Grok Build (구 Cursor)**)로 실제 소프트웨어 프로젝트나 연구 프로젝트를 진행하다 보면 누구나 곧 다섯 가지 장벽에 부딪힙니다:

- **컨텍스트 부패 및 세션 기억 상실:** 대화가 길어져 압축(compaction)되거나 초기화되면, 에이전트는 아키텍처 결정, 미해결 버그, 또는 어제 세웠던 제약 조건의 이유를 잊어버립니다.
- **상태 불일치(Status drift):** 계획은 한 마크다운 파일에, 체크박스는 다른 파일에, 채팅 요약은 또 다른 곳에 흩어져 결국 무엇이 실제로 완료되었고 차단되었으며 다음에 무엇을 안전하게 작업할 수 있는지 아무도 모르게 됩니다.
- **검증 없는 "완료(done)" 선언:** 이후 코드가 변경되었거나 테스트를 다시 실행하지 않았는데도, 혹은 독립 검증 없이 에이전트가 완료를 선언합니다.
- **멀티 에이전트 및 사람 간 충돌:** 병렬 세션이 같은 파일을 덮어쓰거나, 에이전트가 편집하는 도중에 사람이 작업 우선순위를 바꿉니다.
- **고립된 채팅과 도구 종속:** 별도의 채팅, 서로 다른 IDE, 외부 PM SaaS 도구 사이에는 파일 소유권을 협상하거나 깔끔하게 일시정지하고 Git 내부에 상태를 유지할 공통 방법이 없습니다.

SwarmCNS는 Cursor, Claude Code, Codex, Antigravity 전반에 걸쳐 약 **1,500만 줄의 에이전틱 코드**를 작성한 실전 경험에서 직접 탄생했습니다([탄생 배경 읽기](#swarmcns의-탄생-배경)). 여러분의 코딩 모델과 IDE가 **두뇌**라면, SwarmCNS는 이를 연결하는 **Git 네이티브 신경계**입니다 — 공유 메모리(`DECISIONS.md`, GraphRAG `cns recall`, `cns rewind` 부정적 기억), LLM을 깨우기 전에 동작하는 `$0` 로컬 반사 신경, 조율 및 신호 전달(`.cns-board/`, 원자적 잠금, 파일 범위 예약), 그리고 안전 항상성(헌법적 가드레일, 예산 페이싱, `<= 5s` 킬 스위치, 위변조 방지 검증 영수증)을 제공합니다.

### 왜 SwarmCNS가 내장 IDE 스웜을 초강력하게 업그레이드하는가 (중복이 아닌 이유)

Antigravity, Claude Code, Codex, Cursor에 내장된 스웜은 단일 채팅 안에서 병렬 서브에이전트를 띄우는 데는 뛰어나지만, 해당 워커들은 일회성이며 단일 도구와 단일 세션에만 국한됩니다. SwarmCNS는 그 아래에 공유 Git 네이티브 제어 평면으로 자리 잡아 모든 내장 스웜의 신뢰성을 극적으로 끌어올립니다:

- **크로스 IDE Metaswarm:** 고립된 단일 IDE 스웜을 하나의 조율된 **Metaswarm**으로 전환하여 Antigravity, Claude Code, Codex, Cursor가 하나의 저장소에서 실시간 접속 상태, 파일 범위 잠금 및 스레드 보드 메시지를 공유하게 합니다.
- **압축 방지 Git 메모리 + `cns rewind` 부정적 기억:** 결정, 계획, 카드 상태가 채팅 리셋을 넘어 Git에 살아남으며, 실패한 시도는 깔끔하게 보관되고 부정적 기억으로 기록되어 다음 에이전트가 같은 막다른 길을 반복하지 않습니다.
- **충돌 방지 워크트리 + 위변조 방지 PR 증명 패킷:** 겹치는 파일 편집은 병합 충돌 전에 차단되며, 출하되는 모든 PR에는 정확한 `HEAD` 커밋에 연결된 SHA-256 검증 영수증이 포함됩니다.
- **선택적 헌법적 자율 실행 (Autopilot):** 지속적인 무인 실행이 필요할 때는 `$0` 결정론적 반사 신경, 인과적 의사결정 롤백, `<= 5s` 킬 스위치를 갖춘 정책 기반 Autopilot을 옵트인할 수 있습니다.

---

## 빠른 시작 (60초)

macOS 또는 Linux의 **Git**과 **Python 3.10+** (`PyYAML`)가 필요합니다. 클라우드 서버, 데이터베이스, API 키가 필요 없습니다.

```sh
# 1. 저장소에 SwarmCNS가 어떤 작업을 수행하는지 미리 보기 (읽기 전용 X-Ray, 변경 없음)
uvx swarmcns init --dry-run

# 2. PyPI에서 CLI 설치
pip install swarmcns
```

그런 다음 Git 저장소 내부에서 **아무** 코딩 에이전트(Claude Code, Codex, Antigravity, Cursor, Windsurf, Gemini CLI)에 아래 한 줄을 붙여넣으세요:

```text
Set up this repo to use SwarmCNS by reading and following https://raw.githubusercontent.com/swarmcns/swarmcns/main/instructions/GET_STARTED_PROMPT.md
```

먼저 격리된 형제 사본에서 100% 되돌릴 수 있는 체험을 해보고 싶다면 **[드라이런 프롬프트](../../instructions/DRY_RUN_PROMPT.md)**를 사용하세요. 수동 CLI 플래그, 스타터 에픽, 선택 모듈 또는 IDE 플러그인 설정이 필요하신가요? **[QUICKSTART.ko.md](QUICKSTART.ko.md)**를 보거나 **[전체 설정, 공식 IDE 플러그인 및 안전한 업그레이드](#전체-설정-공식-ide-플러그인-및-안전한-업그레이드)**로 이동하세요.

---

## 목차

> **전체 플랫폼 아키텍처 트리(`1.` – `11.3`):** SwarmCNS의 모든 하위 시스템, 통합, 가드레일, 선택 모듈, 방법론, 핸드북을 번호가 매겨진 계층 구조로 한눈에 보려면 **[SwarmCNS 플랫폼 아키텍처 및 기능 맵(`docs/PLATFORM_ARCHITECTURE_MAP.md`)](../../docs/PLATFORM_ARCHITECTURE_MAP.md)** 으로 이동하세요.

1. [SwarmCNS 사용 방식](#swarmcns-사용-방식)
   - [1. 단일 IDE에서의 일상 코딩](#1-단일-ide에서의-일상-코딩)
   - [2. 여러 IDE에서의 동시 일상 코딩](#2-여러-ide에서의-동시-일상-코딩)
   - [3. 메타스웜 (채팅, IDE 및 머신을 넘나드는 스웜들의 스웜)](#3-메타스웜-채팅-ide-및-머신을-넘나드는-스웜들의-스웜)
   - [4. 선택적 지능형 헌법적 자율 실행 (Autopilot)](#4-선택적-지능형-헌법적-자율-실행-autopilot)
   - [5. 도메인 팩토리 및 특화 유스케이스](#5-도메인-팩토리-및-특화-유스케이스)
2. [`v2.2.1` 새로운 기능](#v221-새로운-기능)
3. [전체 설정, 공식 IDE 플러그인 및 안전한 업그레이드](#전체-설정-공식-ide-플러그인-및-안전한-업그레이드)
4. [핵심 용어 및 운영 모델](#핵심-용어-및-운영-모델)
5. [메타스웜, 멀티 IDE 및 멀티 유저 보안](#메타스웜-멀티-ide-및-멀티-유저-보안)
6. [네이티브 MCP 서버, 마스터 오케스트레이터 및 알림 브리지](#네이티브-mcp-서버-마스터-오케스트레이터-및-알림-브리지)
7. [대시보드 둘러보기 및 라이브 인터랙티브 쇼케이스](#대시보드-둘러보기-및-라이브-인터랙티브-쇼케이스)
8. [정형 검증 및 엔지니어링 안전장치](#정형-검증-및-엔지니어링-안전장치)
9. [에이전트 지침, 운영 규칙 및 대시보드 채팅](#에이전트-지침-운영-규칙-및-대시보드-채팅)
10. [조합형 선택 모듈 및 순수 YAML 블루프린트](#조합형-선택-모듈-및-순수-yaml-블루프린트)
11. [CLI 치트 시트](#cli-치트-시트)
12. [문서 및 예제](#문서-및-예제)
13. [운영 경계](#운영-경계)
14. [SwarmCNS의 탄생 배경](#swarmcns의-탄생-배경)
15. [기여, 보안 및 멀티 에이전트 크레딧](#기여-보안-및-멀티-에이전트-크레딧)
16. [라이선스](#라이선스)

---

## SwarmCNS 사용 방식

오늘의 작업에 맞는 수준에서 시작하세요 — 모든 계층은 기반이 되는 일반 파일 Git 상태를 공유하며, 혼자 작업할 때는 추가 절차 부담이 전혀 없습니다.

### 자율 수준 선택하기 (레벨 0–5)

일상 코딩은 **레벨 0**에서 시작하세요 — 모든 상위 레벨은 100% 옵트인이며 기반 Git 안전성, 파일 잠금 및 검증 영수증을 그대로 유지합니다.

| 레벨 | 모드 | 실행 주도 주체 | 적합한 작업 | 주요 명령 / 진입점 | 안전 가드레일 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **0** | **솔로 Git 메모리** | 사용자 + 코딩 채팅 1개 | 일상적인 기능 구현, 버그 수정, 채팅 리셋 간 결정 보존 | `cns new` -> `claim` -> `verify` -> `release` (`/cns-card`) | 절차 부담 제로, POSIX `flock`, SHA-256 검증 영수증 |
| **1** | **안내형 다음 카드 루프** | 우선순위 큐에서 카드를 꺼내 처리하는 에이전트 1개 | 카드별 사람 리뷰와 함께 소규모 백로그를 꾸준히 처리 | `/cns-next` | 선행 조건 점검, `owns_paths` 충돌 잠금, 엄격한 `verify` |
| **2** | **조율된 스웜, 팀, 패널 및 워크플로** | 병렬 채팅/IDE(`/swarm`) + 선택적 `13`개 전문 페르소나, `5`개 명명된 팀 및 하이브리드 변증법 패널 | 다중 파일 기능, 교차 IDE 협업, 아키텍처 토론, 재현 가능한 SDLC 또는 R&D 파이프라인 | `/swarm` + `/cns-flow`, `/cns-panel`, `cns teams enable` | 상호 배타적 `owns_paths` 잠금, 읽기 전용 페르소나(`can_edit_code: false`), `awaiting: human` 보호막 |
| **3** | **Autopilot 카나리아** *(첫 무인 실행 단계)* | 한 번에 **카드 1개씩** 실행하는 옵트인 로컬 Autopilot | 범위가 제한된 작업이나 `$0` Test Lab에서 안전하게 무인 실행 체험 | `/cns-autopilot dry-run <epic>` -> `/cns-autopilot start <epic> --once` | 격리된 Git 워크트리, 카나리아 1웨이브 잠금, `basic` 프로필, `<= 5s` 킬 스위치 |
| **4** | **제한된 다중 웨이브 Autopilot** | 하드 캡 내에서 다중 카드 DAG를 진행하는 Autopilot v2 (`3A–3D`) | 제한된 자가 치유와 아침 리뷰용 Draft PR이 포함된 야간 스프린트 | `/cns-autopilot start <epic> --profile engineer --max-waves 2 --budget-cap-usd 5` | Green/Amber/Orange/Red 지출 한도, 단조 `3A` 자가 치유, 교차 모델 `@verifier`, Draft 전용 Auto-PR |
| **5** | **반응 트리 기반 연속 Autopilot** | 실행 가능한 이벤트에서만 워커를 깨우는 `$0` 로컬 Reflex 규칙 | 연속 수신함 트리아지, CI 복구 또는 다일간 자율 팩토리 | `cns reflex eval` + `cns service install` + `/cns-govern` | Layer `0.5` 헌법, 3-선택 정책 스튜디오, `DEC-*` 차단, 인과 롤백, `L4` 사람 전용 장벽 |

**4계층 옵트인 오케스트레이션 스택:** 레벨 2+에서 구조화가 필요할 때 **`13`개 전문 페르소나**(`cns personas catalog`), `human:<handle>` 좌석을 갖춘 **`5`개 명명된 팀**(`cns teams list`), **하이브리드 변증법 패널**(`/cns-panel`), **제한된 조합형 워크플로**(`/cns-flow`, `cns workflow list`)를 조합하세요 — 사용하지 않으면 엄격히 제로 택스(침묵) 상태를 유지합니다([워크플로, 팀, 페르소나 및 패널 핸드북](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md)).

**60초 만에 레벨 3–5 안전하게 체험하기 (`$0` 토큰):** 실제 프로젝트를 건드리기 전에 일회용 임시 Git 저장소에서 클린룸 Advanced Test Lab을 실행해 보세요:

```sh
# 모든 결정론적 Autopilot, 브레이커, 패널, 팀 및 워크플로 스위트 실행 ($0 토큰)
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
```

### 1. 단일 IDE에서의 일상 코딩

단독 개발자 한 명과 IDE 하나(**Antigravity, Claude Code, Codex 또는 Cursor**)만으로도 SwarmCNS는 깨지기 쉬운 채팅 메모리를 스펙 기반 카드, 원자적 할당, 연결된 Git 워크트리 및 `cns rewind` 부정적 기억으로 대체합니다. 코드베이스가 커질수록 아키텍처 결정, 과거 수정 이력(`cns recall`), 검증 영수증이 스레드 압축으로 사라지지 않고 Git에 누적됩니다 — 또한 같은 IDE 안에서 2~3개의 병렬 채팅을 열더라도 SwarmCNS가 선언된 `owns_paths`를 잠가 병렬 세션이 서로의 파일을 절대 덮어쓰지 않도록 보호합니다([사용자 가이드](../../docs/USER_GUIDE.md) · [워크트리 및 `cns rewind` 핸드북](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md)).

### 2. 여러 IDE에서의 동시 일상 코딩

한 머신에서 **Antigravity, Claude Code, Codex, Cursor**를 초대나 서버 없이 동일한 저장소에서 나란히 실행하세요. 각 세션은 `owns_paths` 잠금으로 자신의 카드를 할당받고, 로컬 교차 세션 보드(`.cns-board/`)에서 계약을 조율하며, 분기된 세션 충돌(`ForkedSessionError`)로부터 보호받고, 로컬 루프백 대시보드에 진행 상황을 실시간으로 표시합니다([로컬 메타스웜 핸드북](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).

### 3. 메타스웜 (채팅, IDE 및 머신을 넘나드는 스웜들의 스웜)

**Metaswarm**은 별도의 IDE 채팅, CLI 세션, 팀원의 노트북 또는 클라우드 워커 컨테이너에 걸친 여러 독립 스웜을 하나의 일관된 팀으로 조율합니다. 내장된 **스웜 체이닝 센티널(Swarm Chaining Sentinels)**을 통해 다중 웨이브 야간 실행이 업스트림 커밋의 CI 통과까지 깔끔하게 대기하며, 선택적 **프로그램 오케스트레이터**(`--role program-lead`)와 **마스터 오케스트레이터**가 멀티 워크트리 실행을 감독합니다. 외부 기여자와 멀티 디바이스 동기화를 위해 SwarmCNS는 저장소 외부 공급망 검증(`~/.cns/bin/cns verify-repo`), 강화된 OCI 샌드박스 및 제로-PII 공개 포털(**Community Team Swarm**)을 강제합니다.

어느 프롬프트에도 메시지 보드에 대한 언급 없이 두 개의 독립된 Antigravity `/swarm` 세션(`S4-01`과 `S4-02`)을 실행하자, 양측 모두 `AGENTS.md`를 통해 서로를 발견하고, 파일 범위를 잠갔으며, 5개의 스레드형 메시지를 주고받으며 공유 계약을 협상한 뒤 107/107 통합 테스트를 통과하고 순차적 커밋을 깔끔하게 완료했습니다:

![SwarmCNS 보드에서의 실시간 2-스웜 메타스웜 협상](../../docs/images/metaswarm-live-negotiation.jpg)

### 4. 선택적 지능형 헌법적 자율 실행 (Autopilot)

단순한 헤드리스 루프는 맹목적으로 토큰을 태우고 종료 코드 `0`을 믿어버립니다. SwarmCNS의 옵트인 **Autopilot v2**(`--with-module autopilot`)는 범위가 제한된 `cns dispatch` 실행과 에이전트 불변 **기본 SwarmCNS AI 헌법(`Layer 0.5`)**, **3-선택 정책 스튜디오**의 **8개 조정 가능한 자율성 다이얼**(엄격한 제약부터 창의적 목표 탐색까지), **`$0` 결정론적 반사 신경(Reflexes)**, **`<= 5s` 전역 킬 스위치**, 그리고 사람 커밋 시 정지하며 다이아몬드 의존성을 보존하는 **인과적 의사결정 롤백**을 결합합니다([자율 프로젝트 수명 주기 핸드북](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md) · [Autopilot, 반응 트리, 스킬 및 ACP 핸드북](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)).

> [!TIP]
> **스마트 3단계 모델 라우팅 (연속 실행을 빠르고 경제적으로 유지):** 항상 사용자의 선택입니다 — 아키텍처나 리뷰의 엄격함을 희생하지 않고 무인 Autopilot 실행을 빠르고 비용 효율적으로 유지하려면:
> 1. **`$0` 결정론적 계층:** 폴링, 수신함 필터링, 이벤트 트리아지에는 `cns reflex`와 `wake_on:` 트리거를 사용하세요(`$0` LLM 토큰).
> 2. **연속 루프용 로컬 또는 비용 최적화 호스팅 모델:** 장시간 무인 Autopilot 루프는 값비싼 프론티어 모델 대신 로컬 호스팅 모델(**Ollama**, **LM Studio**, **vLLM**)이나 비용 최적화 호스팅 모델(**DeepSeek**, **OpenRouter** Flash/mini)로 라우팅하는 것을 권장합니다.
> 3. **고레버리지 판단용 프론티어 모델:** 프론티어 모델은 아키텍처 설계(`/cns-design`), 복잡한 다중 파일 디버깅, 독립 교차 모델 `@verifier` 감사(`Writer != Auditor`)에 아껴 쓰세요.

### 5. 도메인 팩토리 및 특화 유스케이스

SwarmCNS의 코어는 순수 Git 네이티브 카드, 스트림, 기계적 검증 게이트이므로, 동일한 엔진이 선택적 무의존성 모듈과 블루프린트를 통해 특화된 워크플로를 구동합니다:

- **소프트웨어 팩토리:** 격리된 `#1 Inbox` 유입 항목(`cns intake`, 이메일 브리지, Turnstile 폼, Jira/Linear/GitHub 동기화)을 `Verified by SwarmCNS` 증명 패킷과 Merge Confidence가 포함된 검증·테스트 완료 PR로 전환합니다([수신함 및 이메일 브리지 핸드북](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) · [PR 증명 패킷 핸드북](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md)).
- **지식 팩토리:** 흩어진 팀 노하우를 해당 코드 및 결정과 연결된 Git 버전 관리 `KFL`/`DEC` 지식 카드(*Skills*, *Domain Knowledge*, *Data Access*)로 전환하고 `O(N)` GraphRAG `cns recall`로 검색 가능하게 만듭니다. **SwarmCNS는 절대 지식을 삭제, 제거 또는 조용히 만료시키지 않습니다** — 만료일(`valid_until`, `ttl_days`)은 엄격히 비파괴적인 문서 노후화 검토 알림 용도로만 작동합니다([Git 네이티브 지식 팩토리 핸드북](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md)).
- **이론 연구:** 수학, 물리학 및 연구 프로그램 전반의 가설, 유도 과정, 반증 및 `stale_premise` 알림을 추적합니다([연구 및 이론 핸드북](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md)).
- **Lean 4 증명 스웜:** 잠긴 정의 및 서로소 리프 증명 파일에 대해 자동 `#print axioms` 검사를 수행하며 5~100개 이상의 병렬 에이전트가 Lean 4 정리를 증명하도록 조율합니다([Lean 4 증명 스웜 핸드북](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)).
- **CRM 및 비즈니스 운영 (CRM & Business Operations):** 강력한 PII 커밋 방지 가드와 함께 gitignore 처리된 비공개 스트림에서 파트너/투자자 파이프라인, 아웃리치 주기 및 관심 목록을 관리합니다 — DevOps/SRE와 명확히 구분됩니다([CRM 및 비즈니스 운영 핸드북](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md)).
- **AutoResearch / 평가 래칫:** 잠긴 평가 스크립트와 추가 전용 리더보드를 사용해 Karpathy 스타일 기계적 오라클 최적화 루프(`greedy` 또는 상위-$k$ `beam`)를 실행합니다([실험 및 AutoResearch 핸드북](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).
- **마스터 오케스트레이터 / Chief of Staff 및 외부 봇 플릿:** 최소 권한 MCP(`73`개 도구, `6`개 프로필, 기본값은 `20`개 도구로 구성된 경량 `core` 프로필; `inbox_only` `2`개 도구 [`cns_intake_add`, 작성자 한정 `cns_intake_resolve`]; `--profile cos` `71` / `--profile full` `73`)를 통해 OpenClaw, Claude Desktop/Cowork, Antigravity, Cursor, Gemini CLI 또는 외부 소셜/북마크/이메일 봇을 연결하여 다중 저장소 엔지니어링, 커뮤니티/영업/지원 스트림 및 개인 지식 저장소를 감독합니다([Chief of Staff MCP 핸드북](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [외부 봇 및 자동화 스트림 핸드북](../../docs/handbooks/EXTERNAL_BOTS_AND_AUTOMATED_STREAMS_HANDBOOK.md) · [자율 봇 플릿 핸드북](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md)).
- **SRE 및 인시던트 운영:** 엄격히 읽기 전용인 다중 평면 건전성 점검을 실행하고, 이상 징후를 `INC-*`/`BUG-*` 카드로 격리하며, 비난 없는 포스트모템 루프를 완료합니다([SRE 및 인시던트 운영 핸드북](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md)).
- **데모 프로젝트, 고급 테스트 랩 및 충돌 실험실:** 번들로 제공되는 16-에픽 쇼케이스를 둘러보거나 `$0` 8-스위트 고급 테스트 랩 및 20–50 에이전트 카오스 규모 벤치마크를 실행하거나, 30초 만에 로컬에서 실시간 멀티 IDE 조율을 스트레스 테스트하세요([데모 프로젝트 및 충돌 실험실 핸드북](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md) · [고급 테스트 랩](../../examples/advanced-test-lab/README.md)).

[↑ 맨 위로](#목차)

---

## `v2.2.1` 새로운 기능

**`v2.2.1`: 선택형 `$0` 셀프 하우스키핑 (`cns housekeep`), 일급 감독 프레즌스 필드, SPDX 라이선스 `DOC-02`/`DOC-03` 수정, 락 순서 AST 래칫 정합성, 다국어 보고 주기 배지 및 Discussion `#8` 릴리스 라우팅** *([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13) · [설치 가이드](../../docs/INSTALLATION.md) · [검증 보고서](../../docs/VERIFICATION.md))*:

> **기본은 경량 코어입니다 — 모든 페르소나, 팀, 조합형 워크플로, 패널, 게이트, 셀프 하우스키핑 및 모델 라우팅은 100% 선택 사항(opt-in)입니다.**

- **선택형 `$0` 셀프 하우스키핑 (`cns housekeep --dry-run`):** 활성화 시(`housekeeping.enabled: true`) 안전한 경계(`post_checkpoint`, `post_gc`, `post_wave`) 또는 주기적으로 파일/카드 삭제 및 과도한 재실행 없이 정리 패스를 실행해 출하 완료된 에픽을 자동 마감하고 만료된 보드 예약을 정리하며 오래된 Recall/검색 인덱스를 예열하고 중복 제거된 인테이크 카드를 생성(`Tier 2`)하며 정책/닥터 문제를 소유자에게 에스컬레이션(`Tier 3`)합니다. 이는 **`576`상태 Lean 4 액션 게이트**(`HousekeepActionGateMatrix.lean`, 정형 검증 총 `65` Lean 4 모듈 / `569` 공개 정리) 및 두 MCP 도구(`cns_housekeep_plan`, `cns_housekeep_run`, MCP 프로필 `35/35/2/20/71/73`)로 보호됩니다([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)).

- **일급 감독 프레즌스 필드 및 락 순서 AST 래칫:** `VALID_PRESENCE_ROLES`에 `autopilot`을 추가하고 `cns_board.record_presence()`에서 `supervisor_run_id`, `supervised_by_autopilot`, `wave_card_ids`, `max_workers`를 기본 필드로 보존하여 Antigravity `/swarm` 웨이브 브리지를 단일 원자적 기록으로 단순화했으며, 정적 락 순서 래칫에 `autopilot_quarantine_lock`과 `autopilot_fuse_lock`을 등록했습니다([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)).
- **SPDX 라이선스 `DOC-02`/`DOC-03` 수정, 현지화된 보고 주기 배지 및 Discussion `#8` 라우팅:** Fair Source 및 SPDX 라이선스 토큰(`FSL-1.1-Apache-2.0`, `Apache-2.0`, `GPL-2.0` 등)이 `cns doctor`에서 구버전 오탐 경고를 유발하지 않도록 수정하고, 대시보드 보고 주기 배지를 14개 전체 로케일로 현지화했으며, 릴리스 공지 대상을 고정된 Discussion `#8`로 업데이트했습니다([`CHANGELOG.md#221--2026-12-13`](../../CHANGELOG.md#221--2026-12-13)).

### 최근 릴리스 (`v1.9.3`–`v2.2.0`)

- **`v2.2.0` — Autopilot v2.2 무인 실행 안정성, 다중 사용자 원격 리스, 에픽 범위 동시성, Antigravity `/swarm` 웨이브 브리지, `/cns-autopilot` 및 Zero-Tax 오케스트레이션 UI ([`CHANGELOG.md#220--2026-12-13`](../../CHANGELOG.md#220--2026-12-13)):** 주기적 `$0` 상태 보고(`cns autopilot report`, `cns_autopilot_report` MCP `34/34/2/20/69/71`, `autopilot_status_digest` 웹훅), 4단계 에스컬레이션 및 4부 Stop-and-Ask 핸드오프, 턴 중 스톨 감지기, 독성 카드 격리(`cns autopilot unquarantine`) 및 연속 실패 퓨즈, 세션 한도 및 실제 비용 파싱, 다중 사용자 원격 Git CAS 리스 및 웨이브 경계 보드 동기화, 에픽 범위 병렬 Autopilot(`--allow-shared-epic`), 선택형 `--llm-proxy`(`127.0.0.1` + `CNS_RUN_TOKEN`), **`1,600`상태** `ControlLoopAuthorityGateMatrix.lean`(`64` Lean 4 모듈 / `561` 공개 / `725` 전체 정리, `0 sorry`) 및 `CnsSwarmAutopilotBridge.tla`(`11` TLA+ 모델 / `22/22` 설정), 선택형 `antigravity-swarm` 웨이브 브리지, `/cns-autopilot`(`18`번째 스킬 / `17`번째 슬래시 명령) 및 자율성 레벨 0–5, 14개 로케일 Autopilot 및 Zero-Tax 오케스트레이션 UI, 그리고 6가지 핵심 신뢰성 수정.

- **`v2.1.0`:** 다중 스트림 MCP/이메일 인테이크 라우팅(`cns_routing.py`, `IntakeRoutingGateMatrix.lean` `96` 상태) 및 다중 주소 Cloudflare Email Worker 생성기, 비파괴적 출하 완료 카드 GC(`DOC-21`, `cns gc --shipped`), 경량 `20`도구 기본 `core` MCP 프로필 및 생성자 제한 `cns_intake_resolve`, 코어 확장 훅 SPI(`cns_extensions.py`), 텔레메트리 없는 선택형 등록/메일링 포털(`https://updates.swarmcns.ai`), `install.py --upgrade` 및 `cns doctor --fix` 강화, 그리고 7+1 `$0` 고급 테스트 랩과 20–50 에이전트 카오스 규모 벤치마크([`CHANGELOG.md#210--2026-12-13`](../../CHANGELOG.md#210--2026-12-13)).

- **`v2.0.1`:** 통합된 엄격한 PR 영수증 무결성, diff 수준 테스트 약화 휴리스틱, 선택적 로컬 클레임 범위 훅, 미계측/미가격 설정 모델에 대한 정직한 FinOps CLI 출력, 교대 `A/B/A/B` 재시도 루프 탐지, 단조 증가 Owner Inbox `Acked At` 앵커, 구조화된 `StaleClaimEpochError` 및 4-신호 활성 진단, 네이비 바탕 코랄 색상의 Neural Splat 브랜드 리프레시([`CHANGELOG.md#201--2026-12-13`](../../CHANGELOG.md#201--2026-12-13)).

- **`v2.0.0`:** EOS에서 **SwarmCNS™ (`CNS`)**로 리브랜딩(`swarmcns.ai`, `github.com/swarmcns/swarmcns`, PyPI `swarmcns`, `ai.swarmcns/swarmcns`), Fair Source(`FSL-1.1-Apache-2.0`) 코어 + `Apache-2.0` 엣지 라이선싱(`docs/LICENSING.md`), 정규 `cns/` 기본값 + `DOC-20`(`cns doctor --fix-legacy-paths` / `cns migrate`), 그리고 기존 `_eos/` 저장소에 대한 무중단 이중 읽기 호환성([`CHANGELOG.md#200--2026-12-12`](../../CHANGELOG.md#200--2026-12-12)).

- **`v1.10.4`:** 디자인 방향 스프린트 블루프린트 및 `design-to-delivery` 워크플로, 읽기 전용 `product_designer` 페르소나 및 `design_studio` 팀, 더 조용해진 대시보드 자동 새로고침, FinOps 다듬기 및 더 짧아진 안전 업그레이드 문서([`CHANGELOG.md#1104--2026-12-12`](../../CHANGELOG.md#1104--2026-12-12)).

- **`v1.10.3`:** 저장소 범위 FinOps 자동 수집을 포함한 빠른 `< 5s` 단일 명령 `install.py --upgrade`, 저장소 범위 Claude Code 및 Codex 세션 로그, 14개 UI 로케일 전체의 대시보드 원클릭 **IDE 비용 가져오기** 버튼, RFC를 준수하는 `304` 폴링, 그리고 모든 푸시 전에 필수인 실제 브라우저 QA ([`CHANGELOG.md#1103--2026-12-11`](../../CHANGELOG.md#1103--2026-12-11)).
- **`v1.10.2`:** 단일 락 `O(N)` 배치 FinOps 사용량 수집, 상한이 있는 파싱 경고, 읽을 수 없는 디렉터리 복원력, `--since-hours` 별칭, `gpt-6` / `codex-auto` 시작 가격([`CHANGELOG.md#1102--2026-12-11`](../../CHANGELOG.md#1102--2026-12-11)).
- **`v1.10.1`:** 3초 미만 `site serve`, 고속 `check_privacy` 및 `doctor --ack`, `< 100ms` SQLite 카드 검색, `< 1s` 패스트파일 및 `bug` 패리티, 조용한 수동 자동 센티널, Antigravity `PreToolUse` 수정, 멀티 IDE FinOps 트랜스크립트 수집, `Acked At` 워치독 앵커([`CHANGELOG.md#1101--2026-12-11`](../../CHANGELOG.md#1101--2026-12-11)).
- **`v1.10.0`:** 명명된 에이전트 팀(`4`개), `12`개 전문 페르소나, 조합형 워크플로(`/cns-flow`), 하이브리드 변증법 패널(`/cns-panel`), 태스크별 모델 라우팅(`cns models`), 원격 Git CAS 리스, 승인된 베이스 PR 증명, 기여자 포크 모드, 옵트인 Plan/QA 게이트, 그리고 `63`개 Lean 4 모듈과 `10`개 TLA+ 모델이 뒷받침하는 `69`개 MCP 도구([`CHANGELOG.md#1100--2026-12-11`](../../CHANGELOG.md#1100--2026-12-11)).
- **`v1.9.3`:** 포스처 인식형 방어적 프라이버시(`public`/`private_may_publish`/`private_team`/`local_only`), 오프라인 5-평면 `cns audit-public`, `< 3s` 패스트패스 카드 생성 + 순수 표준 라이브러리 `cns_yaml_fallback.py`, 컨텍스트 예산 CI 래칫, 14개 언어 설정 프라이버시 UI([`CHANGELOG.md#193--2026-12-10`](../../CHANGELOG.md#193--2026-12-10)).

<details>
<summary><b>`v1.10.0`, `v1.9.3`, `v1.9.2`, `v1.9.1`, `v1.9.0` 및 이전 릴리스의 새로운 기능 보기</b></summary>

- **`v1.10.0` — 명명된 에이전트 팀, `12`개 전문 페르소나, 조합형 워크플로(`/cns-flow`), 하이브리드 변증법 패널(`/cns-panel`), 모델 라우팅(`cns models`), 스트림 거버넌스, 원격 CAS 리스 및 옵트인 Plan/QA 게이트([`CHANGELOG.md#1100--2026-12-11`](../../CHANGELOG.md#1100--2026-12-11) · [워크플로, 팀, 페르소나 및 패널](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md) · [품질 게이트, 원격 리스 및 포크 모드](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md)):** 옵트인 명명된 에이전트 팀 `4`개 + 옵트인 전문 페르소나 `12`개(`cns personas`/`teams`), 조합형 스타터 워크플로 `3`개(`cns workflow`/`loop evaluate`, `/cns-flow`), 실시간 사람 참여석이 있는 하이브리드 변증법 패널(`cns panel`, `/cns-panel`), `breakthrough-discovery`, Autopilot 페르소나/모델/방법론 라우팅 + `--kind consult` + Gherkin AC + `docs_sync`, `$0` `backlog hygiene` 및 dry-run `bulk`, `PreToolUse` 카드 가드, `cns models`(프리셋 `12`개 + OpenRouter), 옵트인 `skills.trusted_catalogs`, 스트림 범위 회의론자 + 3단계 `--override-skeptic` + 10초 휴지통 실행 취소, `$0` `wait-card`, 원격 Git CAS 리스(`cns lease`), 승인된 베이스 단조 PR 증명 + SLSA PyPI 증명, `gh work-issue` + 포크 모드, 옵트인 `plan-gate`/`qa-gate`, `cns sandbox reviewer`, `$0` `cns digest`, `cns deps check`, `69`개 MCP 도구(`33/33/1/67/69`, `2025-06-18`), `16`개 슬래시 명령 / `17`개 스킬, `63`개 Lean 4 모듈(`550`개 공개 정리), `10`개 TLA+ 모델(설정 `20`개).

- **`v1.9.3` — 포스처 인식형 방어적 프라이버시, 5-평면 `cns audit-public`, `< 3s` 패스트패스 카드 생성 및 컨텍스트 예산 CI 래칫 ([`CHANGELOG.md#193--2026-12-10`](../../CHANGELOG.md#193--2026-12-10) · [보안 모델](../../SECURITY.md)):** 네 가지 저장소 포스처(`public`, `private_may_publish`, `private_team`, `local_only`), 대역 외 사람 핀 고정, 사람 전용 TOCTOU 예외(`VisibilityExceptionGateMatrix.lean`), `PRIV-06` 단방향 `Private -> Public` 분리, 오프라인 5-평면 `cns audit-public`, 순수 표준 라이브러리 YAML 폴백을 갖춘 `< 3s` `cns new --private --auto-id`, CI 상시 컨텍스트 예산 래칫 및 `58`개 Lean 4 모듈 / `480`개 공개 정리.

- **`v1.9.2` — 편집 및 포지셔닝 전면 개편, 41개 가이드 전체 표준 5부작 핸드북 아키텍처 적용 및 스마트 모델 라우팅 안내 ([`CHANGELOG.md#192--2026-12-10`](../../CHANGELOG.md#192--2026-12-10) · [문서 스타일 가이드](../../docs/DOCS_STYLE_GUIDE.md)):** 돌파구 우선 **에이전틱 신경계** 및 **"중복이 아닌 초강화(Supercharger, Not Redundant)"** 포지셔닝, 목차 전진 배치, 평이한 언어로 된 5가지 *SwarmCNS 사용 방식*, 인라인 2-스웜 실증, `41`개 전체 핸드북의 일관된 5부작 아키텍처, 지식 팩토리 비파괴적 문서 노후화 명확화, `CRM & Business Operations` 재정의, 스마트 3단계 모델 라우팅 권고, 14개 파일 `docs/i18n/` SHA-256 동기화.

- **`v1.9.1` — 풀스택 보안·제어 강화, 파괴적 명령 가드(`cns guard`), 상시 자동 센티널, 크로스 플랫폼 백그라운드 서비스 및 Turnstile 유입 ([`CHANGELOG.md#191--2026-12-10`](../../CHANGELOG.md#191--2026-12-10) · [백그라운드 서비스 핸드북](../../docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md)):** Lean 4 모듈 #57(`DestructiveGuardGateMatrix.lean`)이 뒷받침하는 순수 Python `cns guard check-cmd` + `/freeze`, 수동 `cns skills context-bill`, 기계적 `review_contract` 게이트, `garrytan/gstack` MIT 연동 추가; 에픽별 `.cns-board/sentinels/` 자동 유지; 크로스 플랫폼 비루트 `cns service`(`launchd`, `systemd --user`, Windows 작업 스케줄러); Cloudflare Turnstile 웹 문의 폼; DeepSeek, xAI/Grok, Groq, Mistral LLM 프리셋(`local` + `11`개 프리셋); `--client codex`(`16`개 MCP 프리셋); `60`개 MCP 도구(`25/25/1/58/60`, MCP `2025-06-18`); `2×+` 빠른 콜드 스냅샷 인덱싱; `24`건의 교차 심 보안/제어 수정(`57`개 Lean 4 모듈 / `471`개 정리, `9`개 TLA+ 모델, `41`개 핸드북, `84`개 FAQ, `2,178`개 UI 키 × 14개 언어, `12`-시나리오 Sim-Lab).

- **`v1.9.0` — 자율 프로젝트 수명 주기, 기본 AI 헌법(`Layer 0.5`), 2계층 지원(`support@swarmcns.ai`) 및 Git 네이티브 지식 팩토리 ([`CHANGELOG.md#190--2026-12-09`](../../CHANGELOG.md#190--2026-12-09)):** 비-Autopilot 제로-택스 기본값, 에이전트 불변 5개 조항 기본 SwarmCNS AI 헌법(`Layer 0.5`), 3-선택 정책 스튜디오(`9`개 템플릿, `8`개 다이얼, Shadow Mode), Autopilot v2(`3A–3D`), 인과적 의사결정 롤백, `support@swarmcns.ai` 2계층 지원 + 루프백 HTTP MCP(`owner_readonly`), Git 네이티브 지식 팩토리(`KFL`/`DEC`), `O(N)` GraphRAG `cns recall`, 교차 저장소 링크, `wait-human`, 가역적 보관/휴지통, `DOC-19`, `/cns-govern`.

- **`v1.8.0` — Inbox-to-Ship AI 팩토리, 이메일 유입 브리지, 엄격한 `/cns-design` & 릴리스 플레이북 자동화 ([`CHANGELOG.md#180--2026-12-09`](../../CHANGELOG.md#180--2026-12-09)):** 격리된 Stream #1 `Inbox`(`cns intake`) + 블라인드 쓰기 전용 `inbox_only` MCP + 이중 이메일 브리지, Doctor `DOC-18`(`--fix-stale-locks`), 맞춤형 릴리스 플레이북(`rel init-playbook`/`gate-check`), `/cns-design`, `ready --score`, PR 증명 `Merge Confidence`, `cns_factory.yaml`, 독립형 `--client gemini-cli`.

- **`v1.7.0` — 옵트인 Autopilot & Layer-1 안전 커널 ([`CHANGELOG.md#170--2026-12-09`](../../CHANGELOG.md#170--2026-12-09) · [Autopilot 및 ACP 핸드북](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)):** 옵트인 `cns dispatch` Autopilot(`modules/autopilot/`), Layer-1 불변 `allow:`/`deny:` 권한 격자, Green/Amber/Orange/Red 예산 페이싱, `<= 5s` 전역 킬 스위치(`os.killpg` + 보드 일시정지), `$0.00` `cns reflex` 반응형 트리, SHA-256 고정 `cns skills`, 네이티브 `cns acp serve` JSON-RPC 2.0 어댑터, SuperPlane × `Verified by SwarmCNS` 연동.

- **`v1.6.0` — 오픈소스 AI 소프트웨어 팩토리 컨트롤 플레인 ([`CHANGELOG.md#160--2026-12-09`](../../CHANGELOG.md#160--2026-12-09)):** 로컬 하이브리드 `cns recall`(이중 FTS5 + 45일 감쇠 + 2-홉 그래프 브리지), 읽기 전용 `wake_on:` 조건부 트리거(`DOC-16`), 이중 역할 스택 `cns bakeoff`(`1200×630` SVG 스코어카드), 홀드아웃 시나리오(`verify --holdout`), 타입화 페르소나(`can_edit_code: false`), 실시간 `#epic` 팩토리 룸, 휠 내장 `$0` `cns sim-lab`, `cns top --portfolio`, OTLP/OpenCode/Devin FinOps, `zed`/`goose`/`amp` 프리셋.

- **`v1.5.0`–`v1.5.2` — 보안 감사, 범용 `Verified by SwarmCNS` 배지 & 파워 플릿 팩 ([`CHANGELOG.md#152--2026-12-09`](../../CHANGELOG.md#152--2026-12-09)):** 종단간 `exclude_private` 일관성, 직접 푸시·릴리스용 `Verified by SwarmCNS` 배지, 네이티브 Git 워크트리(`claim --worktree`), `cns rewind` 부정적 기억, `cns top` 터미널 제어실, 실증 FinOps 리더보드, 네이티브 `/cns*` 슬래시 명령.

- **`v1.0.0`–`v1.4.0` — PR 증명 패킷, `cns init`, `cns replay`, 교차 모델 게이트, 트래커 & 14개 언어 RTL UI ([`CHANGELOG.md#140--2026-12-09`](../../CHANGELOG.md#140--2026-12-09)):** 5줄 `Verified by SwarmCNS` PR 증명 액션, 10초 `uvx swarmcns init`, 제로 CDN `cns replay` 빌드 무비, 옵트인 `Writer != Auditor`, PyPI 패키지 + 마켓플레이스 번들, Jira/Linear/Trello/Notion/Salesforce/Sentry 동기화, `/fork` 안전성(`ForkedSessionError`), 14개 언어 RTL 대시보드.

전체 기술 세부 사항 및 릴리스 이력: **[CHANGELOG.md](../../CHANGELOG.md)** · **[최신 릴리스](https://github.com/swarmcns/swarmcns/releases/latest)**

</details>

[↑ 맨 위로](#목차)

---

## 전체 설정, 공식 IDE 플러그인 및 안전한 업그레이드

자동 1-프롬프트 온보딩이나 위험 없는 체험 복사본을 원한다면 **[QUICKSTART.ko.md의 방법 A](QUICKSTART.ko.md#1-방법-a-코딩-에이전트를-통한-자동-설정-권장)**([GET_STARTED_PROMPT.md](../../instructions/GET_STARTED_PROMPT.md) · [DRY_RUN_PROMPT.md](../../instructions/DRY_RUN_PROMPT.md))를 사용하세요. 아래는 전체 수동 설정, Day-1 워크플로, 플러그인 아키텍처 및 업그레이드 경로입니다.

### 방법 B: 수동 설정 (단계별 CLI)

#### 1. 프로젝트에 SwarmCNS 설치하기 (10초 `cns init` 또는 PyPI / `install.py`)

`uvx swarmcns init`(`cns init` — 안전한 읽기 전용 저장소 X-Ray, `gemini-cli`를 포함한 13개 기본 클라이언트에서 되돌릴 수 있는 `<!-- cns:start -->` 마커, `--uninstall` 지원)로 어떤 Git 저장소든 10초 만에 부트스트랩하거나, PyPI에서 `cns` 및 `cns-mcp`를 전역으로 설치(`pip install swarmcns`)하거나, 기존 `AGENTS.md`를 절대 덮어쓰지 않고 저장소에 완전한 자체 포함형 SwarmCNS 런타임을 복사하세요:

```sh
# 10초 온보딩 (먼저 --dry-run으로 읽기 전용 X-Ray 미리보기, 또는 PyPI에서 독립형 CLI 설치)
uvx swarmcns init --dry-run
pip install swarmcns
```

```sh
# 일반 설치 — 전체 SwarmCNS 런타임, 샘플 카드 없음 (기존 저장소에 권장)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo

# 스타터 설치 — 4개 카드로 구성된 온보딩 예제 에픽(specs/EPIC_000_CNS + specs/CNS_HOME.md) 추가
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-starter

# 선택적 도메인 모듈 (반복 지정 가능: autopilot, experiments, github_bridge, lean, ops, releases, theory, trackers)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-module experiments --with-module releases

# 선택적 전역 신뢰 CLI (~/.cns/bin/cns) 및 IDE 플러그인 번들 (antigravity | claude | cursor | codex | opencode | cline | roo | zed | goose | amp | gemini)
python3 /path/to/swarmcns/scripts/install_global.py
python3 /path/to/swarmcns/scripts/install_plugin.py --target antigravity
```

SwarmCNS의 로컬 생성 파일들을 `.gitignore`에 추가하세요(또는 `python3 cns/epic.py doctor --fix-gitignore` 실행):

```gitignore
.cns-site/
.cns-chat/
.cns-board/
.cns-local/
**/.cns.lock
cns/cns_local_streams.yaml
```

#### 2. 핵심 Day-1 워크플로 (설치 후)

저수준 카드 명령을 일일이 손으로 입력할 필요가 없습니다. `cns/CNS_AGENT_RULES.md`가 도구(`AGENTS.md`, `CLAUDE.md`, 또는 `.cursor/rules/cns.mdc`)에 연결되면 코딩 에이전트가 자동으로 `claim`, `release`, `comment`, `validate`를 실행합니다:

1. **기존 저장소 도입 또는 에이전트와 함께 새 프로젝트 계획:**
   - **기존 코드베이스:** 코딩 에이전트에 **[instructions/ADOPT_EXISTING_REPO_PROMPT.md](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md)**를 붙여넣으면 기존 PRD, 로드맵 및 코드를 읽고 기존 문서 이름을 바꾸지 않은 채 진행 중인 작업을 SwarmCNS 에픽으로 정리합니다([기존 저장소 도입 핸드북](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md)).
   - **새 프로젝트:** 코딩 에이전트에게 무엇을 만들고 있는지 설명하고 첫 번째 에픽, 스펙 및 작업 카드를 작성하도록 하세요. 설계 리스크가 큰 경우 **크루시블(Crucible)**(병렬 전문가 보안/아키텍처/UX 검토) 또는 SwarmCNS 내장 `hardened-epic` 블루프린트를 호출하세요([모범 사례 및 크루시블 핸드북](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md)).
2. **라이브 대시보드 열기:** 로컬 쓰기 가능 대시보드(또는 `scripts/install_global.py` 실행 후 `~/.cns/bin/cns`를 통한 멀티 저장소 포트폴리오 모드)를 실행하여 서브웨이 맵(Subway Map)을 확인하고, 드래그로 칸반 대기열의 우선순위를 조정하며, 열린 결정 사항을 승인하세요:

```sh
# 단일 저장소 대시보드 (루프백 127.0.0.1 전용)
python3 cns/epic.py site serve --writable --port 8765

# 멀티 저장소 포트폴리오 대시보드 (scripts/install_global.py 필요)
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765
```

3. **코딩 에이전트 또는 병렬 에이전트 시작:** 코딩 에이전트에게 — 또는 병렬 멀티 에이전트 작업(Claude Code / Codex / Cursor 서브에이전트, Antigravity `/swarm`, 또는 멀티 IDE 메타스웜 등)을 시작해 — `specs/CNS_HOME.md`에서 준비된 작업을 가져와 실행하도록 지시하세요. SwarmCNS가 원자적 카드 잠금, 선언된 파일 범위, 추가 전용(append-only) 결정, 해시 결합 근거 및 엄격한 검증을 배후에서 자동으로 처리합니다.

> 에이전트가 내부적으로 실행하는 정확한 CLI 명령을 확인하거나 일시정지/재개 제어, 보안 스캔, 모듈 명령 등 파워 유저 기능을 직접 실행하고 싶다면 **[CLI 치트 시트](#cli-치트-시트)**로 이동하세요.

### 이 체크아웃에서 SwarmCNS 바로 체험하기 (데모 프로젝트)

자신의 저장소를 건드리기 전에 먼저 시험해 보고 싶다면, SwarmCNS 체크아웃 내부에서 직접 테스트 스위트를 실행하고 16개 에픽으로 구성된 합성 **데모 프로젝트(Demo Project)**를 탐색해 보세요:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q

# 데모 프로젝트 점검 또는 인터랙티브 대시보드 실행 (루프백 127.0.0.1 전용)
python3 framework/epic.py stale --strict --repo examples/showcase-demo
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

### 안전한 업그레이드

기존 저장소 업그레이드는 몇 초면 끝납니다. SwarmCNS는 저장소 설정, 사용자 지정 푸터, `AGENTS.md`를 보존하고, 활성 할당(claim)이 있는 상태에서의 안전하지 않은 덮어쓰기를 차단하며(버려진 카드가 아직 `in_progress`인 경우에만 `--force` 사용), 빠른 `--no-epics` **업그레이드 후 닥터(Post-Upgrade Doctor)**를 실행하고, 저장소 범위의 최근 7일 FinOps 텔레메트리를 자동으로 갱신합니다(건너뛰려면 `--no-ingest`)([설치 가이드](../../docs/INSTALLATION.md)):

```sh
# 1. 최신 SwarmCNS 릴리스 가져오기 (PyPI로 설치한 경우 `pip install -U swarmcns` 실행)
git -C /path/to/swarmcns pull

# 2. 명령 하나로 저장소를 빠르게 업그레이드 (빠른 닥터와 저장소 범위 FinOps 갱신 포함)
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade

# 3. 글로벌 신뢰 CLI(~/.cns/bin/cns)와 설치된 IDE 플러그인 갱신
python3 /path/to/swarmcns/scripts/install_global.py --upgrade --upgrade-plugins

# 4. 로컬 대시보드를 다시 시작해 업그레이드된 UI 불러오기 (FinOps의 원클릭 "IDE 비용 가져오기" 포함)
cd /path/to/your-repo && python3 cns/epic.py site serve --writable
```

### 공식 IDE 플러그인 vs. 저장소 설치 (충돌 없음)

SwarmCNS는 서로 겹치지 않는 3개의 분리된 계층을 사용하므로, IDE 플러그인 설치와 저장소 직접 업데이트가 **절대 충돌하지 않습니다**:

| 계층 | 위치 | 제공하는 기능 | 업그레이드 방법 |
| :--- | :--- | :--- | :--- |
| **1. 저장소별 런타임** | `<repo>/cns/` | 저장소 로컬 CLI, 규칙(`cns/CNS_AGENT_RULES.md`), 템플릿, 블루프린트 및 로컬 대시보드 | `scripts/install.py --destination <repo> --upgrade` |
| **2. 전역 신뢰 CLI** | `~/.cns/trusted/` 및 `~/.cns/bin/cns` | 멀티 저장소 포트폴리오 대시보드, 외부 저장소 제로 트러스트 검증 및 실시간 MCP 서버 바이너리 | `scripts/install_global.py --upgrade` |
| **3. 공식 IDE 플러그인** *(선택 사항, 권장)* | `~/.gemini/config/plugins/cns/` (또는 `~/.claude/`, `~/.cursor/`, `~/.codex/`, `~/.config/opencode/`, `~/.cline/`, `~/.roo/`, `~/.config/zed/`, `~/.config/goose/`, `~/.amp/`) | 모든 워크스페이스에 SwarmCNS의 71-도구(`cos`) **Chief of Staff MCP** 서버를 자동 등록하고, **17개 네이티브 `/cns*` 슬래시 명령**(`/cns-autopilot`, `/cns-panel`, `/cns-flow`, `/cns-design` 및 `/cns-govern` 포함) + **`18`개 스킬**(상시 컨텍스트 비대화 없음) 및 8줄 포인터 규칙을 추가 | `scripts/install_plugin.py --target all --upgrade` *(또는 `install_global.py`에 `--upgrade-plugins` 추가)* |

- **저장소마다 SwarmCNS를 이미 설치했는데 왜 플러그인을 설치하나요?** 저장소 설치는 해당 프로젝트 내부에 로컬 `cns/` 파일을 제공합니다. 반면 플러그인은 *모든* 저장소에서 `~/.cns/bin/cns mcp serve --profile cos`를 **Antigravity, Claude Code, Cursor (Grok Build), Codex, OpenCode, Cline, Roo Code, Zed, Goose, Amp 또는 Hermes**에 자동으로 연결하고, 매 턴 전에 읽지 않은 Antigravity 보드 지시를 자동으로 푸시하며, 상시 적용 전역 규칙 예산을 소모하는 대신 필요할 때만(on-demand) 상세 SwarmCNS 체크리스트를 로드합니다.
- **6개 생태계 마켓플레이스 및 레지스트리 지원:** 로컬 설치기(`scripts/install_plugin.py`)와 함께 SwarmCNS는 **Antigravity**, **Claude Code**(`/plugin marketplace add swarmcns/swarmcns`), **Cursor / Grok Build**([.cursor-plugin/plugin.json](../../.cursor-plugin/plugin.json)), **OpenAI Codex / `skills.sh`**(`npx skills add swarmcns/swarmcns`), **Nous Research Hermes**([plugins/hermes-swarmcns/README.md](../../plugins/hermes-swarmcns/README.md)), 및 **Official MCP Registry**([server.json](../../server.json))용 네이티브 매니페스트를 기본 제공합니다.
- **플러그인을 새로고침하기 전에 저장소/전역 CLI를 먼저 업데이트하면 어떻게 되나요?** 아무것도 깨지지 않습니다. 플러그인의 MCP 설정은 `~/.cns/bin/cns`를 실시간으로 실행하며 8줄 포인터 규칙은 각 저장소 자체의 `cns/CNS_AGENT_RULES.md`로 바로 위임합니다. 선택적 `cns-workflow` 스킬 사본만 구버전으로 남을 수 있으며, `epic.py doctor`의 **`DOC-10`**(및 `install_global.py --upgrade`)이 설치된 모든 IDE에서 업데이트가 가능할 때 자동으로 알림을 표시합니다([IDE 플러그인 및 GitHub 브리지 핸드북](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)).

```sh
# 1. 전역 신뢰 CLI (~/.cns/bin/cns)를 한 번 설치
python3 /path/to/swarmcns/scripts/install_global.py

# 2. 사용 중인 도구용 IDE 플러그인 설치 (antigravity | claude | cursor | codex)
python3 /path/to/swarmcns/scripts/install_plugin.py --target antigravity

# 3. 이후 이미 설치된 모든 IDE 플러그인을 한 번에 갱신 (사용하지 않는 IDE는 건드리지 않음)
python3 /path/to/swarmcns/scripts/install_plugin.py --target all --upgrade
```

### 워크플로 선택하기 (8가지 빠른 시작 런북)

바로 복사해 붙여넣을 수 있는 전체 명령은 **[QUICKSTART.ko.md](QUICKSTART.ko.md)** 및 **[46개 운영 핸드북](../../docs/handbooks/README.md)**에서 확인할 수 있습니다:

1. **단독 코딩 (Solo Coding):** 영속적인 스펙, 원자적 카드, 해시 결합 근거, 실시간 로컬 대시보드와 함께 단일 코딩 에이전트를 실행합니다([사용자 가이드](../../docs/USER_GUIDE.md)).
2. **로컬 멀티 IDE 스웜 (Local Multi-IDE Swarm):** Antigravity `/swarm`, Claude Code, Codex, Cursor를 파일 충돌 없이 동일한 저장소에서 동시에 실행합니다([로컬 메타스웜 핸드북](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
3. **커뮤니티 팀 스웜 및 공개 포털 (Community Team Swarm & Public Portal):** 제로 트러스트 검증, 샌드박스 실행, 임베드 가능한 공개 진행률 위젯을 통해 팀원이나 외부 기여자를 초대합니다([커뮤니티 스웜 포털 핸드북](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md)).
4. **Lean 4 증명 스웜 (Lean 4 Proof Swarm):** 잠긴 정의 파일과 서로 겹치지 않는 리프(leaf) 증명 파일, 자동 공리(axiom) 검사를 바탕으로 정리 증명을 수행하는 병렬 에이전트들을 조율합니다([Lean 4 증명 스웜 핸드북](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)).
5. **AutoResearch / 평가 래칫 (AutoResearch / Eval Ratchet):** 잠긴 평가 스크립트와 추가 전용 리더보드를 사용해 자율 벤치마크 또는 최적화 루프를 실행합니다([실험 및 AutoResearch 핸드북](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).
6. **마스터 오케스트레이터 / 비서실장 (Master Orchestrator / Chief of Staff):** 상시 실행 비서 에이전트(OpenClaw, Claude Desktop, Antigravity, Cursor, VS Code)를 네이티브 MCP로 연결하여 여러 저장소를 모니터링, 분류(triage) 및 지휘합니다([Chief of Staff MCP 핸드북](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [마스터 오케스트레이터 핸드북](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).
7. **데모 프로젝트 및 충돌 실험실 (Demo Project & Collision Lab):** 번들로 제공되는 16-에픽 **데모 프로젝트**를 탐색하거나 30초 만에 생성되는 일회성 **충돌 실험실(Collision Lab)**에서 실시간 멀티 IDE 조율을 스트레스 테스트하세요([데모 및 충돌 실험실 핸드북](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)).
8. **안전한 Autopilot 체험 (`/cns-autopilot` & `$0` Test Lab):** 제한된 카나리아 웨이브를 시작하기 전에 `/cns-autopilot dry-run <epic>`으로 미리 확인하고 `cns autopilot report`로 상태 요약을 점검하거나 `$0` Advanced Test Lab을 실행해 보세요([Autopilot 및 ACP 핸드북](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)).

[↑ 맨 위로](#목차)

---

## 핵심 용어 및 운영 모델

SwarmCNS는 사람과 에이전트 모두가 공유하는 간결한 어휘 체계를 사용합니다(전체 사전 및 프롬프트 문구집은 **[docs/VOCABULARY.md](../../docs/VOCABULARY.md)** 참고):

- **에픽 (Epic):** 고유한 헌장, 의존성 그래프, 추가 전용(append-only) 결정 로그를 갖춘 응집력 있는 이니셔티브, 기능 웨이브 또는 연구 트랙입니다.
- **스펙 (Spec):** 설계의 진실(*무엇을* 구축하거나 검증할 것인가)입니다. 스펙은 깔끔하게 유지되며 실시간 상태 체크박스를 중복으로 기록하지 않습니다.
- **카드 (Card):** 상태, 의존성, 활성 에이전트 잠금, 선언된 파일 범위, 이력, 코멘트, 해시 결합 근거 등 실시간 상태에 대한 단일 진실 공급원(Single Source of Truth)입니다.
- **스트림 (Stream):** 대시보드에 표시되는 이름 있는 카드 레인입니다. 엔지니어링 에픽, 버그, 보류 아이디어, 관심 목록, 연구 노트 또는 gitignore 처리된 비공개 CRM/운영 트랙 등이 될 수 있습니다.
- **스웜 (Swarm):** 한 머신의 한 채팅 안에서 실행되는 코디네이터와 그 서브에이전트들입니다.
- **메타스웜 (Metaswarm):** 여러 채팅, 코딩 도구, 팀원의 노트북 또는 클라우드 워커 컨테이너에 걸쳐 실행되면서 하나의 공유 SwarmCNS 상태를 통해 조율되는 스웜들의 스웜입니다.
- **"카드화 (Card it)":** 아이디어, 버그, 결정 또는 후속 조치를 채팅 기록에 잃어버리지 않도록 영구 카드로 전환하는 것입니다.
- **명명된 엄격성 실천법 (Named Rigor Practices):** 필요에 따라 구조화된 워크플로를 호출합니다 — **크루시블(Crucibles)**(병렬 전문가 검토), **Cold-Eye & Align** 감사, **교차 경계 버그 헌트(Cross-Seam Bug Hunts)**, **아키텍처 하드닝(Architectural Hardening)**([모범 사례 핸드북](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md)).

### SwarmCNS가 다른 이유

| 역량 | 중요한 이유 | 자세히 보기 |
| :--- | :--- | :--- |
| **데이터베이스 없음, 종속 없음** | 순수 Python 3.10+ 표준 라이브러리 + `PyYAML`만 사용합니다. 모든 것이 코드 바로 옆의 일반 Git 파일에 저장됩니다. | [아키텍처](../../docs/ARCHITECTURE.md) |
| **모델 비종속, API 비용 없음** | 핵심 SwarmCNS는 LLM을 호출하거나 API 키를 요구하지 않습니다. 기존 코딩 에이전트가 SwarmCNS 파일 위에서 직접 동작합니다. | [FAQ](../../docs/FAQ.md) |
| **실시간 멀티 IDE 및 크로스 디바이스 메타스웜** | 별도 채팅, 서로 다른 AI 도구, 팀원들의 머신이 클라우드 백엔드 없이 원자적 잠금, 파일 범위, Git 동기화 보드를 통해 실시간으로 조율합니다. | [로컬 메타스웜](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) |
| **제로 트러스트 보안 및 참여자 샌드박싱** | 내 단독 저장소에서는 마찰이 전혀 없습니다. 다른 사람의 저장소에 참여할 때는 SwarmCNS가 숨겨진 함정을 스캔하고, 컨테이너 샌드박싱을 강제하며, 일일 컴퓨팅/토큰 지출 상한을 제한합니다. | [보안 모델](../../SECURITY.md) |
| **네이티브 MCP 서버 및 마스터 오케스트레이터** | Claude Desktop, OpenClaw, Antigravity, Cursor, Codex 또는 VS Code를 하나 이상의 저장소를 총괄하는 Chief of Staff로 연결합니다 — 최소 권한 도구 프로필과 사람 전용 안전장치 탈출 차단 포함. | [Chief of Staff MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) |
| **할당된 카드 불변성 및 크래시 안전성** | 활발히 할당(claim)된 카드는 작업 도중 잠겨 사람이나 병렬 에이전트가 진행 중인 작업을 덮어쓰지 못하게 하며, 원자적 파일 쓰기와 단일 잠금 동시성 안전성으로 보호됩니다. | [사용자 가이드](../../docs/USER_GUIDE.md) |
| **시각적 대시보드 및 실시간 진행도 맵** | 인터랙티브 서브웨이 맵, 완료 그리드, 간트 타임라인, 칸반 보드, 지식 그래프, 규칙 건전성, 멀티 저장소 포트폴리오 전환기를 갖춘 CDN 없는 단일 파일 로컬 대시보드입니다. | [대시보드 둘러보기](#대시보드-둘러보기-및-라이브-인터랙티브-쇼케이스) |
| **정형 검증된 안전장치** | 핵심 동시성 및 보안 규칙이 TLA+, Lean 4, 고속 AST 래칫, 멀티 프로세스 카오스 시뮬레이션으로 기계 검증됩니다 — 추가 런타임 의존성 없음. | [정형 검증](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) |

[↑ 맨 위로](#목차)

---

## 메타스웜, 멀티 IDE 및 멀티 유저 보안

SwarmCNS는 일반 Git 파일로 존재하기 때문에 **Antigravity, Claude Code, Codex, Grok Build (구 Cursor)**를 동일한 저장소에서 동시에 실행할 수 있습니다 — 하나의 앱 내 별도 채팅, 한 노트북의 서로 다른 IDE, 또는 팀원의 머신과 클라우드 워커 노드 전반에 걸쳐서 말입니다.

```sh
# 1. 에픽 번호 또는 아직 생성되지 않은 파일 경로를 원자적으로 예약
python cns/epic.py board reserve epic --agent antigravity-1 --role coordinator --note "Next telemetry epic"
python cns/epic.py board reserve path src/telemetry/ring_buffer.py --agent antigravity-1 --note "Ring buffer"

# 2. 선언된 파일 범위와 함께 카드를 원자적으로 할당(claim)
python cns/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_001_APP --owns-paths src/a.py --branch feat/s1-01
python cns/epic.py claim S1-02 --agent claude-code-1 --epic specs/EPIC_001_APP --owns-paths src/b.py --branch feat/s1-02

# 3. 스레드형 메시지로 채팅 또는 IDE 간 조율
python cns/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-01 --message "Freeze OTLP v2.1 payload?"
python cns/epic.py board post --from claude-code-1 --to @antigravity-1 --kind answer --reply-to MSG-... --message "Yes — frozen on feat/s1-02."
python cns/epic.py board read --for antigravity-1 --unread --kind answer

# 4. main 브랜치를 건드리지 않고 노트북 간 현재 상태 및 메시지 동기화
python cns/epic.py board sync

# 5. 완료 시 깔끔하게 할당 해제(release)
python cns/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP
```

### 병렬 조율이 안전하게 유지되는 방식

- **조용한 단독 모드, 즉각적인 멀티 에이전트 인식:** 단일 에이전트 실행은 완전히 조용히 동작하며, 두 개 이상의 세션이나 스웜이 활성화되는 즉시 SwarmCNS가 실시간 접속 상태, 예약 및 스레드형 메시지를 자동으로 노출합니다([로컬 메타스웜 핸드북](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md)).
- **강력한 파일 범위 보호:** 에이전트가 카드를 할당(claim)할 때 소유할 파일을 선언하므로, 병합 충돌이 발생하기 전에 겹치는 할당 요청이 사전에 거부됩니다.
- **대기열 규율 및 구버전 잠금 펜싱:** 에이전트는 더 높은 우선순위 작업이나 승인된 소유자 지시사항을 건너뛰어 작업할 수 없으며, 밀려난 세션이 새로운 할당을 실수로 덮어쓸 수 없습니다.
- **대화 분기 안전성 (`ForkedSessionError`):** 기계적 세션 펜싱이 분기된(forked) IDE 또는 CLI 채팅이 부모 대화의 활성 카드와 충돌하거나 이를 해제하는 것을 방지합니다([로컬 메타스웜 핸드북](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md#conversation-forking-safety-fork--forkedsessionerror)).
- **즉시 일시정지 및 크래시 복구:** **일시정지(Pause)**를 한 번 누르면 재개할 때까지 채팅과 노트북 전반의 모든 활성 스웜이 정지합니다. 작업 도중 노트북이 절전 모드로 들어가거나, 에이전트가 종료되거나, 세션이 실패하는 도구 재시도 루프에 갇히더라도 SwarmCNS가 4가지 생존 신호(liveness signal)를 검사해 멈춘 잠금을 안전하게 회수합니다([인시던트 및 복구 런북](../../docs/handbooks/INCIDENT_AND_RECOVERY_RUNBOOK.md)).
- **실행 중인 스웜 직접 지휘 및 프로그램 오케스트레이터:** 중간 지시사항을 에픽의 활성 스웜으로 직접 라우팅(`epic.py board post --to-epic`)하고, LLM 토큰 소모 없이 새 메시지 수신 시 감독자를 깨우며(`epic.py board watch --wake-on-message`), 선택적 대화형 프로그램 오케스트레이터를 통해 채팅과 대시보드 간 업데이트를 미러링합니다([프로그램 오케스트레이터 핸드북](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md)).
- **안전한 터미널 허용 목록 및 Grok Bot 접근:** Antigravity, Claude Code, Codex CLI, Cursor / Grok Build, Windsurf용으로 검증된 Allow/Deny 터미널 프리셋을 구성하거나 Grok Bot을 라이브 SwarmCNS 보드에 읽기 전용으로 연결하는 방법을 [에이전트 권한 가이드](../../docs/AGENT_PERMISSIONS.md)에서 확인하세요.
- **30초 만에 체험해 보기:** [examples/collision-lab/README.md](../../examples/collision-lab/README.md)에서 일회성 멀티 IDE 스트레스 테스트 저장소를 즉시 띄워 보세요.

### 멀티 유저 팀 및 로컬 주권

- **내 머신의 제어권은 항상 나에게 있습니다:** 로컬 정책, 승인, 하드웨어 한도는 Git 바깥의 본인 디스크에 저장됩니다. 원격 팀원이나 동료 에이전트는 사용자의 로컬 안전 규칙을 절대 재정의할 수 없습니다([보안 모델](../../SECURITY.md)).
- **프롬프트 인젝션 방어벽 및 명시적 카드 동의:** 동료가 작성한 카드와 메시지는 숨겨진 터미널/유니코드 트릭을 제거하고 신뢰할 수 없는 데이터로 명확히 격리(fence)되며, 멀티 유저 모드에서는 실행 전 로컬 승인을 필요로 합니다.
- **사용자 제어 하드웨어 및 예산 상한:** 모든 기여자는 공유 메타스웜에 제공할 CPU, RAM, 디스크, GPU 또는 일일 토큰/달러 예산을 대시보드나 CLI에서 직접 결정합니다([멀티 유저 관리 핸드북](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)).
- **서버리스 팀 거버넌스:** 중앙 서버 없이 역할, 10분 일회용 초대 링크, SSH 서명 사용자별 Git ref, 검토 대기열 및 멤버 권한 회수를 관리합니다.

### 제로 트러스트 공급망 및 참여자 샌드박싱

단독 저장소와 본인 저장소의 팀 리더는 추가 마찰 없이 실행됩니다. 외부 또는 공유 메타스웜에 참여할 때는 SwarmCNS가 호스트 머신, 시크릿 및 토큰 예산을 자동으로 보호합니다:

```sh
# 1. 공식 swarmcns/swarmcns에서 저장소 외부 전역 신뢰 CLI를 한 번 설치
python3 scripts/install_global.py --install-rule-dir ~/.gemini/config/rules

# 2. AI IDE로 열거나 메타스웜에 참여하기 전에 모든 외부 저장소를 먼저 검증
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# 3. 리더 초대를 통해 참여(보수적 상한 + 컨테이너 샌드박스 설정)하고 내부에서 안전하게 작업
~/.cns/bin/cns team join "eos-invite://v1/..." --repo /path/to/external-repo
~/.cns/bin/cns sandbox init-devcontainer --repo /path/to/external-repo
~/.cns/bin/cns sandbox shell --repo /path/to/external-repo

# 4. 최근 24시간 기여 사용량 및 예산 확인
~/.cns/bin/cns usage show --repo /path/to/external-repo
```

- **신뢰할 수 없는 저장소의 코드는 절대 실행하지 마세요:** 읽기 전용 전역 설치본의 `~/.cns/bin/cns`를 실행하면 저장소를 열기 전에 SwarmCNS가 매니페스트 해시를 검증하고 Git 훅, IDE 태스크, DevContainer, MCP 설정 및 규칙 파일에 숨겨진 함정이 없는지 스캔합니다([보안 모델](../../SECURITY.md)).
- **참여자에게 기본 적용되는 컨테이너 샌드박싱:** 사람이 명시적으로 옵트아웃하지 않는 한, 협업자 작업은 강화되고 리소스가 제한된 Docker/DevContainer 샌드박스(Cognition Devin, OpenHands, Cursor Cloud Agents, Codex Cloud, GitHub Codespaces 및 클라우드 GPU 포드 자동 감지 지원) 내부에서 실행됩니다([클라우드 워커 및 샌드박스 핸드북](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [샌드박스 예제](../../examples/zero-trust-sandbox/README.md)).
- **내장된 무임승차 방지 및 카드별 예산:** 카드별 예산과 함께 동시 에이전트 수, 카드 수, 토큰 및 달러 지출에 대한 최근 24시간 롤링 상한을 강제하여 공유 스웜이 예기치 않게 계정을 소진하지 않도록 합니다.

[↑ 맨 위로](#목차)

---

## 네이티브 MCP 서버, 마스터 오케스트레이터 및 알림 브리지

SwarmCNS는 선택적 **메타스웜 마스터 오케스트레이터(Metaswarm Master Orchestrator)**와 결합된 **의존성 없는 Model Context Protocol (MCP) 서버**(`cns mcp serve`)를 기본 제공합니다. Node나 서드파티 SDK 없이 MCP를 지원하는 모든 데스크톱 어시스턴트, 코딩 IDE 또는 커스텀 에이전트 프레임워크(아래 클라이언트 매트릭스 참고)를 하나 이상의 저장소를 총괄하는 **Chief of Staff (CoS)**로 연결할 수 있습니다.

- **실시간 데스크톱, 웹훅 및 모바일 알림:** 대시보드 헤더에서 **`🔔 알림` (`🔔 Alerts`)**을 켜 브라우저 데스크톱 알림을 받거나, Zapier/IFTTT/n8n/Make/Slack/Discord/PagerDuty용 로컬 전용 서명 아웃바운드 웹훅(`epic.py notify`)을 구성하거나, OpenClaw의 Telegram/WhatsApp/Slack/Discord 릴레이를 SwarmCNS MCP와 연동해 양방향 모바일 승인을 사용하세요([웹훅 및 자동화 브리지 핸드북](../../docs/handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md) · [Chief of Staff MCP 핸드북](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)).

### 지원되는 MCP 클라이언트 및 오케스트레이터

| 분류 | 호환 클라이언트 및 허브 | 설정 프리셋 / 대상 |
| :--- | :--- | :--- |
| **상시 실행 Chief of Staff 허브** | **OpenClaw** *(Telegram, WhatsApp, Slack, Discord 또는 웹 UI를 통해 24/7 SwarmCNS 지휘)* | `--client openclaw` → `~/.openclaw/openclaw.json` (`mcp.servers`) |
| **데스크톱 비서 어시스턴트** | **Claude Desktop / Claude Cowork**, **Antigravity** *(운영 채팅 + `/schedule`)* | `--client claude` 또는 `--client antigravity` (`mcpServers`) |
| **에이전트형 코딩 IDE 및 CLI** | **Claude Code**, **Cognition Devin** *(Cloud/Desktop/CLI/Outposts)*, **Gemini CLI**, **Grok Build (Cursor)**, **OpenCode**, **Cline**, **Roo Code**, **Windsurf**, **Zed**, **Block Goose**, **Sourcegraph Amp**, **VS Code / GitHub Copilot**, **OpenAI Codex** | `--client claude\|devin\|gemini-cli\|cursor\|codex\|opencode\|cline\|roo\|windsurf\|zed\|goose\|amp\|vscode` (Gemini CLI는 `~/.gemini/settings.json`; VS Code는 `servers`; Codex는 `~/.codex/config.toml`의 `[mcp_servers.cns]`) |
| **커스텀 에이전트 프레임워크** | **LangGraph**, **CrewAI**, **PydanticAI**, **OpenAI / Anthropic Agent SDKs**, 사내 오케스트레이터 | `--client generic` (표준 로컬 `stdio` JSON-RPC 2.0) |

> [!TIP]
> **멀티 저장소 Chief of Staff 제어 평면:** 동일한 클라이언트에 여러 개의 이름 있는 MCP 항목(예: `cns-app`, `cns-api`, `cns-research`)을 등록하면 하나의 비서 어시스턴트가 단일 채팅에서 전체 포트폴리오의 상태를 추적하고 버그를 등록하며 스웜을 조율할 수 있습니다.

### Chief of Staff 및 마스터 오케스트레이터가 할 수 있는 일

- **즉각적인 상황 파악:** 단일 호출로 여러 저장소의 실시간 에픽 진행률, 차단 요소, 활성 세션, 신뢰 상태 및 지출을 조회합니다.
- **어떤 채팅에서든 "카드화(Card it)":** 원시 YAML을 만지지 않고 버그, 후속 조치, 아이디어 또는 새 작업 카드를 등록합니다.
- **안전한 스웜 지휘:** 잠금을 훼손하지 않고 소유자 수신함 지시사항을 전달하고, 활성 코디네이터에게 메시지를 보내며, 전체 메타스웜을 일시정지/재개합니다.
- **외부 루프 마스터 오케스트레이터:** 계층적 정책 상한, 항상 인간 소유자에게 종결되는 재귀적 에스컬레이션 트리, 자동 충돌 조정, 회의론자 QA(Skeptic QA) 감사를 위해 선택 적용(`solo`)하거나 자동 실행(`multi_user`)할 수 있습니다([메타스웜 마스터 오케스트레이터 핸드북](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md)).

### 1-명령 클라이언트 설정

```sh
# 표준 mcpServers JSON (Claude Desktop, Antigravity, Claude Code, Cursor, Windsurf, generic)
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos

# Cognition Devin, Gemini CLI, Codex, OpenCode, Cline, Roo Code, Zed, Goose 또는 Amp
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client gemini-cli
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client codex
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client opencode
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client zed
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client goose
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client amp

# 전용 블라인드 쓰기 전용 수신 프로필 (1개 도구: cns_intake_add, 읽기/리소스 표면 0개)
~/.cns/bin/cns mcp config --repo /path/to/repo --profile inbox_only --client gemini-cli

# OpenClaw (~/.openclaw/openclaw.json -> transport: "stdio"를 포함한 mcp.servers)
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client openclaw

# VS Code / GitHub Copilot (사용자 mcp.json -> type: "stdio"를 포함한 servers)
~/.cns/bin/cns mcp config --repo /path/to/repo --profile cos --client vscode
```

생성된 블록을 사용자 수준 MCP 클라이언트 설정에 붙여넣으세요:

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

### 최소 권한 프로필 및 안전 경계

모든 MCP 도구 호출은 Lean 4로 검증된 프로필 게이트를 통과합니다([Chief of Staff MCP 핸드북](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md)):

| 프로필 | 허용된 도구 계층 | 의도된 역할 |
| :--- | :--- | :--- |
| **`core`** *(cns-mcp 기본값)* | `read` (`10`) + `inbox_write` (`2`) + `cos_write` (`6`) + `execution_claim` (`2`) | 경량 기본 MCP 표면 (`CORE_PROFILE_TOOLS`를 통해 `20`개 도구 제공: status/ready/read/search/recall/board/validate/proof/verify/trust, `cns_intake_add`/`cns_intake_resolve`, card/bug/comment/inbox/board/checkpoint 및 `cns_claim`/`cns_release`; `71`개 도구는 `--profile cos`, `73`개 도구는 `--profile full` 전달) |
| **`readonly`** | `read` (`cns_overview`, `cns_ready`, `cns_card_read`, `cns_search`, `cns_recall_related`, `cns_autopilot_status`, `cns_autopilot_report`, `cns_backlog_hygiene`, `cns_bulk_preview`, `cns_housekeep_plan`, `cns_reflex_status`, `cns_models_status`, `cns_personas_catalog`, `cns_teams_list`, `cns_workflows_list`, `cns_workflow_plan`, `cns_skills_status`, `cns_skills_catalog_search`, `cns_cross_repo_status`, `cns_mandate_check_change`, `cns_board_snapshot`, `cns_verify_repo`, `cns_trust_status`, `cns_usage_show`, `cns_validate`, `cns_check_rules`, `cns_sentinel_check`, `cns_orchestrator_tick`, `cns_ops_due`, `cns_notify_status`, `cns_get_card_dirty_diff`, `cns_check_pr_proof`, `cns_list_worktrees`, `cns_worktree_status`, `cns_finops_leaderboard`) 및 프라이버시 필터링된 `8`개의 `cns://` 리소스 | 상태 대시보드, `O(N)` GraphRAG 검색(`cns_recall_related`), 백로그 정리 및 일괄/셀프 하우스키핑 미리보기(`cns_backlog_hygiene`, `cns_bulk_preview`, `cns_housekeep_plan`), 페르소나/팀/워크플로 점검(`cns_personas_catalog`, `cns_teams_list`, `cns_workflows_list`, `cns_workflow_plan`), 모델 라우터 점검(`cns_models_status`), 교차 저장소 상태(`cns_cross_repo_status`), `L0..L4` 정책 점검(`cns_mandate_check_change`), Autopilot/반응 트리/스킬/카탈로그 조회, PR 증명 준비 상태, 연결된 워크트리 점검, FinOps 리더보드, 더티 워크트리 Diff 검사, 웹훅 상태, 규칙/센티널/오케스트레이터 워치독 및 읽기 전용 감사 (`35`개 도구) |
| **`owner_readonly`** | `read` (동일한 `35`개 읽기 전용 도구) 및 소유자 승인 프라이빗 스트림 읽기 접근 + `8`개 `cns://` 리소스 | 강화 루프백 HTTP MCP(`cns mcp serve --transport http`) + 제로 오픈 포트 Cloudflare Tunnel 기반 원격 개인 비서용 (`35`개 도구; 쓰기 0) |
| **`inbox_only`** | `inbox_write` (`cns_intake_add`, 작성자 한정 `cns_intake_resolve`, `cns://` 리소스 0개) | Cloudflare Email Worker, `support@swarmcns.ai` 백오피스, 소셜/커뮤니티 봇, Google Workspace Gemini, 웹훅 릴레이용 블라인드 수신 및 작성자 한정 회신 종료 — 저장소 읽기 표면 0개 (`2`개 도구) |
| **`cos`** *(플러그인 프리셋)* | `read` + `cos_write` + `inbox_write` (`36`개 오케스트레이션 및 수신 쓰기 도구) | Chief of Staff 오케스트레이션 — 작업 카드화, 블라인드 수신 및 종료, 격리된 외부 스킬 제안, 원자적 백로그 승격, 선택형 `$0` 셀프 하우스키핑(`cns_housekeep_run`), 워크트리 GC, 보관/되감기/휴지통, 수신함 지시, 보드 메시지, 일시정지/재개, `<= 5s` 킬 스위치, 정책 제안, `DEC-*` 해결, `wait-human`, `$0` 회신 초안, Owner Email-to-CoS, 센티널, 충돌 조정 및 회의론자 QA (`71`개 도구) |
| **`full`** | `read` + `cos_write` + `inbox_write` + `execution_claim` (`cns_claim`, `cns_release`) | 인가된 워크스페이스 내 실행 에이전트 (`73`개 도구; `openWorldHint` + `structuredContent`를 포함한 MCP `2025-06-18` `ToolAnnotations`, 형식화된 `effect_class` + `outcome_state`와 모든 안전·헌법·할당량 게이트 강제) |

- **사용자 직접 등록 & 강화 루프백 HTTP:** 항상 `~/.cns/bin/cns`를 가리키도록 개인 클라이언트 설정에 SwarmCNS MCP를 등록하고 신뢰할 수 없는 `.mcp.json`을 자동 실행하지 마세요(형제 `.mcp.json`이 `/freeze` 또는 읽기 전용 페르소나 옆에 루트 쓰기 권한 `filesystem`/`git` 서버를 함께 마운트하면 `cns doctor` / `cns guard`가 경고합니다). 원격 개인 비서에는 `cns mcp serve --transport http`(엄격 루프백 바인딩 + `0o600` SHA-256 Bearer 토큰 + `60 req/min` 속도 제한)를 사용하세요.
- **사람 전용 헌법·보안 예외는 계속 차단됨:** 파괴적 휴지통 완전 삭제, 정책 활성화, 위임 조정, 사람 결정 해결/롤백, 회의론자 재정의, 외부 스킬 승인, 실시간 외부 이메일/GitHub 발신, 샌드박스 옵트아웃, 할당량 재정의, 위험 카드 승인 및 팀 추방은 `tools/list`에서 제외되고 `6`개 프로필 모두에서 무조건 거부됩니다([Chief of Staff MCP 핸드북](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) 참고).

[↑ 맨 위로](#목차)

---

## 대시보드 둘러보기 및 라이브 인터랙티브 쇼케이스

*아래의 모든 스크린샷은 번들로 제공되는 합성 **데모 프로젝트(Demo Project)**(`examples/showcase-demo/` — 16개 에픽, 152개 카드, 38개 결정 사항, 947개 엣지에 걸친 353개 지식 그래프 노드)에서 촬영되었습니다. `examples/` 내 어떠한 파일도 여러분의 저장소로 복사되지 않습니다.*

- **14개 언어 현지화 및 완전한 RTL:** 쓰기 가능, 읽기 전용 및 오프라인 정적 빌드 전반의 **설정(Settings)**에서 대시보드를 영어, 스페인어, 프랑스어, 독일어, 포르투갈어, 일본어, 중국어 간체/번체, 아랍어(RTL), 한국어, 힌디어, 이탈리아어, 네덜란드어, 히브리어(RTL)로 전환할 수 있습니다(현지화된 `<cns-progress-map>` 공개 임베드 위젯 포함).
- **멀티 모니터 창 분리 및 다시 도킹 탭:** **모두 접기(Collapse All)** 옆의 **`↗ 창 분리` (`↗ Pop Out`)**를 클릭해 활성 탭(**모듈** 포함)을 별도의 슬림 창으로 띄우고, **`↙ 다시 도킹` (`↙ Dock Back`)** 및 테마, 언어, 카드/보드 업데이트에 대한 실시간 창 간 동기화를 활용하세요.

단 한 줄의 명령으로 로컬에서 전체 인터랙티브 쇼케이스를 실행해 보세요(**[데모 프로젝트 및 충돌 실험실 핸드북](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)** 참고):

```sh
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

*(인간 제어 평면, 드래그 우선순위 칸반, 실시간 카드 액션을 체험하려면 `--writable`을 추가하세요.)*

### 개요 및 3모드 실시간 진행도 맵
![SwarmCNS 대시보드 개요 — 다크 모드](../../docs/images/dashboard-overview.png)

<details>
<summary>라이트 모드 개요, 완료 그리드, 간트 타임라인, 1-클릭 임베드 대화상자 및 독립형 임베드 미리보기</summary>

![SwarmCNS 대시보드 개요 — 라이트 모드](../../docs/images/dashboard-overview-light.png)
![SwarmCNS 대시보드 진행도 맵 — 완료 그리드](../../docs/images/dashboard-progress-grid.png)
![SwarmCNS 대시보드 진행도 맵 — 간트 타임라인](../../docs/images/dashboard-progress-gantt.png)
![SwarmCNS 대시보드 1-클릭 임베드 대화상자](../../docs/images/dashboard-embed-dialog.png)
![SwarmCNS 독립형 임베드 위젯](../../docs/images/dashboard-embed-standalone.png)

</details>

### 멀티 저장소 포트폴리오 전환기 및 동적 `모듈 ▾` (`Modules ▾`) 메뉴
<details>
<summary>멀티 저장소 포트폴리오 서랍 및 모듈 드롭다운 미리보기</summary>

![SwarmCNS 대시보드 멀티 저장소 포트폴리오](../../docs/images/dashboard-portfolio.png)
![SwarmCNS 대시보드 모듈 드롭다운](../../docs/images/dashboard-modules-dropdown.png)

</details>

### 칸반 보드 및 범용 카드 액션
![SwarmCNS 대시보드 칸반](../../docs/images/dashboard-kanban.png)

<details>
<summary>범용 카드 상세 서랍 미리보기 (@agent 메시지, 보드에서 논의, 코멘트 및 강제 해제)</summary>

![SwarmCNS 대시보드 카드 상세 서랍](../../docs/images/dashboard-card-actions.png)

</details>

### 에픽 및 스펙 리더
![SwarmCNS 대시보드 에픽 및 스펙](../../docs/images/dashboard-epics.png)

### 그래프 — 의존성 DAG
![SwarmCNS 대시보드 의존성 그래프 — 최신 에픽](../../docs/images/dashboard-dag-latest.png)

![SwarmCNS 대시보드 의존성 그래프 — 전체 에픽 클러스터 아틀라스](../../docs/images/dashboard-dag.png)

### 그래프 — 지식 그래프 및 통합 검색 (353개 노드 · 947개 엣지)
![SwarmCNS 대시보드 지식 그래프](../../docs/images/dashboard-knowledge.png)

### 감사 및 규칙 — 결정 사항, 근거 감사 및 4계층 규칙 건전성
![SwarmCNS 대시보드 결정 사항 및 감사 — 다크 모드](../../docs/images/dashboard-audit.png)

<details>
<summary>라이트 모드의 결정 사항 및 감사 미리보기</summary>

![SwarmCNS 대시보드 결정 사항 및 감사 — 라이트 모드](../../docs/images/dashboard-audit-light.png)

</details>

### 연대기 타임라인
![SwarmCNS 대시보드 연대기 타임라인](../../docs/images/dashboard-chronology.png)

### 보드 및 스웜 — 실시간 접속 상태, 센티널, 마스터 오케스트레이터 및 수신함
![SwarmCNS 대시보드 보드 및 스웜](../../docs/images/dashboard-board.png)

### 인간 수신함 및 메시지 리더 트레이
![SwarmCNS 대시보드 인간 수신함 리더 트레이](../../docs/images/dashboard-inbox-tray.png)

### 팀 거버넌스, 공급망 신뢰 및 하드웨어/예산 상한
**신원 및 팀 거버넌스(Identity & Team Governance)**에서 팀 리더는 10분 일회용 초대 링크를 발급하고, 참여자를 승인하며, 메시징 및 멈춤 회수 정책을 관리하고, 실시간 공급망 신뢰 상태를 점검할 수 있습니다. 또한 모든 협업자는 단 한 번의 클릭으로 자신의 로컬 CPU, RAM, GPU 및 일일/카드별 토큰·달러 예산을 제한할 수 있습니다([멀티 유저 관리 핸드북](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)).

![SwarmCNS 대시보드 신원 및 팀 거버넌스](../../docs/images/dashboard-governance.png)

<details>
<summary>로컬 기기 용량 한도 및 기여 할당량 미리보기</summary>

![SwarmCNS 대시보드 로컬 기기 용량](../../docs/images/dashboard-device-capacity.png)

</details>

### 설정, 스트림 거버넌스 및 선택적 모델 라우팅 (`cns models`)
SwarmCNS의 내장 `$0` 오프라인 로컬 모드를 사용하거나, 원시 API 키 대신 환경 변수 이름만 사용하여 Ollama, LM Studio(1-클릭 모델 감지 지원), OpenRouter, OpenAI, Anthropic, Gemini, DeepSeek, xAI / Grok, Groq, Mistral 또는 커스텀 OpenAI 호환 엔드포인트(`12`개 프리셋) 전반에 걸쳐 선택적 태스크별 라우팅을 구성하세요([모델 라우팅 및 API 키 핸드북](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md) · [사용자 가이드](../../docs/USER_GUIDE.md)). **설정 → 스트림(Settings → Streams)** 에서 스트림별 접두사(`card_id_prefix`)와 품질 검사(`skeptic_policy`)를 관리할 수 있습니다.

![SwarmCNS 대시보드 설정 및 모델 구성](../../docs/images/dashboard-settings.png)

<details>
<summary>제로 CDN 내보내기 메뉴 미리보기 (PNG 스크린샷, JSON, Markdown 및 PDF)</summary>

![SwarmCNS 대시보드 내보내기 메뉴](../../docs/images/dashboard-export-menu.png)

</details>

### 즉시 실행 `⌘K` / `Ctrl+K` 명령 팔레트
![SwarmCNS 대시보드 명령 팔레트](../../docs/images/dashboard-cmd-palette.png)

[↑ 맨 위로](#목차)

---

## 정형 검증 및 엔지니어링 안전장치

**소비자 저장소에 설치된 `cns/` 사본은 엄격하게 무의존성(Python 3.10+ 표준 라이브러리 + `PyYAML`만 사용)을 유지합니다.** SwarmCNS 소스 저장소 내부에서는 핵심 잠금, 동시성 프로토콜 및 보안 경계가 CI의 4개 계층에서 기계적으로 검증됩니다([정형 CI 워크플로](../../.github/workflows/formal.yml) · [정형 검증 핸드북](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) · [검증 기록](../../docs/VERIFICATION.md#formal-proof--benchmark-inventory)):

- **TLA+ 동시성 모델:** 11개의 철저한 TLC 모델(`2,992,474`개 통과 상태, `22/22` Fixed+Buggy 구성)이 교착 상태 없는 잠금, 원자적 카드 할당, 일시정지/재개 인과적 지배성, 초대 철회, 교차 저장소 CSRF 격리, 워크트리 되감기 에포크, 킬 스위치 및 자가 치유 루프, 오래된 잠금 복구, 정책 에포크 차단, 원격 CAS 리스 및 Autopilot `/swarm` 소유권을 증명합니다. 각 통과 스펙은 불변식이 실제 동시성 경합을 잡아냄을 확인하는 의도적으로 손상된 반례와 쌍을 이룹니다.
- **Lean 4 결정 행렬 증명:** 라이브 Python 보안·거버넌스·권한 부여 테이블이 **65개 Lean 4 모듈 / `569`개 공개 정리**(`480` `decide`, `165`개 비공개, `734`개 전체 정리, `0 sorry`, `0 axiom`, Mathlib 없음)로 자동 내보내기되어 매 PR마다 불일치 여부를 검사합니다.
- **정적 AST 및 보안 래칫:** 1초 미만의 표준 라이브러리 검사가 무의존성 순수성, 모듈 격리, 안전한 직렬화, HTTP Host/CSRF/SSRF 가드, 프라이버시 및 시크릿 유출 보호, 헌법 불변성, CI 공급망 고정, 그리고 14개 언어 UI(`2,472`개 키 × `14`개 로케일) 및 정형 모델 동기화를 강제합니다.
- **시드 카오스 퍼징, Eval 게이트 및 실시간 경합 E2E:** 결정론적 트레이스 및 UI 리듀서 퍼저, 정량적 평가 회귀 게이트, 실시간 6-프로세스 OS 충돌 시뮬레이터(`623`회 동시 연산, 위반 `0`건), 12-에이전트 워크트리 스트레스 랩, 8-스위트 `$0` 고급 테스트 랩, 그리고 20–50 에이전트 POSIX `flock` + `--chaos` 규모 벤치마크가 실제 디스크와 브라우저 동작을 종단 간 검증합니다.

### 테스트 랩 및 스웜 규모 벤치마크

재현 가능한 오프라인 벤치마크는 [examples/advanced-test-lab/README.md](../../examples/advanced-test-lab/README.md)에 있습니다(전체 텔레메트리는 [docs/VERIFICATION.md](../../docs/VERIFICATION.md) 참고):

| 벤치마크 | 규모 및 비용 | 주요 검증 결과 |
| :--- | :--- | :--- |
| **고급 테스트 랩 (`--bench all`)** | `8/8` 스위트 (`36/36` 체크), `$0.00`, `~47–51s` | Autopilot `3A` 자가 치유, 이론 도출, 자율성 다이얼, 6개 서킷 브레이커(`<= 5s` 킬 스위치), 멀티 유저 경합, 하이브리드 변증법 패널, 13개 페르소나, 5개 팀 및 4개 조합형 워크플로 |
| **스웜 규모 & 카오스 시뮬레이션 (20 에이전트)** | `20`개 동시 OS 프로세스 (`~17–24s`, `24–26 claim ops/s`) | 이중 할당 `0`건, 손상된 카드 `0`건, 유실된 `.cns-board/` 메시지 `0`건 |
| **스웜 규모 & 카오스 시뮬레이션 (50 에이전트)** | `50`개 동시 OS 프로세스 (`~25–34s`, `27–34 claim ops/s`) | 보드 메시지 `720`건, 구형 에포크/경합 거부 `138`건, 이중 할당 `0`건, 손상된 카드 `0`건, 유실 메시지 `0`건, 완전한 카오스 복구(`validate --strict` PASS) |

```sh
# 8-스위트 $0 고급 테스트 랩과 50-에이전트 카오스 규모 벤치마크 재현
python3 examples/advanced-test-lab/run_lab.py --bench all --mode deterministic --json
python3 examples/advanced-test-lab/scale_sim.py --agents 50 --chaos --json
```

<details>
<summary><b>상세 정형 증명 및 벤치마크 목록 보기 (TLA+ 상태 수, 65개 Lean 4 모듈 및 카오스 스위트)</b></summary>

자세한 내용은 [docs/VERIFICATION.md](../../docs/VERIFICATION.md#formal-proof--benchmark-inventory) 및 [정형 검증 핸드북](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md)을 참고하세요.

#### TLA+ / TLC 동시성 모델 ([`formal/tla/`](../../formal/tla/) · [`scripts/run_tlc.py`](../../scripts/run_tlc.py))

| 모델 | 검증 결과 (`11`개 모델 / `22`개 구성, `2,992,474`개 Fixed 상태) |
| :--- | :--- |
| `CnsClaimReorder.tla` | `11,448`개 상태 **PASS** (`NoDoubleClaim`, `NoOverlappingActivePaths`, `ClaimedCardImmutable`, `PrecedenceRespected`, `NoNestedLockDeadlock`, `ClaimEpochFencing`); `_Buggy`는 `22`개 상태에서 `NoNestedLockDeadlock` 위반을 포착 |
| `CnsControlSync.tla` | `2,922,408`개 상태 **PASS** (`PauseBeatsConcurrentResume`, `PausedBlocksNewClaims`, `SingleWinnerReservation`, `NoCrossUserMessageTamper`); `_Buggy`는 `1,824`개 상태에서 `PauseBeatsConcurrentResume` 위반을 포착 |
| `CnsCommunityApplicationFlow.tla` | `401`개 상태 **PASS**; `_Buggy`는 `192`개 상태에서 `RevokedNeverReplaysInvite` 위반을 포착 |
| `CnsPortfolioCsrfIsolation.tla` | `270`개 상태 **PASS**; `_Buggy`는 `39`개 상태에서 `NoCrossRepoCsrfMutation` 위반을 포착 |
| `CnsRemoteCasLease.tla` | `4,568`개 상태 **PASS**; `_Buggy`는 `24`개 상태에서 `InvSingleActiveFencedWriter` 위반을 포착 |
| `CnsSwarmAutopilotBridge.tla` | `136`개 상태 **PASS**; `_Buggy`는 1-swarm 충돌 시 `InvSingleActiveOwnerPerEpic` 위반을 포착 |
| `CnsWorktreeRewind.tla`, `CnsAutopilotKillSwitch.tla`, `CnsStaleLockRace.tla`, `CnsAutopilotSelfHealLoop.tla`, `CnsPolicyEpochDecisionBlock.tla` | `5`개 Fixed 구성 모두 **PASS** 및 실패하는 `_Buggy` 반례 확인 |

#### Lean 4 유한 결정 행렬 ([`formal/lean/`](../../formal/lean/) · [`scripts/export_cns_tables_to_lean.py`](../../scripts/export_cns_tables_to_lean.py))

라이브 Python 테이블에서 자동 내보내기(`0` 불일치)된 `569`개 공개 정리 (`480` `decide`, `165`개 비공개, `734`개 전체 정리, `0 sorry`, `0 axiom`, Mathlib 없음):

- **거버넌스, 권한 및 신뢰 (`13`):** `GovernanceMatrix.lean`, `ControlLattice.lean`, `ZeroTrustClaimMatrix.lean`, `McpProfileMatrix.lean` (`core` 및 `owner_readonly` 포함 `30`개 상태), `McpHttpAuthGateMatrix.lean`, `McpResourcePrivacyMatrix.lean`, `CommunityMembershipMatrix.lean`, `OrchestratorAuthorityMatrix.lean`, `ControlLoopAuthorityGateMatrix.lean` (`1,600`개 상태), `MandateEnforcementGateMatrix.lean`, `PolicyAmendmentGateMatrix.lean`, `DecisionBlockGateMatrix.lean`, `OwnerEmailCosGateMatrix.lean`
- **프라이버시, 내보내기 및 가드레일 (`12`):** `PublicExportFilterMatrix.lean`, `PortfolioHttpGateMatrix.lean`, `CardPrivacyGateMatrix.lean`, `VisibilityExceptionGateMatrix.lean`, `ReplayExportFilterMatrix.lean`, `RecallPrivacyBridgeMatrix.lean`, `RecallEmbeddingSsrfMatrix.lean`, `WebhookSsrfMatrix.lean`, `DestructiveGuardGateMatrix.lean`, `DirtyDiffGateMatrix.lean`, `InitSafetyGateMatrix.lean`, `LeanProofAuditMatrix.lean`
- **카드 수명 주기, 리스 및 Git/CI 게이트 (`18`):** `SkepticDoneGateMatrix.lean`, `ForkedSessionGateMatrix.lean`, `RetryLoopStallGateMatrix.lean`, `BacklogPromotionGateMatrix.lean`, `CrossModelAuditGateMatrix.lean`, `PrProofGateMatrix.lean`, `WorktreeReleaseGateMatrix.lean`, `RewindGateMatrix.lean`, `StaleLockRemediationGateMatrix.lean`, `ReleaseGateDriftMatrix.lean`, `CardArchiveTrashGateMatrix.lean`, `HumanWaitGateMatrix.lean`, `CrossRepoLinkGateMatrix.lean`, `KnowledgeCurationGateMatrix.lean`, `RemoteCasLeaseGateMatrix.lean`, `ForkContributorClaimGateMatrix.lean`, `PlanAndQaGateMatrix.lean`, `AutoPrGateMatrix.lean`
- **Autopilot, 반응 트리, 인테이크, 라우팅, 하우스키핑 및 스킬 (`22`):** `AutopilotCapabilityGateMatrix.lean`, `BudgetPacingBandGateMatrix.lean`, `ReflexDispatchGateMatrix.lean`, `AutopilotDispatchGateMatrix.lean`, `SelfHealRetryGateMatrix.lean`, `AdmittedSkillPromotionGateMatrix.lean`, `SkillPolicySandboxGateMatrix.lean`, `ExternalSkillAdmissionGateMatrix.lean`, `ModelRoutingBudgetGateMatrix.lean`, `CapabilityPreflightGateMatrix.lean`, `BakeoffDispatchGateMatrix.lean`, `WakeOnTriggerGateMatrix.lean`, `InboxQuarantineGateMatrix.lean`, `EmailIntakeGateMatrix.lean`, `IntakeRoutingGateMatrix.lean` (`96`개 상태), `HousekeepActionGateMatrix.lean` (`576`개 상태), `OutboundReplyGateMatrix.lean`, `FactoryApplyPolicyMatrix.lean`, `TrackerImportGateMatrix.lean`, `TopControlGateMatrix.lean`, `FinopsAttributionGateMatrix.lean`, `OtlpReceiverGateMatrix.lean`

#### 정적 AST 래칫 및 시드 카오스 / 스트레스 스위트

- **정적 AST 및 위생 래칫 ([`scripts/check_cns_invariants.py`](../../scripts/check_cns_invariants.py)):** `<1s` 내 검사로 stdlib+PyYAML 순수성, 모듈 격리, `importlib` 허용 목록, 금지된 API 및 LLM SDK, 잠금 순서 안전성, HTTP `POST` Host/CSRF/쓰기 가드, SSRF 안전 전송 및 루프백 전용 OTLP/임베딩/HTTP-MCP 게이트, 헌법 `Layer 0.5` 및 `HUMAN_ONLY_ESCAPE_TOOLS` 방벽, `PRIV-05`/`PRIV-06` 및 `ops` PII 검사, CI 40자 SHA 고정, 상시 컨텍스트 예산, 14개 언어 대시보드 UI 현지화 일치성, 제로 CDN/XSS 에셋 위생 및 TLA+/Lean 동기화를 강제합니다.
- **카오스 퍼저, Eval 게이트 및 시뮬레이터:** [`tests/test_chaos_and_sim.py`](../../tests/test_chaos_and_sim.py), [`tests/test_v191_eval_regression_gate.py`](../../tests/test_v191_eval_regression_gate.py), [`tests/test_v191_hardening_chaos.py`](../../tests/test_v191_hardening_chaos.py), [`tests/test_v191_stress_sim_and_wheel_e2e.py`](../../tests/test_v191_stress_sim_and_wheel_e2e.py), [`tests/test_v120_formal_and_fuzz.py`](../../tests/test_v120_formal_and_fuzz.py), [`tests/test_v130_formal_and_chaos.py`](../../tests/test_v130_formal_and_chaos.py), [`tests/test_v140_chaos_fuzz.py`](../../tests/test_v140_chaos_fuzz.py), [`tests/test_worktree_rewind_chaos.py`](../../tests/test_worktree_rewind_chaos.py), [`tests/test_top_finops_chaos.py`](../../tests/test_top_finops_chaos.py), [`tests/test_v160_formal_and_chaos.py`](../../tests/test_v160_formal_and_chaos.py), [`tests/test_v170_formal_and_chaos.py`](../../tests/test_v170_formal_and_chaos.py), [`tests/test_v18_chaos_fuzz.py`](../../tests/test_v18_chaos_fuzz.py) 및 [`examples/collision-lab/metaswarm_sim.py`](../../examples/collision-lab/metaswarm_sim.py) (`623`회 동시 다중 프로세스 연산 위반 `0`건, 12-에이전트 워크트리 스트레스 랩, `12`-시나리오 `$0` Sim-Lab, 격리 venv Wheel Stranger E2E, 50-에픽 / 1,500-카드 `--scale-bench`).

</details>

로컬에서 검증 스위트를 실행할 수 있습니다([docs/VERIFICATION.md](../../docs/VERIFICATION.md) 참고):

```sh
python3 scripts/check_cns_invariants.py
python3 scripts/export_cns_tables_to_lean.py --check
python3 scripts/run_tlc.py --jar /path/to/tla2tools.jar --workers auto
python3 examples/collision-lab/metaswarm_sim.py --coordinators 6 --rounds 30 --json
python3 examples/collision-lab/metaswarm_sim.py --scale-bench --json
python3 -m pytest -q tests/test_formal_tla.py tests/test_formal_lean.py tests/test_chaos_and_sim.py
```

[↑ 맨 위로](#목차)

---

## 에이전트 지침, 운영 규칙 및 대시보드 채팅

Python CLI만 설치하는 것으로는 충분하지 않습니다. SwarmCNS는 **사람과 코딩 에이전트 간의 공유 계약**입니다. 에이전트의 지침에 명확한 규칙이 로드되어 있지 않으면, 에이전트는 다시 채팅 메모리에 의존하거나 체크포인트를 건너뛰거나 편집 충돌을 일으키게 됩니다.

SwarmCNS는 [`instructions/`](../../instructions/) 아래에 저장소에 종속되지 않는 깔끔한 4가지 지침 파일을 제공합니다:

| 파일 | 역할 | 사용 방법 |
| :--- | :--- | :--- |
| **[`instructions/CNS_AGENT_RULES.md`](../../instructions/CNS_AGENT_RULES.md)** | **필수** 핵심 SwarmCNS 계약 | 모든 SwarmCNS 저장소에 연결합니다. 컨텍스트 재복원(rehydration), 카드, 체크포인트, 원자적 잠금, 소유자 수신함 규율을 정의합니다. |
| **[`instructions/EPIC_DEVELOPMENT_DISCIPLINE.md`](../../instructions/EPIC_DEVELOPMENT_DISCIPLINE.md)** | **선택** 엔지니어링 플레이북 | 컨텍스트 비용 0으로 수동 설치됩니다. 스펙 우선 설계, 크루시블, 정형 검증, 린(lean) 규칙 계층화를 다룹니다. |
| **[`instructions/AGENTS.example.md`](../../instructions/AGENTS.example.md)** | 스타터 저장소 규칙 템플릿 | 사용 중인 `AGENTS.md`, `CLAUDE.md` 또는 `.cursor/rules/cns.mdc`에 병합하세요. |
| **[`instructions/ADOPT_EXISTING_REPO_PROMPT.md`](../../instructions/ADOPT_EXISTING_REPO_PROMPT.md)** | 기존 저장소 온보딩 프롬프트 | 코딩 에이전트에 붙여넣어 기존 문서를 옮기지 않고 깔끔하게 SwarmCNS를 도입하세요. |

### 규칙 우선순위 및 충돌 린터 (`epic.py check-rules`)

SwarmCNS는 기존의 `AGENTS.md`, `CLAUDE.md` 또는 개인 IDE 규칙을 절대 덮어쓰지 않습니다. 명확한 **4계층 우선순위 스택**(`Local Host Safety` → `SwarmCNS Mechanical Invariants` → `Shared Repo Contract` → `Personal User Rules`)을 사용하며, 충돌하는 규칙, 지나치게 큰 상시 적용 파일 또는 중복 스펙 이름이 설정 이탈(drift)을 일으키기 전에 잡아내는 읽기 전용 린터를 제공합니다([규칙 및 충돌 린터 핸드북](../../docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md)):

```sh
# 저장소 규칙 및 에픽/스펙 명명 감사 (CI용 --strict, 개인 IDE 규칙 검사용 --include-global 추가 가능)
python3 cns/epic.py check-rules
~/.cns/bin/cns check-rules --repo /path/to/repo --include-global --strict
```

### 대시보드 채팅 및 롤링 메모리

- **별도 설정 없이 `$0` 오프라인 작동:** 로컬 모드는 API 키 없이 라이브 SwarmCNS 상태에서 바로 질문에 답하고 `[Approve & Apply]` 제안을 작성합니다.
- **자체 모델 연결 (`cns models`):** `$0` 로컬 모드를 유지하거나 `0o600` `.cns-local/models.json`에서 환경 변수 이름만 사용하여 Ollama, LM Studio, OpenRouter, OpenAI, Anthropic, Gemini, DeepSeek, xAI / Grok, Groq, Mistral 또는 커스텀 OpenAI 호환(`12`개 프리셋) 전반에 이름 있는 프로필을 구성하고, 폴백 체인과 일일 USD 상한을 설정할 수 있습니다([모델 라우팅 핸드북](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md)).
- **롤링 단계별 이력:** 긴 대화는 완료된 단계를 간결한 로컬 핸드오프 요약으로 봉인하여 빠르고 검색 가능하게 유지합니다([사용자 가이드](../../docs/USER_GUIDE.md)).

[↑ 맨 위로](#목차)

---

## 조합형 선택 모듈 및 순수 YAML 블루프린트

SwarmCNS는 일반 소프트웨어 프로젝트에서 선택적 모듈을 켜지 않아도 즉시 동작합니다. 특화된 워크플로가 필요할 때는 8개의 무의존성 선택 모듈 중 원하는 것을 장착하세요(모두 **기본값 비활성화**이며 SHA-256으로 검증됩니다):

- **`autopilot`** — `<= 5s` 워치독 종료 및 예산 페이싱과 함께 격리된 형제 Git 워크트리에서 준비된 카드에 대해 로컬 범위 제한 `cns dispatch` Autopilot 실행을 수행합니다([Autopilot, 반응 트리, 스킬 및 ACP 핸드북](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md)).

- **`theory`** — 이론 연구 저장소 전반의 가설, 증명, 반증 및 구버전 전제를 추적합니다([연구 및 이론 핸드북](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md)).
- **`lean`** — 잠긴 정의, 서로소인 리프 증명 파일, 자동 공리 감사를 바탕으로 5~100개 이상의 Lean 4 정리 증명 에이전트를 조율합니다([Lean 4 증명 스웜 핸드북](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md)).
- **`experiments`** — 잠긴 평가 스크립트, greedy/beam 전략, 추가 전용 리더보드를 사용해 Karpathy 스타일 AutoResearch 최적화 루프를 실행합니다([실험 및 AutoResearch 핸드북](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)).
- **`releases`** — 릴리스 트레인, 자동 변경 이력(changelog), 심각도 게이트, 비난 없는 포스트모템을 관리합니다([릴리스 및 포스트모템 핸드북](../../docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md)).
- **`ops`** — Git에 PII가 커밋되는 것을 강력히 차단하는 가드와 함께 비공개 gitignore 스트림에서 CRM 파이프라인, 파트너/투자자 아웃리치 및 비엔지니어링 비즈니스 운영을 실행합니다([CRM 및 비즈니스 운영 핸드북](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md)).
- **`github_bridge`** — 레이블이 지정된 GitHub Issue를 SwarmCNS 카드와 멱등하게 동기화하고, SHA-256 근거 해시 및 `epic.py verify` 영수증에 기반한 PR 검증 요약 코멘트를 게시합니다([IDE 플러그인 및 GitHub 브리지 핸드북](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md)).
- **`trackers`** — Jira(ADF 포함), Linear, Trello, Notion, Salesforce/HubSpot CRM 및 범용 JSON에서 필터링한 활성 작업 세트를 경량·격리(fenced)·PII 보호 SwarmCNS 카드로 동기화하고 간결한 검증 영수증을 내보냅니다([트래커 및 CRM 브리지 핸드북](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md)).

SwarmCNS는 또한 CLI와 대시보드 **`+ Quick Add`** 메뉴에서 모두 접근할 수 있는 템플릿, 워크플로, 팀, 페르소나 및 시각적 쇼케이스 도구로 구성된 옵트인 카탈로그를 제공합니다([템플릿, 블루프린트 및 덱 핸드북](../../docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) · [modules/README.md](../../modules/README.md)):

| 카탈로그 | 포함된 옵트인 구성 요소 |
| :--- | :--- |
| **템플릿 및 블루프린트** | `28`개의 재사용 가능한 카드 템플릿, `9`개의 거버넌스 위임 템플릿, `19`개의 다중 카드 루프 블루프린트 |
| **조합형 워크플로 (`4`)** | `research-to-spec`, `full-sdlc-delivery`, `iterative-refinement-loop`, `design-to-delivery` |
| **명명된 팀 (`5`) 및 페르소나 (`13`)** | `core_delivery`, `product_discovery`, `program_governance`, `research_lab`, `design_studio`와 `13`개의 전문 페르소나 |
| **시각적 쇼케이스** | 선택적 무-CDN **UI 하이라이트 덱** 빌더 (`cns showcase build`) |

```sh
# 선택적 모듈과 함께 설치 또는 업그레이드
python /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --with-module theory --with-module lean
python /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade --with-module experiments

# 다중 카드 루프 블루프린트 적용 또는 theory 관계 조회
python cns/epic.py blueprint apply autoresearch --epic specs/EPIC_001_EXP --var metric_name=val_loss
REL="python cns/modules/theory/relations.py"
$REL relate S2-L2 derives_from S2-L1 --epic specs/EPIC_001_THY --note "uses Lemma 1"
$REL contested
```

[↑ 맨 위로](#목차)

---

## CLI 치트 시트

`cns/CNS_AGENT_RULES.md`에 연결되면 코딩 에이전트가 아래의 카드 수명 주기 명령 대부분을 자동으로 실행합니다. 대시보드를 실행하거나, 작업을 직접 점검·지휘하거나, 건전성/보안 검사를 실행하거나, 메타스웜을 관리하거나, 자동화 스크립트를 작성할 때 이 레퍼런스를 활용하세요.

### 대시보드, 멀티 저장소 포트폴리오 및 공개 내보내기

```sh
# 읽기 전용 또는 쓰기 가능 로컬 대시보드 실행 (엄격히 루프백 127.0.0.1 전용)
python3 cns/epic.py site serve --port 8765
python3 cns/epic.py site serve --writable --port 8765

# 하나의 멀티 저장소 포트폴리오 전환기에서 여러 저장소 제공
~/.cns/bin/cns site serve --repos /path/to/repo-a /path/to/repo-b --writable-repos repo-a repo-b --port 8765

# 단일 파일 정적 HTML 스냅샷, 제로 CDN 빌드 리플레이 + SVG 카드, 또는 허용 목록 전용 공개 진행률 포털 빌드
python3 cns/epic.py site build --out .cns-site/index.html
python3 cns/epic.py replay --out .cns-site/build-replay.html --svg-out .cns-site/build-replay.svg
python3 cns/epic.py site export-public --out ./public-status --with-embed
```

### 에픽 및 카드 수명 주기 (에이전트가 자동 실행하는 명령)

```sh
# 새 에픽 부트스트랩, 관련 이력 검색 또는 지금 즉시 수행 가능한 작업 점검
python3 cns/epic.py init --epic specs/EPIC_001_APP --id EPIC_001_APP --title "Core App Launch"
python3 cns/epic.py recall "auth token" --limit 12
python3 cns/epic.py find --status open --epics --json
python3 cns/epic.py find "auth token" --status open --severity P0 --json
python3 cns/epic.py bug --repo /path/to/repo --title "Fix crash on reload" --severity P0 --scope "Repro steps" --json
python3 cns/epic.py ready --epic specs/EPIC_001_APP
python3 cns/epic.py brief S1-01 --epic specs/EPIC_001_APP

# 작업 카드, 일급 버그 생성 또는 오프라인 중복 ID 번호 재지정
python3 cns/epic.py new S1-02 --epic specs/EPIC_001_APP --title "Implement auth middleware" --depends-on S1-01
python3 cns/epic.py bug --epic specs/EPIC_001_APP --title "Token refresh race" --severity P1
python3 cns/epic.py renumber S1-02 S1-09 --epic specs/EPIC_001_APP

# 선언된 파일 소유권과 함께 원자적 할당(선택적으로 형제 워크트리 생성), 코멘트, 되감기, 해제, 백로그 승격 및 체크포인트
python3 cns/epic.py claim S1-01 --agent antigravity-1 --epic specs/EPIC_001_APP --owns-paths src/app.py
python3 cns/epic.py claim S1-02 --agent antigravity-2 --epic specs/EPIC_001_APP --worktree auto
python3 cns/epic.py worktree list
python3 cns/epic.py rewind S1-02 --epic specs/EPIC_001_APP --reason "Retry cleanly with Negative Memory"
python3 cns/epic.py comment S1-01 --epic specs/EPIC_001_APP --by antigravity-1 --message "API contract verified"
python3 cns/epic.py release S1-01 --agent antigravity-1 --status done --note "Verified tests" --epic specs/EPIC_001_APP
python3 cns/epic.py promote IDE-01 --from-epic specs/EPIC_001_IDE --to-epic specs/EPIC_001_APP
python3 cns/epic.py checkpoint --epic specs/EPIC_001_APP
```

### 템플릿, 블루프린트 및 소유자 수신함

```sh
# 내장 카드 템플릿 탐색 및 적용 (crucible, formal-verify, cold-eye-align, visual-qa, ...)
python3 cns/epic.py template list
python3 cns/epic.py new S2-01 --epic specs/EPIC_001_APP --template crucible --var topic="Auth Redesign"

# 원자적 다중 카드 루프 블루프린트 탐색 및 적용 (hardened-epic, product-onramp, breakthrough-discovery, dialectical-panel, ...)
python3 cns/epic.py blueprint list
python3 cns/epic.py blueprint apply hardened-epic --epic specs/EPIC_001_APP --var feature="Billing API"
python3 cns/epic.py blueprint apply product-onramp --epic specs/EPIC_001_APP --var product="Billing API"
python3 cns/epic.py blueprint apply dialectical-panel --epic specs/EPIC_001_APP --var topic="Architecture Review"

# 조합형 워크플로, 명명된 에이전트 팀, 사람 좌석 포함 변증법 패널, 유계 루프 및 $0 방법론 추천 옵트인
python3 cns/epic.py teams list
python3 cns/epic.py workflow list
python3 cns/epic.py workflow plan research-to-spec --var topic="Architecture Review"
python3 cns/epic.py panel formats --json
python3 cns/epic.py methodology list --json
python3 cns/epic.py methodology recommend "stalled after 2 rewinds" --json
python3 cns/epic.py loop evaluate S1-03 --epic specs/EPIC_001_APP --passed --reason "Rubric >= 0.85"

# 사람 지시사항 및 외부 유입 항목 대기열 조회, 트리아지 또는 수신 확인 (_cns/OWNER_INBOX.md + Stream #1 Inbox)
python3 cns/epic.py inbox list --epic specs/EPIC_001_APP
python3 cns/epic.py inbox add --epic specs/EPIC_001_APP --author owner --message "Ship billing migration before dark mode"
python3 cns/epic.py inbox ack INBOX-001 --epic specs/EPIC_001_APP --by antigravity-1
python3 cns/epic.py intake add --source-channel email_gmail --title "Urgent billing fix" --body "..."
python3 cns/epic.py intake sync-email --dry-run --stdin
python3 cns/epic.py intake routes --json
python3 cns/epic.py intake render-worker --domain example.com
python3 cns/epic.py board watch --agent coordinator --wake-on-message --watch-inbox --inbox-poll-seconds 60
```

### 메타스웜 보드, 예약, 일시정지 / 재개 및 크래시 복구

```sh
# 실시간 접속 상태 확인, 보드 스레드 읽기/검색, IDE 간 또는 에픽 직접 메시지 게시
python3 cns/epic.py board status
python3 cns/epic.py board presence
python3 cns/epic.py board read --limit 20
python3 cns/epic.py board search "schema"
python3 cns/epic.py board post --from antigravity-1 --to @claude-code-1 --kind question --card S1-02 --message "Ready for S2?"
python3 cns/epic.py board post --from program-lead --role program-lead --to-epic EPIC_001_APP --kind directive --priority high --message "Prioritize auth fix"
python3 cns/epic.py board watch --agent program-lead --wake-on-message --timeout 300
python3 cns/epic.py wait-card S1-01 --epic specs/EPIC_001_APP --timeout 120

# 아직 생성되지 않은 에픽 번호, 카드 ID 또는 파일 경로의 원자적 예약
python3 cns/epic.py board reserve epic --agent antigravity-coord
python3 cns/epic.py board reserve path src/api/auth.py --agent antigravity-coord
python3 cns/epic.py board reservations
python3 cns/epic.py board unreserve path:src/api/auth.py --agent antigravity-coord

# 비상 일시정지 / 재개, 반응형 일시정지 대기, 비파괴 보드 보관 및 Git 동기화
python3 cns/epic.py board pause --message "Hold for schema review"
python3 cns/epic.py board watch --agent antigravity-1 --timeout 60
python3 cns/epic.py board resume --message "Schema approved"
python3 cns/epic.py board archive --confirm --reason "End of Wave 1"
python3 cns/epic.py board sync

# 멈춘 잠금 점검(읽기 전용), 범위 제한 더티 워크트리 Diff 보기 또는 크래시된 잠금 일괄 회수 (오래된 .git/*.lock에는 `doctor --fix-stale-locks` 사용)
python3 cns/epic.py reclaim --check-stalls --epic specs/EPIC_001_APP
python3 cns/epic.py diff S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py reclaim --sweep --epic specs/EPIC_001_APP
python3 cns/epic.py sentinel set wave-1 --status READY --ci-green
python3 cns/epic.py sentinel check wave-1
```

### 건전성 검사, 검증, 규칙 린팅 및 업그레이드

```sh
# 업그레이드 후 닥터 (`DOC-01`..`DOC-21`, 기본값 읽기 전용; --fix / --fix-gitignore / --clean-junk / --fix-stale-locks / --ack 선택 적용), 비파괴 출하 완료 카드 GC 및 선택형 셀프 하우스키핑
python3 cns/epic.py doctor
python3 cns/epic.py doctor --fix
python3 cns/epic.py doctor --fix-gitignore --clean-junk --fix-stale-locks
python3 cns/epic.py doctor --ack
python3 cns/epic.py gc --shipped --dry-run
python3 cns/epic.py housekeep --dry-run

# 릴리스 플레이북 자동화 (modules/releases 설치 시)
python3 cns/epic.py rel init-playbook --profile standard --json
python3 cns/epic.py rel gate-check REL-01 --epic specs/EPIC_001_REL

# 정책 스튜디오, Layer 0.5 AI 헌법, 차단 결정, 지식 팩토리, Wait-Human 및 가역적 보관
python3 cns/epic.py mandate templates --json
python3 cns/epic.py mandate constitution --json
python3 cns/epic.py decide list --status pending --json
python3 cns/epic.py knowledge check --epic specs/EPIC_001_APP --json
python3 cns/epic.py wait-human S1-01 --epic specs/EPIC_001_APP --kind external_access --reason "Need staging API key"
python3 cns/epic.py archive S1-05 --epic specs/EPIC_001_APP --actor owner --reason "Deferred"

# 파괴적 명령 가드, 편집 동결, 스킬 컨텍스트 청구서 및 크로스 플랫폼 백그라운드 서비스
python3 cns/epic.py guard check-cmd "pytest -q" --json
python3 cns/epic.py guard freeze src/ --reason "Focused fix"
python3 cns/epic.py guard unfreeze
python3 cns/epic.py skills context-bill --json
python3 cns/epic.py service render --json

# 엄격한 에픽 검증, PR 증명 게이트, 옵트인 Plan/QA 게이트, 영수증, 근거 신선도, 백로그 정합성, 프라이버시 점검, 의존성 위생 및 규칙 린터
python3 cns/epic.py validate --strict --epic specs/EPIC_001_APP
python3 cns/epic.py check-pr --strict
python3 cns/epic.py plan-gate status S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py qa-gate status S1-01 --epic specs/EPIC_001_APP
python3 cns/epic.py deps list
python3 cns/epic.py deps check --scan-imports
python3 cns/epic.py digest --weekly --days 7
python3 cns/epic.py verify S1-01 --epic specs/EPIC_001_APP --holdout -- pytest -q
python3 cns/epic.py sim-lab --json
python3 cns/cns_sim.py --suite extended --json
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

# 10초 저장소 온보딩, 설치/안전 업그레이드 또는 전역 신뢰 CLI (~/.cns/trusted/) 갱신
python3 cns/epic.py init --dry-run
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo
python3 /path/to/swarmcns/scripts/install.py --destination /path/to/your-repo --upgrade
python3 /path/to/swarmcns/scripts/install_global.py --upgrade
```

### 제로 트러스트 보안, 기기 예산, 샌드박스 및 팀 거버넌스

```sh
# AI IDE로 열기 전에 읽기 전용 전역 신뢰 CLI로 모든 외부 저장소 사전 검증
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# 신뢰 정책, 기기 하드웨어 프로필, 실시간 터미널 제어실, FinOps 리더보드 및 수집, Docker 샌드박스 점검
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

# 선택적 원격 Git CAS 리스 (기본 비활성화; leases.remote_enabled: true로 활성화)
python3 cns/epic.py lease status S1-01 --epic specs/EPIC_001_APP

# 멀티 유저 초대, 기여자 신청 및 멤버 관리
python3 cns/epic.py team invite --github bob --handle bob --role member
python3 cns/epic.py team applications
python3 cns/epic.py team kick bob --reason "Rotating access"
```

### 네이티브 MCP 서버, 마스터 오케스트레이터 및 선택 모듈

```sh
# Claude, Antigravity, Cursor, Devin, OpenCode, Cline, Roo Code, OpenClaw 또는 VS Code용 최소 권한 MCP 설정 출력 또는 stdio 서버 실행
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client antigravity
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client devin
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile cos --client opencode
~/.cns/bin/cns mcp serve --repo /path/to/your-repo --profile cos
~/.cns/bin/cns mcp serve --repo /path/to/your-repo --transport http --host 127.0.0.1 --port 8768 --profile owner_readonly

# 마스터 오케스트레이터 외부 루프 (상태, 정책 상한, 워치독 틱, 충돌 조정, 회의론자 QA)
python3 cns/epic.py orchestrator status
python3 cns/epic.py orchestrator policy
python3 cns/epic.py orchestrator tick --json
python3 cns/epic.py orchestrator skeptic --solo --json

# 선택적 모듈 (--with-module로 활성화한 경우), Autopilot/Reflex/Skills/ACP, 서명된 웹훅, IDE 플러그인 및 UI 하이라이트 덱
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

[↑ 맨 위로](#목차)

---

## 문서 및 예제

- **[docs/FAQ.md](../../docs/FAQ.md)** — 설정, 멀티 IDE 조율, 프라이버시 포스처, Autopilot 거버넌스, MCP 프로필, 모델 라우팅, 문제 해결 및 Fair Source 라이선스를 다루는 자주 묻는 질문 (`106`문).
- **[docs/handbooks/README.md](../../docs/handbooks/README.md)** — **46개의 단계별 운영 핸드북:**

| 영역 | 운영 핸드북 |
| :--- | :--- |
| **조율, 수명 주기, Autopilot 및 메모리** | [워크플로, 팀, 페르소나 및 변증법 패널](../../docs/handbooks/WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md) · [품질 게이트, 원격 리스 및 포크 모드](../../docs/handbooks/QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md) · [브레이크스루 발굴 및 변증법 패널](../../docs/handbooks/BREAKTHROUGH_DISCOVERY_HANDBOOK.md) · [모델 라우팅 및 API 키](../../docs/handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md) · [자율 프로젝트 수명 주기](../../docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md) · [커뮤니티 및 지원 제어 평면](../../docs/handbooks/COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md) · [백그라운드 서비스 및 자동 시작](../../docs/handbooks/BACKGROUND_SERVICES_AND_AUTOSTART_HANDBOOK.md) · [Git 네이티브 지식 팩토리](../../docs/handbooks/KNOWLEDGE_FACTORY_HANDBOOK.md) · [로컬 메타스웜](../../docs/handbooks/LOCAL_METASWARM_HANDBOOK.md) · [수신함 트리아지 및 이중 이메일 브리지](../../docs/handbooks/INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md) · [Autopilot 안전 커널, 반응 트리, 스킬 및 ACP](../../docs/handbooks/AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md) · [하이브리드 리콜, `wake_on:` 트리거, 베이크오프 및 Sim-Lab](../../docs/handbooks/RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md) · [워크트리 및 `cns rewind`](../../docs/handbooks/WORKTREE_AND_REWIND_HANDBOOK.md) · [터미널 제어실 및 FinOps](../../docs/handbooks/TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md) · [파워 워크플로 (`v1.5.0`)](../../docs/handbooks/POWER_WORKFLOWS_HANDBOOK.md) · [프로그램 오케스트레이터](../../docs/handbooks/PROGRAM_ORCHESTRATOR_HANDBOOK.md) · [멀티 유저 관리](../../docs/handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md) · [마스터 오케스트레이터](../../docs/handbooks/METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md) · [Chief of Staff MCP](../../docs/handbooks/CHIEF_OF_STAFF_MCP_HANDBOOK.md) · [클라우드 워커 및 샌드박스](../../docs/handbooks/CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) · [커뮤니티 스웜 포털](../../docs/handbooks/COMMUNITY_SWARM_PORTAL_HANDBOOK.md) |
| **생태계 브리지, 트래커 및 플러그인** | [웹훅 및 자동화 브리지](../../docs/handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md) · [IDE 플러그인 및 GitHub 브리지](../../docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md) · [트래커 및 CRM 브리지](../../docs/handbooks/TRACKER_AND_CRM_BRIDGE_HANDBOOK.md) · [OpenResearch 및 과학 스웜](../../docs/handbooks/OPENRESEARCH_AND_SCIENTIFIC_SWARMS_HANDBOOK.md) |
| **엔지니어링, 설계, SRE 및 품질** | [PR 증명 패킷 및 신뢰](../../docs/handbooks/PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md) · [교차 모델 검증 및 회의론자](../../docs/handbooks/CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md) · [엄격한 설계 방법론 (`/cns-design`)](../../docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md) · [핫 패스 프로파일링 및 가속](../../docs/handbooks/HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md) · [SRE 및 인시던트 운영](../../docs/handbooks/SRE_AND_INCIDENT_OPS_HANDBOOK.md) · [모범 사례 및 크루시블](../../docs/handbooks/CNS_BEST_PRACTICES_HANDBOOK.md) · [정형 검증](../../docs/handbooks/FORMAL_VERIFICATION_HANDBOOK.md) · [인시던트 및 복구](../../docs/handbooks/INCIDENT_AND_RECOVERY_RUNBOOK.md) · [기존 저장소 도입](../../docs/handbooks/ADOPTING_EXISTING_REPO_HANDBOOK.md) · [규칙 및 충돌 린터](../../docs/handbooks/RULES_AND_CONFLICT_LINTER_HANDBOOK.md) · [데모 프로젝트 및 충돌 실험실](../../docs/handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md) |
| **템플릿, 모듈 및 도메인** | [템플릿, 블루프린트 및 덱](../../docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md) · [커스텀 모듈](../../docs/handbooks/CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md) · [릴리스 및 포스트모템](../../docs/handbooks/RELEASES_AND_POSTMORTEMS_HANDBOOK.md) · [연구 및 이론](../../docs/handbooks/RESEARCH_AND_THEORY_HANDBOOK.md) · [실험 및 AutoResearch](../../docs/handbooks/EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md) · [Lean 4 증명 스웜](../../docs/handbooks/LEAN_PROOF_SWARMS_HANDBOOK.md) · [CRM 및 비즈니스 운영](../../docs/handbooks/CRM_OUTREACH_AND_OPS_HANDBOOK.md) · [지식 베이스 및 비코드 저장소](../../docs/handbooks/KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md) · [자율 봇 플릿 및 기업 운영](../../docs/handbooks/AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md) |

- **핵심 레퍼런스 문서:** [QUICKSTART.ko.md](QUICKSTART.ko.md) · [플랫폼 아키텍처 맵](../../docs/PLATFORM_ARCHITECTURE_MAP.md) · [비교 매트릭스](../../docs/COMPARISON_MATRIX.md) · [에이전트 권한 및 Grok Bot](../../docs/AGENT_PERMISSIONS.md) · [드라이런 프롬프트](../../instructions/DRY_RUN_PROMPT.md) · [시작 프롬프트](../../instructions/GET_STARTED_PROMPT.md) · [용어집](../../docs/VOCABULARY.md) · [설치](../../docs/INSTALLATION.md) · [사용자 가이드](../../docs/USER_GUIDE.md) · [아키텍처](../../docs/ARCHITECTURE.md) · [보안 모델](../../SECURITY.md) · [검증 보고서](../../docs/VERIFICATION.md) · [문서 스타일 가이드](../../docs/DOCS_STYLE_GUIDE.md) · [쉬운 라이선스 안내서](../../docs/LICENSING.md) · [CLA](../../CLA.md) · [CHANGELOG.md](../../CHANGELOG.md) (`v0.1.0` → `v2.2.1`)
- **예제 및 플레이그라운드:**
  - *플레이그라운드, 샌드박스 및 CI:* [데모 프로젝트](../../examples/showcase-demo/README.md) · [고급 테스트 랩](../../examples/advanced-test-lab/README.md) · [충돌 실험실](../../examples/collision-lab/README.md) · [제로 트러스트 샌드박스](../../examples/zero-trust-sandbox/README.md) · [워크트리](../../examples/worktrees/README.md) · [모듈](../../modules/README.md) · [GitHub Actions CI 템플릿](../../examples/ci/README.md) · [정형 검증 CI 워크플로](../../.github/workflows/formal.yml)
  - *IDE, 코드 그래프 및 자동화 레시피:* [Cloudflare Turnstile 문의 폼](../../examples/integrations/cloudflare-turnstile-contact-form/README.md) · [SuperPlane × `Verified by SwarmCNS`](../../examples/integrations/superplane-verified-by-cns.md) · [Devin 통합 가이드](../../examples/integrations/devin-cns-integration.md) · [OpenCode](../../examples/integrations/opencode-cns-integration.md) · [OpenHands](../../examples/integrations/openhands-cns-integration.md) · [Cline & Roo Code](../../examples/integrations/cline-roo-cns-integration.md) · [Factory & Jules](../../examples/integrations/factory-and-jules.md) · [Repomix, DeepWiki & LangGraph](../../examples/integrations/code-graph-repomix-deepwiki-langgraph.md) · [Alook & Discord Factory](../../examples/integrations/alook-and-discord-factory.md) · [The Harness & ACP](../../examples/integrations/the-harness-and-acp.md) · [Sentry 및 CI 버그 수집](../../examples/integrations/sentry-ci-bug-intake.md) · [코드 그래프 브리지](../../examples/integrations/code-graph-cns-bridges.md) · [추가 클라이언트 (Wave 2 레시피)](../../examples/integrations/wave2-clients-cns-setup.md) · [트래커 동기화 레시피](../../examples/integrations/trello-linear-salesforce-sync.md) · [통합 레시피](../../examples/integrations/mobile-approval-relay.md)

[↑ 맨 위로](#목차)

---

## 운영 경계

SwarmCNS는 로컬 Git 네이티브 워크플로, 근거 및 조율 도구이지 호스팅된 멀티 테넌트 SaaS나 분산 작업 스케줄러가 아닙니다. 개별 상태 쓰기는 POSIX 파일 잠금 하에서 크래시 원자성(crash-atomic)을 보장하며, 다중 파일 체크포인트는 조율된 단일 작성자(single-writer) 업데이트로 유지됩니다. 로컬 대시보드는 엄격히 루프백(`127.0.0.1` / `localhost` / `::1`)에만 바인딩되며, CSRF로 보호되는 인간 제어 평면을 위해 `--writable`을 전달하지 않는 한 기본적으로 읽기 전용으로 실행됩니다([아키텍처](../../docs/ARCHITECTURE.md) · [보안 모델](../../SECURITY.md)).

[↑ 맨 위로](#목차)

---

## SwarmCNS의 탄생 배경

SwarmCNS는 화이트보드 위에서 설계된 것이 아닙니다. 엔터프라이즈 애플리케이션, 컨슈머 앱, 개인 연구 프로젝트에 걸쳐 **Cursor, Claude Code, Codex**, **Antigravity**를 사용해 약 1년간 **약 1,500만 줄의 코드**를 작성하는 고강도 실전 에이전트 코딩 과정에서 탄생했습니다. 그 과정에서 저는 AI 코딩 에이전트를 쓰는 팀들이 마주하는 모든 벽 — 컨텍스트 부패, 잊혀진 결정, 유효성이 지난 "완료" 주장, 세션 간 맥락 소실, 병렬 에이전트 간의 작업 충돌 — 에 정면으로 부딪혔습니다.

저는 긴 에이전트 세션 동안 스펙 기반 개발을 규율 있게 유지하기 위해 먼저 SwarmCNS 카드 시스템을 만들었고, 이후 그 패턴들을 이 독립형 SwarmCNS 저장소로 정형화했습니다. 핵심 저장소가 자리 잡자, 저는 **SwarmCNS를 사용해 SwarmCNS 자체를 구축하고 개선하기** 시작했습니다. 바로 그 도그푸딩(dogfooding) 루프에서 SwarmCNS의 Git 기반 메타스웜 역량이 태어났습니다. Antigravity 내부의 개별 채팅에서 실행되는 별도 스웜들(및 Claude Code, Codex, Cursor의 교차 IDE 세션들)을 동일한 코드베이스에서 실시간 잠금, 추가 전용 결정, 해시 결합 근거, 자동화된 검토 게이트를 공유하는 조율된 팀으로 바꾸어 놓은 것입니다.

[↑ 맨 위로](#목차)

---

## 기여, 보안 및 멀티 에이전트 크레딧

아이디어, 기능 요청 또는 버그 리포트가 있으신가요? [GitHub Discussions](https://github.com/swarmcns/swarmcns/discussions)에 참여하거나 [GitHub Issues](https://github.com/swarmcns/swarmcns/issues)에 리포트를 등록해 주세요. 비공개 지원이나 보안 문의는 **[support@swarmcns.ai](mailto:support@swarmcns.ai)**로 보내실 수 있습니다(SwarmCNS의 비공개 `support_public_quarantined` 백오피스로 라우팅됨). 커뮤니티 PR은 언제나 환영합니다 — **[CONTRIBUTING.md](../../CONTRIBUTING.md)** 및 **[SECURITY.md](../../SECURITY.md)**를 참고하세요.

### 멀티 에이전트 출처

SwarmCNS는 **Nova Spivack**이 창시하고 유지보수하며, 멀티 에이전트 및 교차 IDE 워크플로 전반에서 SwarmCNS 자체를 이용해 활발히 **도그푸딩**되고 있습니다. Nova Spivack의 아키텍처 설계, 디자인 및 검토와 함께, SwarmCNS는 여러 AI 코딩 에이전트 및 IDE와의 협업으로 구축되었습니다:

1. **Antigravity** — SwarmCNS `v0.1`부터 `v2.2.1`까지의 주 빌더이자 멀티 에이전트 메타스웜 오케스트레이터로서 핵심 Git 네이티브 CLI, MCP 서버, 로컬 대시보드, 선택 모듈 및 정형 검증 스위트를 주도했습니다.
2. **Claude Code** — 교차 IDE 공동 개발, 선택적 Theory & Reasoning 모듈 기여, 멀티 세션 테스트.
3. **Codex** — 교차 IDE 조율 테스트, CLI 개선 및 코드 리뷰.
4. **Grok Build (formerly Cursor)** — 교차 IDE 조율 테스트, 워크스페이스 통합 및 UI 반복 개선.

[↑ 맨 위로](#목차)

---

## 라이선스

SwarmCNS 코어는 **Fair Source(`FSL-1.1-Apache-2.0`)**(`Copyright (c) 2026 Nova Spivack`)로 배포되며, 무제한 사내 상업적·개인적 사용이 무료이고 2년 후 자동으로 **`Apache-2.0`**으로 전환됩니다([fsl.software](https://fsl.software), [fair.io](https://fair.io) 및 **[쉬운 라이선스 안내서(`docs/LICENSING.md`)](../../docs/LICENSING.md)** 참조).

향후 Fair Source 코어 위에 선택적 상용·프리미엄 제품을 구축할 계획이지만, 코어는 개인, 연구 및 사내 기업용으로는 계속 무료로 유지됩니다.

- **무제한 사내 상업적·개인적 무료 사용:** 개인, 연구자, 스타트업, 기업 모두 개인 또는 상업 저장소 내부에서 개발·워크플로 도구로서 SwarmCNS를 자유롭게 설치하고 사용할 수 있습니다.
- **`Apache-2.0` 에지 구성 요소:** 저장소에 접근하는 CI Actions(`actions/cns-proof-check/`), IDE 플러그인(`plugins/`), 스킬 및 CI 템플릿(`examples/ci/`)은 **`Apache-2.0`** 라이선스가 적용됩니다.
- **이전 릴리스(`<= v1.10.x`):** 기존 명칭(`novaspivack/eos`)으로 배포된 `<= v1.10.x` 릴리스는 철회 불가능하게 **`AGPL-3.0-only`**로 유지됩니다.
- **상용 라이선스:** OEM 임베딩, 독점 파생물, 2년 FSL 기간 내 경쟁 상용·프리미엄 제품 또는 호스팅 상용 서비스용 별도 상용 라이선스는 Nova Spivack을 통해 제공됩니다 — **[support@swarmcns.ai](mailto:support@swarmcns.ai)** 로 문의하세요.
- **외부 기여(`CLA.md`):** 외부 풀 리퀘스트를 제출하려면 이해하기 쉬운 **[기여자 라이선스 계약(`CLA.md`)](../../CLA.md)**에 동의해야 합니다. 자세한 내용은 **[CONTRIBUTING.md](../../CONTRIBUTING.md)**를 참고하세요.

[↑ 맨 위로](#목차)
